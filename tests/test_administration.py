"""Backend tests for v0.5.0 administration and cohort reporting."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth.security import hash_password
from src.db.database import get_connection
from src.db.predictions import create_prediction, register_model_version


@pytest.fixture
def administration_client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "administration.sqlite"))
    with TestClient(app) as client:
        with get_connection() as connection:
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
