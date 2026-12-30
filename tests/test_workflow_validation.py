"""Member 4 validation tests for the v0.4.0 workflow and session security."""

import pytest

from src.db.database import get_connection
from src.db.predictions import create_prediction, register_model_version

STATUSES = ["Open", "In progress", "Resolved", "Closed"]
VALID = {("Open", "In progress"), ("In progress", "Resolved"), ("Resolved", "Closed")}
INVALID = [(a, b) for a in STATUSES for b in STATUSES if (a, b) not in VALID]


def query(sql, values=()):
    connection = get_connection()
    try:
        rows = connection.execute(sql, values).fetchall()
        connection.commit()
        return rows
    finally:
        connection.close()


def audit_actions(target_id):
    rows = query(
        "SELECT action FROM audit_events WHERE target_id = ? ORDER BY rowid",
        (target_id,),
    )
    return [row["action"] for row in rows]


def user_id(email):
    return query("SELECT id FROM users WHERE email = ?", (email,))[0]["id"]


@pytest.fixture
def advisor(advisor_token):
    return {"Authorization": f"Bearer {advisor_token}"}


@pytest.fixture
def admin(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def prediction_id(client):
    advisor_id = user_id("advisor@example.test")
    connection = get_connection()
    try:
        connection.execute(
            "INSERT INTO students (student_id, synthetic_name, course, outcome) "
            "VALUES ('STU0001', 'Student 0001', '171', 'Dropout')"
        )
        register_model_version(
            connection,
            model_version_id="test-model",
            artifact_path="models/test-model.joblib",
            intended_use="Test",
        )
        saved_id = create_prediction(
            connection,
            student_id="STU0001",
            requested_by_user_id=advisor_id,
            model_version_id="test-model",
            predicted_outcome="Dropout",
            probabilities={"Dropout": 0.7, "Enrolled": 0.2, "Graduate": 0.1},
        )
        connection.commit()
        return saved_id
    finally:
        connection.close()


@pytest.fixture
def follow_up_id(client, advisor, prediction_id):
    response = client.post(
        "/students/STU0001/follow-ups",
        headers=advisor,
        json={
            "assignee_user_id": user_id("advisor@example.test"),
            "prediction_id": prediction_id,
            "action_type": "Check-in",
            "note": "Initial note",
            "due_date": "2027-01-15",
        },
    )
    assert response.status_code == 201
    return response.json()["action_id"]


def move_to(client, headers, action_id, target):
    for status in STATUSES[1 : STATUSES.index(target) + 1]:
        response = client.patch(
            f"/follow-ups/{action_id}", headers=headers, json={"status": status}
        )
        assert response.status_code == 200


@pytest.mark.parametrize(("current", "requested"), INVALID)
def test_every_invalid_transition_changes_nothing(
    client, advisor, follow_up_id, current, requested
):
    """WFV-01: Invalid transitions leave status, history and audit unchanged."""
    move_to(client, advisor, follow_up_id, current)
    url = "/students/STU0001/follow-ups"
    before = client.get(url, headers=advisor).json()
    audit_before = audit_actions(follow_up_id)

    response = client.patch(
        f"/follow-ups/{follow_up_id}", headers=advisor, json={"status": requested}
    )

    assert response.status_code == 422
    assert before[0]["status"] == current
    assert client.get(url, headers=advisor).json() == before
    assert audit_actions(follow_up_id) == audit_before


def test_follow_up_changes_are_audited(client, advisor, follow_up_id):
    """WFV-02: Creating and updating a follow-up records who did it."""
    move_to(client, advisor, follow_up_id, "In progress")

    rows = query(
        "SELECT action, actor_user_id, target_type FROM audit_events "
        "WHERE target_id = ? ORDER BY rowid",
        (follow_up_id,),
    )

    assert [row["action"] for row in rows] == ["follow_up_created", "follow_up_updated"]
    assert {row["actor_user_id"] for row in rows} == {user_id("advisor@example.test")}
    assert {row["target_type"] for row in rows} == {"follow_up"}


REVIEWS = [
    ("accept", None),
    ("override", {"override_outcome": "Graduate", "reason": "New evidence"}),
    ("dismiss", {"reason": "Not suitable"}),
]


@pytest.mark.parametrize(("action", "body"), REVIEWS)
def test_only_a_signed_in_advisor_can_review(client, admin, prediction_id, action, body):
    """WFV-03: Refused reviews save no review and no review audit event."""
    url = f"/predictions/{prediction_id}/{action}"

    assert client.post(url, json=body).status_code == 401
    assert client.post(url, headers=admin, json=body).status_code == 403
    assert query(
        "SELECT 1 FROM prediction_reviews WHERE prediction_id = ?", (prediction_id,)
    ) == []
    assert audit_actions(prediction_id) == ["prediction_requested"]


@pytest.mark.parametrize(
    ("action", "body"),
    [
        ("override", {"override_outcome": "Graduate"}),
        ("override", {"override_outcome": "Graduate", "reason": "   "}),
        ("dismiss", {}),
        ("dismiss", {"reason": "   "}),
    ],
)
def test_missing_reason_saves_nothing(client, advisor, prediction_id, action, body):
    """WFV-04: A missing or blank reason saves no review and no review audit event."""
    response = client.post(
        f"/predictions/{prediction_id}/{action}", headers=advisor, json=body
    )

    assert response.status_code == 422
    assert query(
        "SELECT 1 FROM prediction_reviews WHERE prediction_id = ?", (prediction_id,)
    ) == []
    assert audit_actions(prediction_id) == ["prediction_requested"]


def test_empty_and_unknown_follow_up_updates_are_rejected(client, advisor, follow_up_id):
    """WFV-05: Empty updates return 422 and unknown follow-ups return 404."""
    empty = client.patch(f"/follow-ups/{follow_up_id}", headers=advisor, json={})
    unknown = client.patch(
        "/follow-ups/does-not-exist", headers=advisor, json={"note": "Hello"}
    )

    assert empty.status_code == 422
    assert unknown.status_code == 404


def test_expired_session_is_rejected(client, advisor):
    """WFV-06: A token that worked before expiry stops working after it."""
    assert client.get("/auth/me", headers=advisor).status_code == 200

    query("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'")

    assert client.get("/auth/me", headers=advisor).status_code == 401
