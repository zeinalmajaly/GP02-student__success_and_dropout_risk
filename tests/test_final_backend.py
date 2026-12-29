"""Final-integration checks for backend initialization, persistence, and permissions."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
import sqlite3

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth.security import hash_password
from src.db.database import connection_scope, initialize_database


REQUIRED_TABLES = {
    "users",
    "students",
    "sessions",
    "model_versions",
    "predictions",
    "prediction_reviews",
    "audit_events",
    "follow_up_actions",
    "follow_up_status_history",
}


@pytest.fixture
def clean_backend(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    database_path = tmp_path / "clean-final-backend.sqlite"
    monkeypatch.setenv("APP_DB_PATH", str(database_path))
    initialize_database()
    yield database_path


def _insert_staff_user(email: str, role: str) -> None:
    with connection_scope() as connection:
        connection.execute(
            "INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
            (email, "Final Integration User", hash_password("Password123"), role),
        )


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Password123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_clean_database_initializes_complete_schema_and_foreign_keys(
    clean_backend: Path,
) -> None:
    with closing(sqlite3.connect(clean_backend)) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]

    assert REQUIRED_TABLES <= tables
    assert foreign_keys == 0

    with connection_scope() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_api_reports_final_release_version(clean_backend: Path) -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["version"] == "1.0.0"


def test_login_session_survives_backend_restart_and_logout_invalidates_it(
    clean_backend: Path,
) -> None:
    _insert_staff_user("advisor@example.test", "Advisor")

    with TestClient(app) as client:
        headers = _login(client, "advisor@example.test")
        assert client.get("/auth/me", headers=headers).status_code == 200

    with TestClient(app) as restarted_client:
        assert restarted_client.get("/auth/me", headers=headers).status_code == 200
        assert restarted_client.post("/auth/logout", headers=headers).status_code == 204

    with TestClient(app) as final_client:
        assert final_client.get("/auth/me", headers=headers).status_code == 401


def test_role_permissions_and_deactivated_account_are_enforced(
    clean_backend: Path,
) -> None:
    _insert_staff_user("advisor@example.test", "Advisor")
    _insert_staff_user("admin@example.test", "Administrator")

    with TestClient(app) as client:
        advisor = _login(client, "advisor@example.test")
        administrator = _login(client, "admin@example.test")

        assert client.get("/auth/advisor-only", headers=advisor).status_code == 200
        assert client.get("/auth/administrator-only", headers=advisor).status_code == 403
        assert client.get("/auth/administrator-only", headers=administrator).status_code == 200
        assert client.get("/auth/advisor-only", headers=administrator).status_code == 403

        with connection_scope() as connection:
            connection.execute(
                "UPDATE users SET is_active = 0 WHERE email = ?",
                ("advisor@example.test",),
            )

        assert client.get("/auth/advisor-only", headers=advisor).status_code == 401
