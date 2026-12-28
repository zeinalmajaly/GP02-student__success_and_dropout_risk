"""Database helpers for v0.5.0 administration and cohort reporting."""

from __future__ import annotations

import json
import sqlite3
from typing import Any
import uuid


RISK_LEVEL_BY_OUTCOME = {
    "Dropout": "High",
    "Enrolled": "Medium",
    "Graduate": "Low",
}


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
    """Return latest prediction rows for the requested cohort."""
    clauses: list[str] = ["prediction_rank = 1"]
    values: list[Any] = []
    if course:
        clauses.append("course = ?")
        values.append(course)
    if risk_level:
        clauses.append(
            "CASE predicted_outcome "
            "WHEN 'Dropout' THEN 'High' "
            "WHEN 'Enrolled' THEN 'Medium' "
            "WHEN 'Graduate' THEN 'Low' END = ?"
        )
        values.append(risk_level)

    where_sql = f" WHERE {' AND '.join(clauses)}"
    rows = connection.execute(
        """WITH ranked_predictions AS (
               SELECT predictions.*,
                      students.synthetic_name,
                      students.course,
                      ROW_NUMBER() OVER (
                          PARTITION BY predictions.student_id
                          ORDER BY predictions.generated_at DESC, predictions.rowid DESC
                      ) AS prediction_rank
               FROM predictions
               JOIN students ON students.student_id = predictions.student_id
           )
           SELECT student_id, synthetic_name, course, predicted_outcome,
                  prob_dropout, prob_enrolled, prob_graduate,
                  model_version_id, generated_at
           FROM ranked_predictions"""
        f"{where_sql} "
        "ORDER BY student_id",
        values,
    ).fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        outcome = row["predicted_outcome"]
        probability_key = {
            "Dropout": "prob_dropout",
            "Enrolled": "prob_enrolled",
            "Graduate": "prob_graduate",
        }[outcome]
        items.append(
            {
                "student_id": row["student_id"],
                "synthetic_name": row["synthetic_name"],
                "course": row["course"],
                "predicted_outcome": outcome,
                "risk_level": RISK_LEVEL_BY_OUTCOME[outcome],
                "probability": float(row[probability_key]),
                "model_version_id": row["model_version_id"],
                "generated_at": row["generated_at"],
            }
        )
    return items


def _new_id() -> str:
    """Create one opaque ID without exposing a database sequence."""
    return str(uuid.uuid4())
