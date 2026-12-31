"""Backend tests for v0.5.0 administration and cohort reporting."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from math import inf, nextafter

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth.security import hash_password
from src.db.administration import summarize_cohort
from src.db.database import connection_scope
from src.db.predictions import create_prediction, get_student_prediction_history, register_model_version
from src.db.workflow import create_follow_up, record_prediction_review, update_follow_up
from src.ml.risk import determine_risk_level


@pytest.fixture
def administration_client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "administration.sqlite"))
    with TestClient(app) as client:
        with connection_scope() as connection:
            connection.executemany(
                "INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
                [
                    ("advisor@example.test", "Test Advisor", hash_password("advisor-pass"), "Advisor"),
                    ("admin@example.test", "Test Admin", hash_password("admin-pass"), "Administrator"),
                ],
            )
            connection.executemany(
                """INSERT INTO students (student_id, synthetic_name, course, outcome, features_json)
                   VALUES (?, ?, ?, ?, '{}')""",
                [
                    ("STU001", "Alex Morgan", "171", "Dropout"),
                    ("STU002", "Samir Khalil", "925", "Graduate"),
                    ("STU003", "Maya Haddad", "171", "Enrolled"),
                ],
            )
            register_model_version(
                connection,
                model_version_id="report-test-model",
                artifact_path="models/report-test-model.joblib",
                intended_use="Administration API test",
            )
            for student_id, outcome, probabilities in [
                ("STU001", "Dropout", {"Dropout": 0.8, "Enrolled": 0.1, "Graduate": 0.1}),
                ("STU002", "Graduate", {"Dropout": 0.1, "Enrolled": 0.1, "Graduate": 0.8}),
                ("STU003", "Enrolled", {"Dropout": 0.2, "Enrolled": 0.7, "Graduate": 0.1}),
            ]:
                create_prediction(
                    connection,
                    student_id=student_id,
                    requested_by_user_id=1,
                    model_version_id="report-test-model",
                    predicted_outcome=outcome,
                    probabilities=probabilities,
                )
        yield client


def _headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_administrator_can_create_update_and_deactivate_users(
    administration_client: TestClient,
) -> None:
    administrator = _headers(administration_client, "admin@example.test", "admin-pass")

    created = administration_client.post(
        "/admin/users",
        headers=administrator,
        json={
            "email": "new@example.test",
            "full_name": "New Advisor",
            "password": "new-password",
            "role": "Advisor",
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    changed = administration_client.patch(
        f"/admin/users/{user_id}",
        headers=administrator,
        json={"role": "Administrator", "is_active": False},
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "Administrator"
    assert changed.json()["is_active"] is False

    login = administration_client.post(
        "/auth/login",
        json={"email": "new@example.test", "password": "new-password"},
    )
    assert login.status_code == 401


def test_advisor_cannot_use_administration_routes(
    administration_client: TestClient,
) -> None:
    advisor = _headers(administration_client, "advisor@example.test", "advisor-pass")

    assert administration_client.get("/admin/audit-events", headers=advisor).status_code == 403
    assert administration_client.get("/reports/cohort", headers=advisor).status_code == 403
    assert administration_client.post(
        "/admin/users",
        headers=advisor,
        json={
            "email": "denied@example.test",
            "full_name": "Denied",
            "password": "denied-password",
            "role": "Advisor",
        },
    ).status_code == 403


def test_cohort_report_filters_latest_predictions_and_groups_risk(
    administration_client: TestClient,
) -> None:
    administrator = _headers(administration_client, "admin@example.test", "admin-pass")

    report = administration_client.get(
        "/reports/cohort",
        headers=administrator,
        params={"course": "171"},
    )
    high_risk = administration_client.get(
        "/reports/cohort",
        headers=administrator,
        params={"risk_level": "High"},
    )

    assert report.status_code == 200
    assert report.json()["total"] == 2
    assert report.json()["counts"] == {"Dropout": 1, "Enrolled": 1, "Graduate": 0}
    assert report.json()["risk_level_counts"] == {"High": 1, "Medium": 1, "Low": 0}
    assert high_risk.status_code == 200
    assert [item["student_id"] for item in high_risk.json()["items"]] == ["STU001"]


@pytest.mark.parametrize("invalid", [None, "0.8", True, float("nan"), float("inf"), -0.1, 1.1, 0.5])
def test_invalid_probability_rejected(invalid):
    with pytest.raises(ValueError):
        determine_risk_level("Graduate", {"Graduate": 0.2, "Dropout": invalid, "Enrolled": 0})


@pytest.mark.parametrize("total", [0.999, 1.001])
def test_vector_sum_tolerance_is_inclusive(total):
    vector = {"Enrolled": 0.5, "Graduate": 0, "Dropout": total - 0.5}
    assert determine_risk_level("Enrolled", vector) == "Medium"


def test_risk_uses_original_label_and_validates_complete_vector():
    assert determine_risk_level(None, None) == "Not assessed"
    for outcome, expected in [("Dropout", "High"), ("Enrolled", "Medium"), ("Graduate", "Low")]:
        vector = {"Graduate": 0, "Enrolled": 0, "Dropout": 0}
        vector[outcome] = 1
        assert determine_risk_level(outcome, vector) == expected
    assert determine_risk_level("Graduate", {"Dropout": .5, "Graduate": .5, "Enrolled": 0}) == "Low"
    for probabilities in [None, {"Graduate": 1}, {"Graduate": 1, "Enrolled": 0, "Dropout": .002}]:
        with pytest.raises(ValueError):
            determine_risk_level("Graduate", probabilities)


@pytest.mark.parametrize("label,level", [("Dropout", "High"), ("Enrolled", "Medium"), ("Graduate", "Low")])
def test_risk_endpoints_and_invalid_values_by_label(label, level):
    vector = {"Graduate": 0, "Enrolled": 0, "Dropout": 0}
    vector[label] = 1
    assert determine_risk_level(label, vector) == level
    for bad in (nextafter(0, -inf), nextafter(1, inf), -inf, inf, float("nan"), "1", True, None):
        with pytest.raises(ValueError):
            determine_risk_level(label, {**vector, label: bad})
    del vector[label]
    with pytest.raises(ValueError):
        determine_risk_level(label, vector)


@pytest.mark.parametrize("total", [nextafter(0.999, 0), nextafter(1.001, inf)])
def test_probability_sum_just_outside_tolerance(total):
    with pytest.raises(ValueError):
        determine_risk_level("Dropout", {"Graduate": 0.5, "Enrolled": 0, "Dropout": total - 0.5})


def test_tied_predictions_use_same_version_for_history_and_risk(administration_client):
    with connection_scope() as connection:
        register_model_version(connection, model_version_id="second", artifact_path="second.joblib",
                               intended_use="Test")
        connection.executemany(
            """INSERT INTO predictions (prediction_id, student_id, requested_by_user_id,
                   model_version_id, predicted_outcome, prob_dropout, prob_enrolled,
                   prob_graduate, generated_at)
               VALUES (?, 'STU001', 1, ?, ?, ?, 0.1, ?, '2099-01-01T00:00:00.000Z')""",
            [("z-first", "report-test-model", "Dropout", 0.8, 0.1),
             ("a-second", "second", "Graduate", 0.1, 0.8)],
        )
        latest = get_student_prediction_history(connection, "STU001")[0]
        item = next(row for row in summarize_cohort(connection).items if row["student_id"] == "STU001")
        assert latest["model_version_id"] == item["model_version_id"] == "second"
        assert latest["predicted_outcome"] == "Graduate" and item["risk_level"] == "Low"


def test_individual_and_aggregate_risk_match_with_out_of_order_history(administration_client):
    with connection_scope() as connection:
        # An older record inserted last must never displace the current estimate.
        connection.execute(
            """INSERT INTO predictions (prediction_id, student_id, requested_by_user_id,
                   model_version_id, predicted_outcome, prob_dropout, prob_enrolled,
                   prob_graduate, generated_at)
               VALUES ('early', 'STU001', 1, 'report-test-model', 'Graduate',
                       0.13, 0.22, 0.65, '2000-01-01T00:00:00.000Z')"""
        )
        create_prediction(
            connection, student_id="STU003", requested_by_user_id=1,
            model_version_id="report-test-model", predicted_outcome="Dropout",
            probabilities={"Graduate": 0.15, "Enrolled": 0.25, "Dropout": 0.60},
        )
        summary = summarize_cohort(connection)
        items = {item["student_id"]: item for item in summary.items}
        assert len(items) == len(summary.items) == 3
        assert items["STU001"]["probability"] == 0.8
        assert items["STU003"]["probability"] == 0.60
        assert items["STU002"]["probability"] == 0.8
        expected = Counter()
        for student, item in items.items():
            latest = connection.execute(
                """SELECT * FROM predictions WHERE student_id = ?
                   ORDER BY generated_at DESC, rowid DESC LIMIT 1""", (student,)
            ).fetchone()
            vector = {"Enrolled": latest["prob_enrolled"], "Graduate": latest["prob_graduate"],
                      "Dropout": latest["prob_dropout"]}
            level = determine_risk_level(latest["predicted_outcome"], vector)
            assert item["risk_level"] == level
            assert item["probability"] == vector[latest["predicted_outcome"]]
            expected[level] += 1
        assert summary.risk_level_counts == {"High": 2, "Medium": 0, "Low": 1}
        assert all(expected[level] == count for level, count in summary.risk_level_counts.items())
        assert summarize_cohort(connection, risk_level="Medium").items == []


def test_review_follow_up_and_reports_preserve_every_prediction(administration_client):
    headers = _headers(administration_client, "admin@example.test", "admin-pass")

    def snapshot(connection):
        return connection.execute("SELECT * FROM predictions ORDER BY student_id, rowid").fetchall()

    with connection_scope() as connection:
        original = snapshot(connection)
        before = summarize_cohort(connection)
        for row, action in zip(original, ("Overridden", "Dismissed")):
            record_prediction_review(
                connection, prediction_id=row["prediction_id"], actor_user_id=1,
                action=action, human_reviewed_outcome="Graduate" if action == "Overridden" else None,
                reason="Synthetic review",
            )
            assert snapshot(connection) == original
            action_id = create_follow_up(
                connection, student_id=row["student_id"], prediction_id=row["prediction_id"],
                created_by_user_id=1, assignee_user_id=1, action_type="Meeting",
                note="Synthetic follow-up", due_date="2027-01-01",
            )
            assert snapshot(connection) == original
            update_follow_up(connection, action_id=action_id, changed_by_user_id=1,
                             note="Scheduled", status="In progress")
            assert snapshot(connection) == original
    for path in ("/reports/cohort", "/reports/cohort/export"):
        response = administration_client.get(path, headers=headers)
        assert response.status_code == 200
        with connection_scope() as connection:
            assert snapshot(connection) == original
            assert summarize_cohort(connection) == before


def test_corrupt_latest_vector_does_not_restore_old_group(administration_client):
    with connection_scope() as connection:
        # Simulate a legacy invalid row in the isolated test database.
        connection.execute("PRAGMA ignore_check_constraints = ON")
        connection.execute(
            """INSERT INTO predictions (prediction_id, student_id, requested_by_user_id,
                      model_version_id, predicted_outcome, prob_dropout, prob_enrolled,
                      prob_graduate, generated_at)
               VALUES ('invalid', 'STU001', 1, 'report-test-model', 'Graduate',
                       0.1, 0.2, 1.5, '2099-01-01T00:00:00.000Z')"""
        )
        connection.execute("PRAGMA ignore_check_constraints = OFF")
        summary = summarize_cohort(connection, course="171", risk_level="High")
        assert summary.assessment_counts == {"Assessed": 1, "Not assessed": 0, "Invalid": 1}
        assert summary.items == []
        assert sum(summary.risk_level_counts.values()) == 0


def test_latest_model_risk_ignores_reviews_and_excludes_unassessed(administration_client):
    client = administration_client
    headers = _headers(client, "admin@example.test", "admin-pass")
    with connection_scope() as connection:
        connection.execute(
            """INSERT INTO students (student_id, synthetic_name, course, outcome, features_json)
               VALUES ('STU004', 'Test Student', '171', 'Graduate', '{}')"""
        )
        # Equal timestamps exercise the rowid tie-breaker across model versions.
        register_model_version(connection, model_version_id="new", artifact_path="new.joblib",
                               intended_use="Testing")
        connection.execute(
            """INSERT INTO predictions (prediction_id, student_id, requested_by_user_id,
                      model_version_id, predicted_outcome, prob_dropout, prob_enrolled,
                      prob_graduate, generated_at)
               SELECT 'latest', student_id, 1, 'new', 'Graduate', 0.1, 0.2, 0.7, generated_at
               FROM predictions WHERE student_id = 'STU001'"""
        )
        original = connection.execute("SELECT * FROM predictions ORDER BY rowid").fetchall()
        record_prediction_review(connection, prediction_id="latest", actor_user_id=1,
                                 action="Overridden", human_reviewed_outcome="Dropout", reason="Test")
        third = connection.execute(
            "SELECT prediction_id FROM predictions WHERE student_id = 'STU003'"
        ).fetchone()[0]
        record_prediction_review(connection, prediction_id=third, actor_user_id=1,
                                 action="Dismissed", reason="Test")

    report = client.get("/reports/cohort?course=171", headers=headers).json()
    assert report["assessment_counts"] == {"Assessed": 2, "Not assessed": 1, "Invalid": 0}
    assert report["risk_level_counts"] == {"High": 0, "Medium": 1, "Low": 1}
    assert report["total"] == 2
    latest = report["items"][0]
    assert latest["probability"] == 0.7
    assert latest["model_version_id"] == "new"
    assert latest["predicted_outcome"] == "Graduate"
    assert client.get("/reports/cohort?risk_level=High", headers=headers).json()["total"] == 0
    csv = client.get("/reports/cohort/export?course=171", headers=headers).text
    assert csv.count("STU001") == 1 and "STU004" not in csv
    with connection_scope() as connection:
        assert connection.execute("SELECT * FROM predictions ORDER BY rowid").fetchall() == original


def test_csv_export_is_content_complete_and_audited(
    administration_client: TestClient,
) -> None:
    administrator = _headers(administration_client, "admin@example.test", "admin-pass")

    exported = administration_client.get(
        "/reports/cohort/export",
        headers=administrator,
        params={"course": "171"},
    )
    audit = administration_client.get(
        "/admin/audit-events",
        headers=administrator,
        params={"action": "cohort_report_exported"},
    )

    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert "student_id,synthetic_name,course,predicted_outcome" in exported.text
    assert "STU001,Alex Morgan,171,Dropout" in exported.text
    assert "STU003,Maya Haddad,171,Enrolled" in exported.text
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    assert audit.json()["items"][0]["details"]["row_count"] == 2


def test_audit_log_is_paginated_and_filters_by_target_type(
    administration_client: TestClient,
) -> None:
    administrator = _headers(administration_client, "admin@example.test", "admin-pass")
    administration_client.post(
        "/admin/users",
        headers=administrator,
        json={
            "email": "audit@example.test",
            "full_name": "Audit User",
            "password": "audit-password",
            "role": "Advisor",
        },
    )

    response = administration_client.get(
        "/admin/audit-events",
        headers=administrator,
        params={"target_type": "user", "page": 1, "page_size": 1},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["total_pages"] == 1
    assert response.json()["items"][0]["action"] == "user_created"
def test_deactivated_user_existing_session_is_rejected(
    administration_client: TestClient,
) -> None:
    """ADM-01: Deactivated users must lose existing session access."""

    admin = _headers(
        administration_client, "admin@example.test", "admin-pass"
    )

    advisor = _headers(
        administration_client, "advisor@example.test", "advisor-pass"
    )

    before = administration_client.get(
        "/auth/me", headers=advisor
        
    )

    assert before.status_code == 200

    user_id = before.json()["id"]

    deactivate = administration_client.patch(
        f"/admin/users/{user_id}",
        headers=admin,
        json={"is_active": False},
    )

    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    after = administration_client.get(
        "/auth/me", headers=advisor
    )

    assert after.status_code == 401
def test_role_change_updates_existing_session_permissions(
    administration_client: TestClient,
) -> None:
    """ADM-02: Role changes must update existing session permissions."""

    admin = _headers(
        administration_client, "admin@example.test", "admin-pass"
    )

    advisor = _headers(
        administration_client, "advisor@example.test", "advisor-pass"
    )

    profile = administration_client.get(
        "/auth/me", headers=advisor
    )

    assert profile.status_code == 200
    user_id = profile.json()["id"]

    url = "/admin/audit-events"

    before = administration_client.get(url, headers=advisor)
    assert before.status_code == 403

    promote = administration_client.patch(
        f"/admin/users/{user_id}",
        headers=admin,
        json={"role": "Administrator"},
    )

    assert promote.status_code == 200
    assert promote.json()["role"] == "Administrator"

    allowed = administration_client.get(url, headers=advisor)
    assert allowed.status_code == 200

    demote = administration_client.patch(
        f"/admin/users/{user_id}",
        headers=admin,
        json={"role": "Advisor"},
    )

    assert demote.status_code == 200
    assert demote.json()["role"] == "Advisor"

    denied = administration_client.get(url, headers=advisor)
    assert denied.status_code == 403
def test_unauthorized_csv_export_is_rejected(
    administration_client: TestClient,
) -> None:
    """ADM-03: Prevent unauthorized access to CSV exports."""

    url = "/reports/cohort/export"

    unauthenticated = administration_client.get(url)

    assert unauthenticated.status_code == 401

    advisor = _headers(
        administration_client, "advisor@example.test", "advisor-pass"
    )

    forbidden = administration_client.get(url, headers=advisor)

    assert forbidden.status_code == 403
    assert "text/csv" not in forbidden.headers.get("content-type", "")
    assert "content-disposition" not in forbidden.headers
def test_empty_cohort_report_returns_zero_results(
    administration_client: TestClient,
) -> None:
    """ADM-04: Unmatched course filters must return an empty report."""

    admin = _headers(
        administration_client, "admin@example.test", "admin-pass"
    )

    response = administration_client.get(
        "/reports/cohort",
        headers=admin,
        params={"course": "NONEXISTENT-COURSE"},
    )

    assert response.status_code == 200

    report = response.json()

    assert report["course"] == "NONEXISTENT-COURSE"
    assert report["total"] == 0
    assert report["items"] == []
    assert all(value == 0 for value in report["counts"].values())
    assert all(value == 0 for value in report["risk_level_counts"].values())
    assert all(value == 0 for value in report["assessment_counts"].values())
def test_role_change_audit_log_accuracy(
    administration_client: TestClient,
) -> None:
    """ADM-05: Verify accurate audit records for role changes."""

    admin = _headers(
        administration_client, "admin@example.test", "admin-pass"
    )

    advisor = _headers(
        administration_client, "advisor@example.test", "advisor-pass"
    )

    profile = administration_client.get(
        "/auth/me", headers=advisor
    )

    assert profile.status_code == 200
    user_id = profile.json()["id"]

    update = administration_client.patch(
        f"/admin/users/{user_id}",
        headers=admin,
        json={"role": "Administrator"},
    )

    assert update.status_code == 200

    audit = administration_client.get(
        "/admin/audit-events",
        headers=admin,
        params={"action": "user_role_changed"},
    )

    assert audit.status_code == 200

    records = audit.json()["items"]

    assert len(records) == 1

    event = records[0]

    assert event["action"] == "user_role_changed"
    assert event["actor_email"] == "admin@example.test"
    assert event["target_type"] == "user"
    assert event["target_id"] == str(user_id)
    assert event["details"]["old_role"] == "Advisor"
    assert event["details"]["new_role"] == "Administrator"
    assert event["occurred_at"]
    assert event["event_id"]
def test_filtered_csv_matches_cohort_report(
    administration_client: TestClient,
) -> None:
    """ADM-06: Exported CSV must match the filtered cohort report."""

    import csv
    from io import StringIO

    admin = _headers(
        administration_client, "admin@example.test", "admin-pass"
    )

    filters = {"course": "171", "risk_level": "High"}

    report = administration_client.get(
        "/reports/cohort",
        headers=admin,
        params=filters,
    )

    exported = administration_client.get(
        "/reports/cohort/export",
        headers=admin,
        params=filters,
    )

    assert report.status_code == 200
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")

    rows = list(csv.DictReader(StringIO(exported.text)))
    items = report.json()["items"]

    assert len(rows) == len(items) == report.json()["total"] == 1

    row = rows[0]
    item = items[0]

    assert row["student_id"] == item["student_id"] == "STU001"
    assert row["synthetic_name"] == item["synthetic_name"]
    assert row["course"] == item["course"] == "171"
    assert row["risk_level"] == item["risk_level"] == "High"
    assert row["predicted_outcome"] == item["predicted_outcome"]
    assert row["model_version_id"] == item["model_version_id"]
    assert row["generated_at"] == item["generated_at"]
    assert float(row["probability"]) == pytest.approx(item["probability"])


def test_directories_limit_roles_fields_and_inactive_accounts(administration_client):
    client = administration_client
    admin = _headers(client, "admin@example.test", "admin-pass")
    advisor = _headers(client, "advisor@example.test", "advisor-pass")
    assert client.get("/admin/users", headers=advisor).status_code == 403
    assert client.get("/assignees", headers=admin).status_code == 403
    assert client.get("/assignees").status_code == 401
    with connection_scope() as db:
        db.execute("INSERT INTO users (email, full_name, password_hash, role, is_active) "
                   "VALUES ('off@example.test', 'Off', 'unused', 'Advisor', 0)")
    accounts = client.get("/admin/users", headers=admin).json()
    assert any(not row["is_active"] for row in accounts)
    assert all(set(row) == {"id", "email", "full_name", "role", "is_active"} for row in accounts)
    staff = client.get("/assignees", headers=advisor).json()
    assert {row["id"] for row in staff} == {row["id"] for row in accounts if row["is_active"]}
    assert all(set(row) == {"id", "full_name"} for row in staff)
