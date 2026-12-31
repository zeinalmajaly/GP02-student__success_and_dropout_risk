"""Focused tests for authenticated frontend API calls and outcome charts."""
from __future__ import annotations

from pathlib import Path
import re
from unittest.mock import MagicMock, Mock

import pytest

from src.dashboard import api_client, components


@pytest.mark.parametrize("method", ["model_metadata", "model_performance", "global_feature_importance"])
def test_model_client_rejects_fallback_to_another_version(monkeypatch, method):
    client = api_client.APIClient(token="test")
    monkeypatch.setattr(client, "_request", lambda *args: {"model_version_id": "current"})
    with pytest.raises(api_client.APIError, match="does not match"):
        getattr(client, method)("historical")


def test_model_information_pins_the_selected_version(monkeypatch):
    from streamlit.testing.v1 import AppTest

    calls = []

    def request(self, method, path, **kwargs):
        calls.append(path)
        if path == "/models/active":
            return {"model_version_id": "current"}
        if path == "/dashboard/outcomes":
            return {"counts": {}, "total": 0}
        version = path.split("/")[2]
        if path.endswith("/metadata"):
            return {"model_version_id": version, "known_limitations": [f"Limit for {version}"]}
        raise api_client.APIError("Missing report", 503)

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Model Limitations"
    view.session_state["prediction_history_cache"] = {"STU001": [{"model_version_id": "past"}]}
    view.run()
    assert not view.exception
    assert "/models/current/performance" in calls
    calls.clear()
    view.selectbox[0].select("past").run()
    assert not view.exception
    assert "/models/past/metadata" in calls and "/models/past/performance" in calls
    assert "/models/past/feature-importance" in calls
    assert not any("/models/current/" in path for path in calls)
    assert any("Limit for past" in item.value for item in view.markdown)
    assert any("unavailable for past" in item.value for item in view.info)
    view.session_state["current_page"] = "Dashboard"
    view.run()
    assert not view.exception
    assert "/models/current/feature-importance" in calls


def test_failed_prediction_request_does_not_leave_old_result_as_current(monkeypatch):
    from streamlit.testing.v1 import AppTest

    calls = []

    def request(self, method, path, **kwargs):
        calls.append((method, path))
        if path == "/students":
            return {
                "items": [{"student_id": "STU001", "synthetic_name": "Student 1", "course": "171"}],
                "page": 1,
                "total_pages": 1,
                "total": 1,
            }
        if path == "/students/STU001/predictions":
            return []
        if path == "/students/STU001":
            return {"student_id": "STU001", "synthetic_name": "Student 1", "course": "171", "features": {}}
        if path == "/students/STU001/follow-ups":
            return []
        if method == "POST" and path == "/students/STU001/predictions":
            raise api_client.APIError("Model unavailable", 503)
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Prediction"
    view.session_state["prediction_student_selector"] = "STU001"
    view.session_state["latest_prediction"] = {
        "student_id": "STU001",
        "prediction_id": "old-prediction",
        "predicted_outcome": "Graduate",
        "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
    }

    view.run()
    assert not view.exception
    view.button(key="request_student_prediction").click().run()

    assert not view.exception
    assert "latest_prediction" not in view.session_state
    assert ("POST", "/students/STU001/predictions") in calls


