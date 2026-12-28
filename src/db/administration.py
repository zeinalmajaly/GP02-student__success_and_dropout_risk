"""Database helpers for v0.5.0 administration and cohort reporting."""

from __future__ import annotations

from dataclasses import dataclass
import json
import sqlite3
from typing import Any
import uuid

from src.ml.risk import NOT_ASSESSED, RISK_LEVEL_BY_OUTCOME, determine_risk_level


def create_audit_event(
    connection: sqlite3.Connection,
    *,
    actor_user_id: int,
    action: str,
    target_type: str,
    target_id: str,
    details: dict[str, Any],
) -> None:
    """Append one audit event to the caller's transaction."""
    connection.execute(
        """INSERT INTO audit_events (
               event_id, actor_user_id, action, target_type, target_id, details_json
           ) VALUES (?, ?, ?, ?, ?, ?)""",
        (
            _new_id(),
            actor_user_id,
            action,
            target_type,
            target_id,
            json.dumps(details, sort_keys=True, separators=(",", ":")),
        ),
    )


def create_managed_user(
    connection: sqlite3.Connection,
    *,
    email: str,
    full_name: str,
    password_hash: str,
    role: str,
) -> int:
    """Create one account and return its database ID."""
    cursor = connection.execute(
        """INSERT INTO users (email, full_name, password_hash, role)
           VALUES (?, ?, ?, ?)""",
        (email, full_name, password_hash, role),
    )
    return int(cursor.lastrowid)


def get_managed_user(connection: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    """Return one account for API responses."""
    return connection.execute(
        """SELECT id, email, full_name, role, is_active
           FROM users WHERE id = ?""",
        (user_id,),
    ).fetchone()


def update_managed_user(
    connection: sqlite3.Connection,
    *,
    user_id: int,
    role: str | None,
    is_active: bool | None,
) -> sqlite3.Row | None:
    """Apply requested account changes and return the updated account."""
    current = get_managed_user(connection, user_id)
    if current is None:
        return None

    updates: list[str] = []
    values: list[Any] = []
    if role is not None:
        updates.append("role = ?")
        values.append(role)
    if is_active is not None:
        updates.append("is_active = ?")
        values.append(int(is_active))
    if updates:
        values.append(user_id)
        connection.execute(
            f"UPDATE users SET {', '.join(updates)} WHERE id = ?",
            values,
        )
    return get_managed_user(connection, user_id)


def get_audit_events(
    connection: sqlite3.Connection,
    *,
    page: int,
    page_size: int,
    action: str | None,
    target_type: str | None,
) -> tuple[list[dict[str, Any]], int]:
    """Return paginated audit events with actor details."""
    clauses: list[str] = []
    values: list[Any] = []
    if action:
        clauses.append("audit_events.action = ?")
        values.append(action)
    if target_type:
        clauses.append("audit_events.target_type = ?")
        values.append(target_type)

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    total = connection.execute(
        f"SELECT COUNT(*) FROM audit_events{where_sql}",
        values,
    ).fetchone()[0]
    rows = connection.execute(
        """SELECT audit_events.event_id, audit_events.actor_user_id,
                  users.email AS actor_email, users.full_name AS actor_full_name,
                  audit_events.action, audit_events.target_type,
                  audit_events.target_id, audit_events.occurred_at,
                  audit_events.details_json
           FROM audit_events
           JOIN users ON users.id = audit_events.actor_user_id"""
        f"{where_sql} "
        "ORDER BY audit_events.occurred_at DESC, audit_events.rowid DESC "
        "LIMIT ? OFFSET ?",
        (*values, page_size, (page - 1) * page_size),
    ).fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            details = json.loads(row["details_json"])
        except (TypeError, json.JSONDecodeError) as error:
            raise sqlite3.DatabaseError(
                f"Audit event {row['event_id']} contains invalid details JSON."
            ) from error
        if not isinstance(details, dict):
            raise sqlite3.DatabaseError(
                f"Audit event {row['event_id']} contains non-object details."
            )
        item = dict(row)
        item.pop("details_json")
        item["details"] = details
        items.append(item)
    return items, int(total)


def get_cohort_report(
    connection: sqlite3.Connection,
    *,
    course: str | None,
    risk_level: str | None,
) -> list[dict[str, Any]]:
    """Return the assessed rows only, preserving the existing report interface."""
    return summarize_cohort(connection, course=course, risk_level=risk_level).items


@dataclass
class CohortSummary:
    items: list[dict[str, Any]]
    counts: dict[str, int]
    risk_level_counts: dict[str, int]
    assessment_counts: dict[str, int]


def summarize_cohort(
    connection: sqlite3.Connection, *, course: str | None = None, risk_level: str | None = None
) -> CohortSummary:
    """Count assessment status before risk filtering and matching students once."""
    if risk_level is not None and risk_level not in RISK_LEVEL_BY_OUTCOME.values():
        raise ValueError("Unknown risk level.")
    rows = connection.execute(
        """SELECT s.student_id, s.synthetic_name, s.course, p.prediction_id,
                  p.predicted_outcome, p.prob_dropout, p.prob_enrolled, p.prob_graduate,
                  p.model_version_id, p.generated_at
           FROM students AS s
           LEFT JOIN predictions AS p ON p.rowid = (
               SELECT latest.rowid FROM predictions AS latest
               WHERE latest.student_id = s.student_id
               ORDER BY latest.generated_at DESC, latest.rowid DESC LIMIT 1
           )
           WHERE ? IS NULL OR s.course = ?
           ORDER BY s.student_id""",
        (course, course),
    )
    summary = CohortSummary(
        items=[],
        counts=dict.fromkeys(RISK_LEVEL_BY_OUTCOME, 0),
        risk_level_counts=dict.fromkeys(RISK_LEVEL_BY_OUTCOME.values(), 0),
        assessment_counts={"Assessed": 0, NOT_ASSESSED: 0, "Invalid": 0},
    )
    for row in rows:
        if row["prediction_id"] is None:
            summary.assessment_counts[NOT_ASSESSED] += 1
            continue
        outcome = row["predicted_outcome"]
        probabilities = {
            "Dropout": row["prob_dropout"],
            "Enrolled": row["prob_enrolled"],
            "Graduate": row["prob_graduate"],
        }
        try:
            level = determine_risk_level(outcome, probabilities)
        except ValueError:
            summary.assessment_counts["Invalid"] += 1
            continue
        summary.assessment_counts["Assessed"] += 1
        if risk_level is not None and level != risk_level:
            continue
        summary.counts[outcome] += 1
        summary.risk_level_counts[level] += 1
        summary.items.append(
            {
                "student_id": row["student_id"],
                "synthetic_name": row["synthetic_name"],
                "course": row["course"],
                "predicted_outcome": outcome,
                "risk_level": level,
                "probability": probabilities[outcome],
                "model_version_id": row["model_version_id"],
                "generated_at": row["generated_at"],
            }
        )
    return summary


def _new_id() -> str:
    """Create one opaque ID without exposing a database sequence."""
    return str(uuid.uuid4())
