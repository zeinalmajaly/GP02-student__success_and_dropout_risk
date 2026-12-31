"""Exercise actual Streamlit controls with deterministic API responses."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard import api_client
from src.dashboard.labels import category_label, course_label


def test_display_labels_preserve_unknown_codes():
    assert course_label("9500") == "Nursing (9500)"
    assert course_label("999") == "999"
    assert category_label("Daytime/evening attendance", 0.0) == "Evening"
    assert category_label("Marital status", 1) == "Single"
    assert category_label("Gender", 9) == "Code 9"


def open_page(page, role="Administrator"):
    view = AppTest.from_file(str(Path(api_client.__file__).with_name("app.py")), default_timeout=30)
    view.session_state["user"] = {"id": 5, "role": role, "full_name": "Test"}
    view.session_state["access_token"] = "test"
    view.session_state["current_page"] = page
    view.run()
    assert not view.exception
    return view


def press(view, label):
    next(x for x in view.button if x.label == label).click().run()
    assert not view.exception


@pytest.mark.parametrize("page", ["User Management", "Audit Logs", "Cohort Reports"])
def test_advisor_cannot_render_admin_page(page):
    assert "Administrators only" in open_page(page, "Advisor").error[0].value


def test_account_forms(monkeypatch):
    calls = []
    account = dict(id=17, role="Advisor", email="demo@example.org", full_name="Demo", is_active=True)

    def request(self, method, path, **kwargs):
        if method == "GET":
            assert path == "/admin/users"
            return [account]
        calls.append((method, path, kwargs["json"]))
        return account

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = open_page("User Management")
    press(view, "Create user")
    assert "full name" in view.error[0].value
    for field, value in zip(view.text_input, ["Demo", "demo@example.org", "test-credential"]):
        field.input(value)
    press(view, "Create user")
    assert calls[0][:2] == ("POST", "/admin/users")
    press(view, "Save account changes")
    assert "Choose an account" in view.error[0].value
    next(x for x in view.selectbox if x.label == "Account").select(17)
    view.selectbox(key="managed_user_status").select("Inactive")
    view.checkbox[0].check()
    press(view, "Save account changes")
    assert calls[-1] == ("PATCH", "/admin/users/17", {"is_active": False})


def test_audit_empty_and_failed_filter(monkeypatch):
    def events(self, **kwargs):
        if kwargs["action"]:
            raise api_client.APIError("offline", 503)
        return {"items": []}

    monkeypatch.setattr(api_client.APIClient, "audit_events", events)
    view = open_page("Audit Logs")
    assert any("No audit events" in x.value for x in view.info)
    view.text_input[0].input("test")
    press(view, "Apply filters")
    assert "offline" in view.error[0].value


def follow_up_screen():
    import streamlit as st
    from src.dashboard.api_client import APIClient
    from src.dashboard.workflows import render_follow_up_workflow

    st.session_state.user = {"role": "Advisor", "id": 5}
    render_follow_up_workflow(APIClient(token="test"), "S1", [])


def test_follow_up_requires_selection_and_submits_id(monkeypatch):
    calls = []

    def request(self, method, path, **kwargs):
        if path == "/assignees":
            return [{"id": 7, "full_name": "Alex"}, {"id": 8, "full_name": "Alex"}]
        if method == "POST":
            calls.append(kwargs["json"])
        return []

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_function(follow_up_screen).run()
    press(view, "Create follow-up")
    assert "action type" in view.error[0].value
    view.text_input[0].input("Check in")
    view.text_area[0].input("Discuss registration")
    press(view, "Create follow-up")
    assert "assignee" in view.error[0].value
    view.selectbox(key="follow_up_assignee_S1").select(8)
    press(view, "Create follow-up")
    assert calls[0]["assignee_user_id"] == 8
    assert "created" in view.success[0].value


def test_export_only_for_current_filters(monkeypatch):
    client = api_client.APIClient
    exports = []

    def report(self, course, risk_level):
        if risk_level == "Low":
            return {"items": []}
        return {
            "counts": {"Dropout": 1}, "risk_level_counts": {"High": 1},
            "assessment_counts": {"Assessed": 1},
            "items": [{"student_id": "S1", "course": "171", "probability": .9,
                       "predicted_outcome": "Dropout", "risk_level": "High"}],
        }

    def export(self, **kwargs):
        exports.append(kwargs)
        return "student_id,course\nS1,171"

    monkeypatch.setattr(client, "course_choices", lambda self: ["171"])
    monkeypatch.setattr(client, "cohort_report", report)
    monkeypatch.setattr(client, "export_cohort_report", export)
    view = open_page("Cohort Reports")
    view.selectbox(key="cohort_course_filter").select("171").run()
    press(view, "Prepare filtered CSV")
    assert exports == [{"course": "171", "risk_level": None}]
    assert "S1,171" in view.session_state["cohort_export_csv"]
    view.selectbox(key="cohort_risk_filter").select("Low").run()
    assert not view.exception
    assert "cohort_export_csv" not in view.session_state
    assert any("no matching students" in x.value for x in view.info)


def test_audit_paging(monkeypatch):
    def events(self, page, **kwargs):
        return {"items": [{"action": f"event-{page}", "details": {"role": "Advisor"},
                           "occurred_at": "2026-12-31T12:00:00Z"}],
                "page": page, "total": 51, "total_pages": 2}

    monkeypatch.setattr(api_client.APIClient, "audit_events", events)
    view = open_page("Audit Logs")
    assert view.button(key="audit_previous_page").disabled
    press(view, "Next →")
    assert view.dataframe[0].value["Action"][0] == "event-2"
    press(view, "← Previous")
    assert view.dataframe[0].value["Action"][0] == "event-1"


def test_follow_up_update(monkeypatch):
    calls = []

    def request(self, method, path, **kwargs):
        if path == "/assignees":
            return [{"id": 5, "full_name": "Alex"}]
        if method == "PATCH":
            calls.append((path, kwargs["json"]))
            return {}
        return [{"action_id": "f1", "action_type": "Meeting", "status": "Open",
                 "assignee_user_id": 5, "history": [{"event_type": "CREATED", "note": "Call"}]}]

    monkeypatch.setattr(api_client.APIClient, "_request", request)
    view = AppTest.from_function(follow_up_screen).run()
    press(view, "Save follow-up update")
    assert "Add a note" in view.error[0].value
    view.selectbox(key="follow_up_status_f1").select("In progress")
    view.text_area(key="follow_up_note_f1").input("Called")
    press(view, "Save follow-up update")
    assert calls == [("/follow-ups/f1", {"note": "Called", "status": "In progress"})]
    assert "updated" in view.success[0].value


def test_prediction_paging_search_and_clear(monkeypatch):
    requests = []

    def students(self, page, search, **kwargs):
        requests.append((page, search))
        return {"page": page, "total_pages": 2, "items": [{"student_id": f"S{page}"}]}

    monkeypatch.setattr(api_client.APIClient, "list_students", students)
    view = open_page("Student Prediction", "Advisor")
    assert view.button(key="clear_prediction_history").disabled
    press(view, "Next students →")
    assert requests[-1][0] == 2
    press(view, "← Previous students")
    assert requests[-1][0] == 1
    view.text_input(key="prediction_student_search_input").input("S1")
    press(view, "Search students")
    assert requests[-1] == (1, "S1")
    view.session_state["prediction_history_cache"] = {"S1": [{"student_id": "S1"}]}
    view.run()
    press(view, "Clear session history")
    assert view.session_state["prediction_history_cache"] == {}


def test_signin_loading_validation_and_recovery(monkeypatch):
    from contextlib import contextmanager

    import streamlit as st

    active = []
    requests = []

    @contextmanager
    def spinner(message):
        active.append(message)
        try:
            yield
        finally:
            active.pop()

    def login(self, *args, **kwargs):
        requests.append(active[-1])
        raise api_client.APIError("offline")

    monkeypatch.setattr(st, "spinner", spinner)
    monkeypatch.setattr(api_client.APIClient, "login", login)
    view = AppTest.from_file(str(Path(api_client.__file__).with_name("app.py"))).run()
    press(view, "Login")
    assert "Enter both" in view.error[0].value
    assert not requests
    for field in view.text_input:
        if field.label in ("Email address", "Password"):
            field.input("test@example.org")
    press(view, "Login")
    assert requests[0].startswith("Signing in")
    assert "offline" in view.error[0].value
    assert not active and not view.session_state["access_token"]