def test_successful_prediction_is_added_to_review_selector_immediately(monkeypatch):
    from streamlit.testing.v1 import AppTest

    prediction_id = "new-prediction-id"
    previous = []

    def request(self, method, path, **kwargs):
        if path == "/students":
            return {
                "items": [{"student_id": "STU001", "synthetic_name": "Student 1", "course": "171"}],
                "page": 1,
                "total_pages": 1,
                "total": 1,
            }
        if path == "/students/STU001/predictions" and method == "GET":
            return previous
        if path == "/students/STU001/predictions" and method == "POST":
            return {
                "prediction_id": prediction_id,
                "student_id": "STU001",
                "predicted_outcome": "Dropout",
                "probabilities": {"Dropout": 0.7, "Enrolled": 0.2, "Graduate": 0.1},
                "generated_at": "2026-12-30T12:27:00Z",
                "review": None,
                "explanation_factors": [],
            }
        if path == "/students/STU001":
            return {
                "student_id": "STU001",
                "synthetic_name": "Student 1",
                "course": "171",
                "features": {"Previous qualification (grade)": 122},
            }
        if path == "/students/STU001/follow-ups":
            return []
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Prediction"
    view.session_state["prediction_student_selector"] = "STU001"
    view.run()

    view.button(key="request_student_prediction").click().run()

    assert not view.exception
    selector = view.selectbox(key="prediction_review_selector")
    assert selector.value == prediction_id
    assert any(metric.value == "122 / 200" for metric in view.metric)
    assert sum("not an automatic decision" in item.value for item in view.info) >= 3

    previous.append(view.session_state["latest_prediction"])
    prediction_id = "second-prediction-id"
    view.button(key="request_student_prediction").click().run()
    assert not view.exception
    selector = view.selectbox(key="prediction_review_selector")
    assert selector.value == prediction_id
    assert len(set(selector.options)) == 2


def test_prediction_page_handles_empty_student_search_results(monkeypatch):
    from streamlit.testing.v1 import AppTest

    def request(self, method, path, **kwargs):
        if path == "/students":
            return {"items": [], "page": 1, "page_size": 50, "total": 0, "total_pages": 0}
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Prediction"
    view.session_state["prediction_student_selector"] = "STU001"

    view.run()

    assert not view.exception
    assert view.session_state["prediction_student_id"] is None
    assert any("No students match this search" in item.value for item in view.info)


def test_student_profile_shortcut_opens_selected_prediction_workflow(monkeypatch):
    from streamlit.testing.v1 import AppTest

    def request(self, method, path, **kwargs):
        if path == "/students/STU001":
            return {
                "student_id": "STU001",
                "synthetic_name": "Student 1",
                "course": "171",
                "outcome": "Enrolled",
                "features": {},
            }
        if path == "/students":
            return {
                "items": [{"student_id": "STU001", "synthetic_name": "Student 1", "course": "171"}],
                "page": 1,
                "total_pages": 1,
                "total": 1,
            }
        if path in {"/students/STU001/predictions", "/students/STU001/follow-ups"}:
            return []
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Profile"
    view.session_state["selected_student_id"] = "STU001"
    view.run()

    assert not view.exception
    view.button(key="profile_prediction_STU001").click().run()

    assert not view.exception
    assert view.session_state["current_page"] == "Student Prediction"
    assert view.session_state["prediction_student_selector"] == "STU001"


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self.ok = status_code < 400
        self.status_code = status_code
        self.content = b"" if status_code == 204 else (text.encode("utf-8") if text else b"{}")
        self.text = text
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_all_protected_api_calls_send_bearer_token(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        status = 204 if url.endswith("/auth/logout") else 200
        if "/models/" in url:
            return FakeResponse({"model_version_id": url.split("/")[-2]})
        return FakeResponse(status_code=status)

    monkeypatch.setattr(api_client.requests, "request", fake_request)
    client = api_client.APIClient("http://api.test", token="session-token")
    client.current_user()
    client.outcome_summary()
    client.list_students(
        page=2,
        page_size=10,
        search="STU",
        course="171",
        outcome="Graduate",
        predicted_outcome="Dropout",
    )
    client.student_profile("STU0001")
    client.student_prediction_history("STU0001")
    client.global_feature_importance("student-outcome-v0.2.0")
    client.logout()

    assert len(calls) == 7
    assert all(call[2]["headers"]["Authorization"] == "Bearer session-token" for call in calls)
    assert calls[1][1].endswith("/dashboard/outcomes")
    assert calls[2][2]["params"] == {
        "page": 2,
        "page_size": 10,
        "search": "STU",
        "course": "171",
        "outcome": "Graduate",
        "predicted_outcome": "Dropout",
    }
    assert calls[3][1].endswith("/students/STU0001")
    assert calls[4][1].endswith("/students/STU0001/predictions")
    assert calls[5][0] == "GET" and calls[5][1].endswith("/models/student-outcome-v0.2.0/feature-importance")
    assert calls[6][0] == "POST" and calls[6][1].endswith("/auth/logout")


@pytest.mark.parametrize(
    "operation",
    [
        lambda client: client.current_user(),
        lambda client: client.outcome_summary(),
        lambda client: client.list_students(),
        lambda client: client.student_profile("STU0001"),
        lambda client: client.student_prediction_history("STU0001"),
        lambda client: client.global_feature_importance("student-outcome-v0.2.0"),
        lambda client: client.logout(),
    ],
)
def test_protected_api_calls_without_token_are_rejected_locally(monkeypatch, operation):
    request = Mock()
    monkeypatch.setattr(api_client.requests, "request", request)
    with pytest.raises(api_client.APIError) as error:
        operation(api_client.APIClient("http://api.test"))
    assert error.value.status_code == 401
    request.assert_not_called()


def test_login_does_not_require_bearer_token(monkeypatch):
    request = Mock(return_value=FakeResponse({"access_token": "new-token", "user": {}}))
    monkeypatch.setattr(api_client.requests, "request", request)
    result = api_client.APIClient("http://api.test").login("advisor@example.test", "secret")
    assert result["access_token"] == "new-token"
    assert "Authorization" not in request.call_args.kwargs["headers"]


def test_v05_administration_and_performance_api_calls_use_authenticated_routes(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        if url.endswith("/reports/cohort/export"):
            return FakeResponse(status_code=200, text="student_id\nSTU001")
        if "/models/" in url:
            return FakeResponse({"model_version_id": url.split("/")[-2]})
        return FakeResponse({"ok": True})

    monkeypatch.setattr(api_client.requests, "request", fake_request)
    client = api_client.APIClient("http://api.test", token="admin-token")

    client.cohort_report(course="171", risk_level="High")
    client.export_cohort_report(course="171", risk_level="High")
    client.create_user(
        email="new@example.test",
        full_name="New Advisor",
        password="temporary-password",
        role="Advisor",
    )
    client.update_user(7, role="Administrator", is_active=False)
    client.audit_events(page=2, page_size=50, action="user_created", target_type="user")
    client.model_performance("student-outcome-v0.2.0")

    assert [call[0] for call in calls] == ["GET", "GET", "POST", "PATCH", "GET", "GET"]
    assert calls[0][1].endswith("/reports/cohort")
    assert calls[0][2]["params"] == {"course": "171", "risk_level": "High"}
    assert calls[1][1].endswith("/reports/cohort/export")
    assert calls[1][2]["params"] == {"course": "171", "risk_level": "High"}
    assert calls[2][1].endswith("/admin/users")
    assert calls[3][1].endswith("/admin/users/7")
    assert calls[4][2]["params"] == {
        "page": 2,
        "page_size": 50,
        "action": "user_created",
        "target_type": "user",
    }
    assert calls[5][1].endswith("/models/student-outcome-v0.2.0/performance")
    assert all(
        call[2]["headers"]["Authorization"] == "Bearer admin-token"
        for call in calls
    )


def test_review_and_follow_up_api_calls_use_authenticated_routes(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse({"ok": True})

    monkeypatch.setattr(api_client.requests, "request", fake_request)
    client = api_client.APIClient("http://api.test", token="advisor-token")
    client.accept_prediction("pred-1")
    client.override_prediction("pred-2", "Graduate", "Reviewed evidence")
    client.dismiss_prediction("pred-3", "Insufficient information")
    client.student_follow_up_history("STU0001")
    client.create_follow_up(
        "STU0001",
        assignee_user_id=7,
        action_type="Check-in",
        note="Contact the student",
        due_date="2026-12-31",
        prediction_id="pred-2",
    )
    client.update_follow_up("action-1", status="In progress", note="Contacted")

    assert [call[0] for call in calls] == ["POST", "POST", "POST", "GET", "POST", "PATCH"]
    assert calls[0][1].endswith("/predictions/pred-1/accept")
    assert calls[1][1].endswith("/predictions/pred-2/override")
    assert calls[1][2]["json"] == {
        "override_outcome": "Graduate",
        "reason": "Reviewed evidence",
    }
    assert calls[2][1].endswith("/predictions/pred-3/dismiss")
    assert calls[3][1].endswith("/students/STU0001/follow-ups")
    assert calls[4][2]["json"]["prediction_id"] == "pred-2"
    assert calls[5][1].endswith("/follow-ups/action-1")
    assert calls[5][2]["json"] == {"note": "Contacted", "status": "In progress"}
    assert all(
        call[2]["headers"]["Authorization"] == "Bearer advisor-token"
        for call in calls
    )


def test_review_and_follow_up_api_calls_without_token_are_rejected(monkeypatch):
    request = Mock()
    monkeypatch.setattr(api_client.requests, "request", request)
    client = api_client.APIClient("http://api.test")

    operations = [
        lambda: client.accept_prediction("pred-1"),
        lambda: client.override_prediction("pred-1", "Graduate", "Reason"),
        lambda: client.dismiss_prediction("pred-1", "Reason"),
        lambda: client.student_follow_up_history("STU0001"),
        lambda: client.create_follow_up(
            "STU0001",
            assignee_user_id=7,
            action_type="Check-in",
            note="Contact student",
            due_date="2026-12-31",
        ),
        lambda: client.update_follow_up("action-1", note="Contacted"),
    ]
    for operation in operations:
        with pytest.raises(api_client.APIError) as error:
            operation()
        assert error.value.status_code == 401
    request.assert_not_called()


def test_prediction_review_summary_labels_model_and_human_outcomes_separately(monkeypatch):
    headings = []
    messages = []
    rendered = []
    monkeypatch.setattr(components.st, "markdown", headings.append)
    monkeypatch.setattr(components.st, "info", messages.append)
    monkeypatch.setattr(components.st, "write", rendered.append)

    components.prediction_review_summary({
        "predicted_outcome": "Dropout",
        "review": {
            "action": "Overridden",
            "human_reviewed_outcome": "Graduate",
            "reason": "Reviewed evidence",
            "reviewed_at": "2026-12-27T12:34:00Z",
        },
    })

    assert headings[0] == "#### HUMAN REVIEW"
    assert "**Review status:** Overridden" in headings
    assert "**Reviewed outcome:** Graduate" in headings
    assert "**Review timestamp:** 27/12/2026 12:34" in headings
    assert rendered == ["Reviewed evidence"]
    assert not messages


def test_prediction_review_summary_shows_pending_without_changing_model_output(monkeypatch):
    messages = []
    headings = []
    monkeypatch.setattr(components.st, "markdown", headings.append)
    monkeypatch.setattr(components.st, "info", messages.append)

    components.prediction_review_summary({"predicted_outcome": "Dropout", "review": None})

    assert headings == ["#### HUMAN REVIEW"]
    assert messages == ["Review status: Pending. No Advisor review has been recorded."]


def test_prediction_review_summary_marks_dismissed_outcome_unassigned(monkeypatch):
    headings = []
    rendered = []
    monkeypatch.setattr(components.st, "markdown", headings.append)
    monkeypatch.setattr(components.st, "write", rendered.append)

    components.prediction_review_summary({
        "predicted_outcome": "Dropout",
        "review": {
            "action": "Dismissed",
            "human_reviewed_outcome": None,
            "reason": "Insufficient evidence",
            "reviewed_at": "2026-12-27T12:34:00Z",
        },
    })

    assert "**Review status:** Dismissed" in headings
    assert "**Reviewed outcome:** None - no reviewed outcome was assigned" in headings
    assert rendered == ["Insufficient evidence"]


@pytest.mark.parametrize("status", ["Pending", "Accepted", "Overridden", "Dismissed"])
def test_prediction_review_option_label_uses_student_context_and_review_status(status):
    prediction_id = "fd0a842f-c056-4517-8be0-3351c8098c6b"
    review = None if status == "Pending" else {"action": status}

    label = components.prediction_review_option_label({
        "prediction_id": prediction_id,
        "student_id": "STU0001",
        "predicted_outcome": "Dropout",
        "generated_at": "2026-12-27T12:34:00Z",
        "review": review,
    })

    assert prediction_id not in label
    assert "STU0001" in label
    assert "Dropout" in label
    assert "27 Dec 2026" in label
    assert status in label


def test_prediction_review_option_label_does_not_invent_missing_student_or_time():
    label = components.prediction_review_option_label({
        "prediction_id": "prediction-internal-id",
        "predicted_outcome": "Graduate",
        "review": None,
    })

    assert "Student ID unavailable" in label
    assert "Not available" in label
    assert "prediction-internal-id" not in label


def test_prediction_review_dropdown_uses_readable_context_and_keeps_uuid_value(monkeypatch):
    from streamlit.testing.v1 import AppTest

    prediction_id = "fd0a842f-c056-4517-8be0-3351c8098c6b"

    def request(self, method, path, **kwargs):
        if path == "/students":
            return {"items": [{"student_id": "STU0001", "synthetic_name": "Student One", "course": "171"}], "page": 1, "total_pages": 1}
        if path == "/students/STU0001/predictions":
            return [{
                "prediction_id": prediction_id,
                "student_id": "STU0001",
                "predicted_outcome": "Dropout",
                "probabilities": {"Dropout": 0.7, "Enrolled": 0.2, "Graduate": 0.1},
                "generated_at": "2026-12-27T12:34:00Z",
                "review": None,
                "explanation_factors": [],
            }]
        if path == "/students/STU0001":
            return {"student_id": "STU0001", "synthetic_name": "Student One", "course": "171", "features": {}}
        if path == "/students/STU0001/follow-ups":
            return []
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Prediction"
    view.session_state["prediction_student_selector"] = "STU0001"
    view.run()

    assert not view.exception
    selector = view.selectbox(key="prediction_review_selector")
    visible_label = selector.format_func(selector.value)
    assert selector.value == prediction_id
    assert prediction_id not in visible_label
    assert "STU0001" in visible_label
    assert "Dropout" in visible_label
    assert "27 Dec 2026" in visible_label
    assert "Pending" in visible_label
    assert any("ORIGINAL MODEL PREDICTION" in item.value for item in view.caption)
    assert any("Review status: Pending" in item.value for item in view.info)


@pytest.mark.parametrize("action", ["accept", "override", "dismiss"])
def test_prediction_review_actions_keep_uuid_for_api_requests(monkeypatch, action):
    from streamlit.testing.v1 import AppTest

    prediction_id = "fd0a842f-c056-4517-8be0-3351c8098c6b"
    calls = []

    def request(self, method, path, **kwargs):
        calls.append((method, path, kwargs))
        if path == "/students":
            return {"items": [{"student_id": "STU0001", "synthetic_name": "Student One", "course": "171"}], "page": 1, "total_pages": 1}
        if path == "/students/STU0001/predictions":
            return [{
                "prediction_id": prediction_id,
                "student_id": "STU0001",
                "predicted_outcome": "Dropout",
                "probabilities": {"Dropout": 0.7, "Enrolled": 0.2, "Graduate": 0.1},
                "generated_at": "2026-12-27T12:34:00Z",
                "review": None,
                "explanation_factors": [],
            }]
        if path == "/students/STU0001":
            return {"student_id": "STU0001", "synthetic_name": "Student One", "course": "171", "features": {}}
        if path == "/students/STU0001/follow-ups":
            return []
        if method == "POST" and path.startswith(f"/predictions/{prediction_id}/"):
            return {"ok": True}
        if path == "/assignees":
            return [{"id": 1, "full_name": "Advisor"}]
        raise AssertionError(f"Unexpected API request: {method} {path}")

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.session_state["user"] = {"role": "Advisor", "id": 1, "full_name": "Advisor"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = "Student Prediction"
    view.session_state["prediction_student_selector"] = "STU0001"
    if action == "override":
        view.session_state[f"review_reason_{prediction_id}"] = "Reviewed course history"
        view.session_state[f"review_outcome_{prediction_id}"] = "Graduate"
    elif action == "dismiss":
        view.session_state[f"dismiss_reason_{prediction_id}"] = "Insufficient recent information"
    view.run()

    if action == "accept":
        view.button(key=f"accept_prediction_{prediction_id}").click().run()
        expected_path = f"/predictions/{prediction_id}/accept"
        expected_payload = None
    elif action == "override":
        view.button(key=f"review_override_submit_{prediction_id}").click().run()
        expected_path = f"/predictions/{prediction_id}/override"
        expected_payload = {"override_outcome": "Graduate", "reason": "Reviewed course history"}
    else:
        view.button(key=f"review_dismiss_submit_{prediction_id}").click().run()
        expected_path = f"/predictions/{prediction_id}/dismiss"
        expected_payload = {"reason": "Insufficient recent information"}

    assert not view.exception
    review_call = next(call for call in calls if call[1] == expected_path)
    assert review_call[0] == "POST"
    if expected_payload is not None:
        assert review_call[2]["json"] == expected_payload
    assert any("ORIGINAL MODEL PREDICTION" in item.value for item in view.caption)

def _contrast_ratio(first, second):
    def luminance(color):
        channels = [value / 255 for value in bytes.fromhex(color.lstrip("#"))]
        red, green, blue = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
        ]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    low, high = sorted([luminance(first), luminance(second)])
    return (high + 0.05) / (low + 0.05)


def test_fixed_surfaces_meet_normal_text_contrast(monkeypatch):
    markdown = Mock()
    monkeypatch.setattr(components.st, "markdown", markdown)
    components.apply_theme()
    colors = dict(re.findall(r"--([a-z-]+): (#[0-9a-f]{6});", markdown.call_args.args[0]))
    for text, surfaces in {
        "on-navy": ["nav-surface", "action", "action-hover"],
        "on-highlight": ["highlight", "highlight-hover"],
        "on-inactive": ["inactive"],
    }.items():
        for surface in surfaces:
            assert _contrast_ratio(colors[text], colors[surface]) >= 4.5, surface


def test_outcome_charts_use_real_counts_and_show_percentages(monkeypatch):
    rendered = []
    monkeypatch.setattr(components.st, "plotly_chart", lambda figure, **kwargs: rendered.append((figure, kwargs)))
    counts = {"Dropout": 2, "Enrolled": 3, "Graduate": 5}

    components.outcome_chart(counts)
    components.outcome_bar_chart(counts)

    donut, donut_kwargs = rendered[0]
    assert list(donut.data[0].values) == [2, 3, 5]
    assert list(donut.data[0].labels) == ["Dropout", "Enrolled", "Graduate"]
    assert donut.data[0].texttemplate == "%{value:,}<br>%{percent}"
    assert donut_kwargs["width"] == "stretch"
    bars, bar_kwargs = rendered[1]
    assert sum(int(value) for trace in bars.data for value in trace.y) == 10
    assert all("Share:" in trace.hovertemplate for trace in bars.data)
    assert bar_kwargs["config"]["responsive"] is True
    for figure in (donut, bars):
        assert figure.layout.paper_bgcolor is None
        assert figure.layout.font.color is None
        hover = figure.layout.hoverlabel
        assert _contrast_ratio(hover.font.color, hover.bgcolor) >= 4.5
    for fill in donut.data[0].marker.colors:
        assert _contrast_ratio(donut.data[0].insidetextfont.color, fill) >= 4.5
    assert all(trace.textfont.color is None for trace in bars.data)


def test_global_importance_chart_sorts_features_and_uses_requested_axis_label(monkeypatch):
    rendered = []
    monkeypatch.setattr(components.st, "plotly_chart", lambda figure, **kwargs: rendered.append((figure, kwargs)))
    components.global_feature_importance_chart({
        "features": [
            {"feature_name": "Lower importance", "mean_absolute_contribution": 0.02},
            {"feature_name": "Highest importance", "mean_absolute_contribution": 0.12},
        ]
    })

    figure, options = rendered[0]
    assert list(figure.data[0].y) == ["Highest importance", "Lower importance"]
    assert list(figure.data[0].x) == [0.12, 0.02]
    assert figure.layout.title.text == "Global Feature Importance"
    assert figure.layout.title.font.color is None
    assert figure.layout.yaxis.tickfont.color is None
    assert figure.layout.xaxis.title.text == "Mean absolute SHAP"
    assert options["config"]["responsive"] is True


def test_global_importance_chart_handles_unavailable_data(monkeypatch):
    messages = []
    monkeypatch.setattr(components.st, "info", messages.append)
    components.global_feature_importance_chart({"features": []})
    assert messages == ["Global feature importance is not available for this model yet."]


def test_prediction_explanation_uses_plain_language_groups_and_sorted_factors(monkeypatch):
    headings = []
    captions = []
    infos = []
    columns = []
    monkeypatch.setattr(components.st, "markdown", headings.append)
    monkeypatch.setattr(components.st, "caption", captions.append)
    monkeypatch.setattr(components.st, "info", infos.append)
    monkeypatch.setattr(components.st, "container", lambda **kwargs: MagicMock())

    def make_columns(spec):
        count = len(spec) if isinstance(spec, (list, tuple)) else spec
        created = [Mock() for _ in range(count)]
        columns.extend(created)
        return created

    monkeypatch.setattr(components.st, "columns", make_columns)

    components.prediction_explanation({
        "explanation_factors": [
            {"feature_name": "Smaller increase", "feature_value": 2, "contribution": 0.1},
            {"feature_name": "Decrease", "feature_value": 3, "contribution": -0.5},
            {"feature_name": "Larger increase", "feature_value": 4, "contribution": 0.2},
            {"feature_name": "No change", "feature_value": 0, "contribution": 0.0},
        ]
    })

    assert "### Why This Prediction?" in headings
    assert "#### Model Explanation" in headings
    assert "#### Factors Increasing the Predicted Probability" in headings
    assert "#### Factors Decreasing the Predicted Probability" in headings
    feature_labels = [column.markdown.call_args.args[0] for column in columns if column.markdown.called]
    assert feature_labels == ["**Larger increase**", "**Smaller increase**", "**Decrease**", "**No change**"]
    assert any("tree-path explanation" in caption for caption in captions)
    assert "Neither explanation proves that a feature causes a student to drop out or graduate." in captions
    assert all(column.metric.call_args.args[0] == "SHAP Contribution" for column in columns if column.metric.called)
    assert any(column.caption.call_args.args[0].startswith("Feature Value:") for column in columns if column.caption.called)
    assert any(column.success.called for column in columns)
    assert any(column.error.called for column in columns)
    assert any("↑ Raises the chance of predicted outcome" in column.success.call_args.args[0] for column in columns if column.success.called)
    assert any("↓ Lowers the chance of predicted outcome" in column.error.call_args.args[0] for column in columns if column.error.called)
    assert any(column.info.call_args.args[0] == "→ No change" for column in columns if column.info.called)
    assert not infos


def test_prediction_explanation_handles_missing_factors(monkeypatch):
    messages = []
    monkeypatch.setattr(components.st, "info", messages.append)
    monkeypatch.setattr(components.st, "markdown", Mock())
    monkeypatch.setattr(components.st, "caption", Mock())
    components.prediction_explanation({"explanation_factors": []})
    assert messages == ["An explanation is not available for this prediction yet."]


def test_model_performance_summary_renders_held_out_metrics(monkeypatch):
    markdown = []
    captions = []
    columns = []
    dataframes = []
    monkeypatch.setattr(components.st, "markdown", markdown.append)
    monkeypatch.setattr(components.st, "caption", captions.append)
    monkeypatch.setattr(
        components.st,
        "dataframe",
        lambda frame, **kwargs: dataframes.append((frame, kwargs)),
    )

    def make_columns(count):
        created = [Mock() for _ in range(count)]
        columns.extend(created)
        return created

    monkeypatch.setattr(components.st, "columns", make_columns)

    components.model_performance_summary({
        "held_out_test": {
            "metrics": {
                "samples": 664,
                "accuracy": 0.756,
                "macro_f1": 0.681,
                "weighted_f1": 0.749,
                "per_class": {
                    "Dropout": {
                        "precision": 0.781,
                        "recall": 0.766,
                        "f1_score": 0.774,
                        "support": 214,
                    },
                    "Enrolled": {
                        "precision": 0.464,
                        "recall": 0.378,
                        "f1_score": 0.417,
                        "support": 119,
                    },
                    "Graduate": {
                        "precision": 0.821,
                        "recall": 0.885,
                        "f1_score": 0.852,
                        "support": 331,
                    },
                },
            }
        },
        "performance_weaknesses": ["Enrolled has the lowest held-out recall."],
    })

    assert "### Saved model performance" in markdown
    assert "#### Held-out per-class metrics" in markdown
    assert "- Enrolled has the lowest held-out recall." in markdown
    assert [column.metric.call_args.args for column in columns] == [
        ("Test records", "664"),
        ("Accuracy", "75.6%"),
        ("Macro-F1", "68.1%"),
        ("Weighted-F1", "74.9%"),
    ]
    assert len(dataframes) == 1
    assert dataframes[0][0]["Outcome"].tolist() == ["Dropout", "Enrolled", "Graduate"]
    assert captions


def test_model_performance_summary_handles_unavailable_data(monkeypatch):
    messages = []
    monkeypatch.setattr(components.st, "info", messages.append)
    components.model_performance_summary({"held_out_test": {"metrics": None}})
    assert messages == ["Saved model performance is unavailable."]


def test_custom_address_survives_navigation_and_logout(monkeypatch):
    from streamlit.testing.v1 import AppTest

    address = "http://127.0.0.1:19402"
    calls = []

    def request(self, method, path, **kwargs):
        calls.append((self.base_url, path))
        if path == "/auth/login":
            return {"access_token": "test", "user": {"role": "Advisor", "id": 1}}
        if path == "/dashboard/outcomes":
            assert kwargs["params"]["include_risk"] is True
            return {
                "total": 4, "counts": {"Dropout": 4},
                "risk_level_counts": {"High": 1, "Medium": 0, "Low": 0},
                "assessment_counts": {"Assessed": 1, "Not assessed": 3, "Invalid": 0},
            }
        if path == "/models/active":
            raise api_client.APIError("No model registered", status_code=404)
        if path == "/courses":
            return ["171"]
        if path == "/students":
            if any(route == "/students" for _, route in calls[:-1]):
                assert kwargs["params"]["attendance"] == "Evening"
                assert kwargs["params"]["scholarship"] == "No"
            return {"items": [], "total": 0, "total_pages": 0, "page": 1}
        if path == "/auth/logout":
            return None
        raise AssertionError(path)

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_file(str(Path(components.__file__).with_name("app.py")), default_timeout=15)
    view.run()
    view.text_input(key="login_api_address").input(address).run()
    fields = {field.label: field for field in view.text_input}
    fields["Email address"].input("demo@example.test")
    fields["Password"].input("test-only")
    next(button for button in view.button if button.label == "Login").click().run()
    assert not view.exception
    assert any(m.label == "High risk" and m.value == "1" for m in view.metric)
    assert all(button.label != "Cohort Reports" for button in view.button)
    view.button(key="nav_students").click().run()
    view.selectbox(key="student_attendance_input").select("Evening")
    view.selectbox(key="student_scholarship_input").select("No")
    next(button for button in view.button if button.label == "Apply filters").click().run()
    assert not view.exception
    assert view.session_state["applied_student_filters"]["attendance"] == "Evening"
    assert view.session_state["applied_student_filters"]["scholarship"] == "No"
    view.button(key="nav_sign_out").click().run()
    assert view.text_input(key="login_api_address").value == address
    assert calls[-1] == (address, "/auth/logout")
    assert {url for url, _ in calls} == {address}
