"""Streamlit login, dashboard, student list, and profile views."""
from __future__ import annotations

from datetime import date, datetime
import json
import os

import pandas as pd
import streamlit as st

from src.dashboard.api_client import APIClient, APIError, DEFAULT_API_BASE_URL
from src.dashboard.components import (
    apply_theme,
    cohort_summary_cards,
    decision_support_notice,
    global_feature_importance_chart,
    kpi_cards,
    model_performance_summary,
    outcome_bar_chart,
    outcome_chart,
    page_heading,
    prediction_explanation,
    prediction_review_summary,
    prediction_review_option_label,
    prediction_result,
    risk_level_chart,
)

st.set_page_config(page_title="AI Student Success Support System", page_icon="🎓", layout="wide")
apply_theme()

if "api_base_url" not in st.session_state:
    st.session_state.api_base_url = os.getenv("STUDENT_SUCCESS_API_URL") or DEFAULT_API_BASE_URL
if "access_token" not in st.session_state:
    st.session_state.access_token = None
if "user" not in st.session_state:
    st.session_state.user = None
if "prediction_student_id" not in st.session_state:
    st.session_state.prediction_student_id = None
if "prediction_students_current_page" not in st.session_state:
    st.session_state.prediction_students_current_page = 1
if "selected_student_id" not in st.session_state:
    st.session_state.selected_student_id = None
if "students_current_page" not in st.session_state:
    st.session_state.students_current_page = 1
if "applied_student_filters" not in st.session_state:
    st.session_state.applied_student_filters = {
        "search": "",
        "course": None,
        "outcome": None,
        "predicted_outcome": None,
    }
if "audit_current_page" not in st.session_state:
    st.session_state.audit_current_page = 1
if "applied_audit_filters" not in st.session_state:
    st.session_state.applied_audit_filters = {"action": "", "target_type": ""}


def sign_out() -> None:
    """End the API session and clear authenticated frontend state."""
    try:
        APIClient(st.session_state.api_base_url, st.session_state.access_token).logout()
    except APIError as exc:
        st.warning(f"The API could not confirm logout: {exc}")
    st.session_state.access_token = None
    st.session_state.user = None
    st.session_state.selected_student_id = None
    st.session_state.current_page = "Dashboard"
    st.session_state.pop("available_courses", None)
    st.session_state.pop("prediction_history_cache", None)
    st.session_state.pop("prediction_history_cache_user_id", None)
    st.session_state.pop("prediction_history_next_order", None)
    st.session_state.pop("latest_prediction", None)
    st.session_state.pop("cohort_export_csv", None)
    st.session_state.pop("cohort_export_filters", None)
    st.rerun()


def return_to_login() -> None:
    st.session_state.access_token = None
    st.session_state.user = None
    st.session_state.selected_student_id = None
    st.session_state.current_page = "Dashboard"
    st.session_state.pop("available_courses", None)
    st.session_state.pop("prediction_history_cache", None)
    st.session_state.pop("prediction_history_cache_user_id", None)
    st.session_state.pop("prediction_history_next_order", None)
    st.session_state.pop("latest_prediction", None)
    st.session_state.pop("cohort_export_csv", None)
    st.session_state.pop("cohort_export_filters", None)
    st.rerun()


def show_api_error(exc: APIError, action: str) -> None:
    if exc.status_code == 401:
        st.error("Your session has expired. Please sign in again.")
        return_to_login()
    elif exc.status_code == 403:
        st.error(f"This account is not authorized to {action}. Contact an administrator if you need access.")
    elif exc.status_code == 404:
        st.error("That student record could not be found. It may have been removed.")
    else:
        st.error(f"We could not {action}. {exc}")


def show_admin_api_error(exc: APIError, action: str) -> None:
    """Show account-management errors without using student-specific wording."""
    if exc.status_code == 401:
        st.error("Your session has expired. Please sign in again.")
        return_to_login()
    elif exc.status_code == 403:
        st.error("Only an authorized Administrator can perform this operation.")
    elif exc.status_code == 404:
        st.error(f"The requested record for {action} was not found.")
    elif exc.status_code in {400, 422}:
        st.error(f"The API rejected the request to {action}. Check the entered account details.")
    else:
        st.error(f"We could not {action}. {exc}")


def _format_audit_timestamp(value: object) -> str:
    """Format API ISO timestamps for the audit table and preserve invalid values."""
    if not isinstance(value, str) or not value.strip():
        return "Not available"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    return parsed.strftime("%d %b %Y, %H:%M %Z").strip()


def _safe_audit_details(value: object) -> object:
    """Redact credential-like detail keys before rendering audit JSON."""
    sensitive_fragments = ("password", "token", "secret", "credential", "hash")
    if isinstance(value, dict):
        return {
            str(key): "[redacted]"
            if any(fragment in str(key).casefold() for fragment in sensitive_fragments)
            else _safe_audit_details(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe_audit_details(item) for item in value]
    return value


def render_global_importance(client: APIClient, version: str) -> None:
    st.caption(f"Model version: {version}")
    try:
        with st.spinner("Loading global feature importance…"):
            importance = client.global_feature_importance(version)
        st.markdown("#### Most Influential Features")
        global_feature_importance_chart(importance)
    except APIError as exc:
        if exc.status_code == 401:
            show_api_error(exc, "load global feature importance")
        else:
            st.info(f"Global feature importance is unavailable for {version}.")


def navigate_to_profile(student_id: str) -> None:
    st.session_state.selected_student_id = student_id
    st.session_state.current_page = "Student Profile"


def navigate_to_students() -> None:
    st.session_state.selected_student_id = None
    st.session_state.current_page = "Student List"
    st.session_state.pop("student_profile_choice", None)


def navigate_to_student_prediction(student_id: str) -> None:
    """Open the integrated prediction and follow-up workflow for a profile."""
    st.session_state.prediction_student_id = student_id
    st.session_state.prediction_student_search = student_id
    st.session_state.prediction_student_search_input = student_id
    st.session_state.prediction_students_current_page = 1
    st.session_state.prediction_student_selector = student_id
    st.session_state.current_page = "Student Prediction"


def available_courses(client: APIClient) -> list[str]:
    """Load only distinct course codes instead of downloading every student."""
    if "available_courses" not in st.session_state:
        st.session_state.available_courses = client.course_choices()
    return st.session_state.available_courses


def remember_prediction_history(records: list[dict], user_id: int) -> None:
    """Append successful button-generated predictions in session insertion order."""
    if st.session_state.get("prediction_history_cache_user_id") != user_id:
        st.session_state.prediction_history_cache_user_id = user_id
        st.session_state.prediction_history_cache = {}
        st.session_state.prediction_history_next_order = 0

    cached = st.session_state.get("prediction_history_cache", {})
    next_order = st.session_state.get("prediction_history_next_order", 0)
    for prediction in records:
        if not isinstance(prediction, dict):
            continue
        student_id = prediction.get("student_id")
        prediction_id = prediction.get("prediction_id")
        if not isinstance(student_id, str) or not isinstance(prediction_id, str):
            continue
        student_records = cached.setdefault(student_id, [])
        existing = next((item for item in student_records if item.get("prediction_id") == prediction_id), None)
        if existing is None:
            next_order += 1
        cached_prediction = dict(prediction)
        cached_prediction["_session_order"] = existing.get("_session_order", next_order) if existing else next_order
        student_records[:] = [item for item in student_records if item.get("prediction_id") != prediction_id]
        student_records.append(cached_prediction)

    st.session_state.prediction_history_cache = cached
    st.session_state.prediction_history_next_order = next_order


def render_prediction_review(client: APIClient, history: list[dict[str, object]]) -> None:
    """Render immutable model output and Advisor review controls separately."""
    valid_history = [
        item for item in history
        if isinstance(item, dict)
        and isinstance(item.get("prediction_id"), str)
        and isinstance(item.get("predicted_outcome"), str)
    ]
    if not valid_history:
        st.info("Generate a prediction before recording an Advisor review.")
        return

    # A stable display order distinguishes estimates generated within the same minute.
    labels = {
        item["prediction_id"]: f"#{len(valid_history) - i} · {prediction_review_option_label(item)}"
        for i, item in enumerate(valid_history)
    }
    if st.session_state.get("prediction_review_selector") not in labels:
        st.session_state.pop("prediction_review_selector", None)
    selected_id = st.selectbox(
        "Prediction to review",
        list(labels),
        format_func=labels.__getitem__,
        key="prediction_review_selector",
    )
    selected = next(item for item in valid_history if item["prediction_id"] == selected_id)

    latest = st.session_state.get("latest_prediction")
    if latest and latest.get("student_id") == selected.get("student_id") and latest.get("prediction_id") != selected_id:
        st.warning("You selected a different estimate from the result above. Review actions apply only to this selection.")
    prediction_result(selected, chart_instance="review")
    prediction_review_summary(selected)

    feedback_key = f"prediction_review_feedback_{selected_id}"
    feedback = st.session_state.pop(feedback_key, None)
    if isinstance(feedback, dict):
        message = feedback.get("message")
        level = feedback.get("level")
        if isinstance(message, str) and message:
            if level == "warning":
                st.warning(message)
            elif level == "error":
                st.error(message)
            else:
                st.success(message)

    if st.session_state.user.get("role") != "Advisor" or isinstance(selected.get("review"), dict):
        return

    st.markdown("#### Advisor Review Actions")
    lock_key = f"prediction_review_in_flight_{selected_id}"
    review_in_flight = bool(st.session_state.get(lock_key, False))

    def submit_review(action: str, outcome: str | None = None, reason: str | None = None) -> None:
        if st.session_state.get(lock_key, False):
            return
        st.session_state[lock_key] = True
        try:
            with st.spinner("Saving Advisor review…"):
                if action == "Accepted":
                    client.accept_prediction(selected_id)
                elif action == "Overridden":
                    client.override_prediction(selected_id, outcome or "", reason or "")
                else:
                    client.dismiss_prediction(selected_id, reason or "")
            st.session_state[lock_key] = False
            st.session_state[feedback_key] = {
                "level": "success",
                "message": "Advisor review saved. The original model prediction was preserved.",
            }
            st.rerun()
        except APIError as exc:
            st.session_state[lock_key] = False
            if exc.status_code == 400 or exc.status_code == 422:
                st.error(f"The review request was rejected: {exc}")
            elif exc.status_code == 403:
                st.error("Your account is not authorized to review this prediction.")
            elif exc.status_code == 404:
                st.error("This prediction could not be found. Refresh the student prediction history.")
            elif exc.status_code == 409:
                st.session_state[feedback_key] = {
                    "level": "warning",
                    "message": "This prediction was already reviewed. The latest review has been loaded.",
                }
                st.rerun()
            else:
                show_api_error(exc, "save this Advisor review")

    if st.button(
        "Accept original prediction",
        key=f"accept_prediction_{selected_id}",
        type="primary",
        disabled=review_in_flight,
    ):
        submit_review("Accepted")

    with st.expander("Override prediction", expanded=False, key=f"review_override_expander_{selected_id}"):
        with st.form(f"override_prediction_{selected_id}"):
            outcome = st.selectbox(
                "Human-reviewed outcome",
                ["Dropout", "Enrolled", "Graduate"],
                key=f"review_outcome_{selected_id}",
            )
            reason = st.text_area(
                "Reason for override (required)",
                max_chars=4000,
                key=f"review_reason_{selected_id}",
            )
            override_submitted = st.form_submit_button(
                "Override", disabled=review_in_flight, key=f"review_override_submit_{selected_id}"
            )
        if override_submitted:
            clean_reason = reason.strip()
            if not clean_reason:
                st.error("Enter a reason before submitting the override.")
            else:
                submit_review("Overridden", outcome=outcome, reason=clean_reason)

    with st.expander("Dismiss prediction", expanded=False, key=f"review_dismiss_expander_{selected_id}"):
        with st.form(f"dismiss_prediction_{selected_id}"):
            dismissal_reason = st.text_area(
                "Reason for dismissal (required)",
                max_chars=4000,
                key=f"dismiss_reason_{selected_id}",
            )
            dismiss_submitted = st.form_submit_button(
                "Dismiss", disabled=review_in_flight, key=f"review_dismiss_submit_{selected_id}"
            )
        if dismiss_submitted:
            clean_reason = dismissal_reason.strip()
            if not clean_reason:
                st.error("Enter a reason before dismissing the prediction.")
            else:
                submit_review("Dismissed", reason=clean_reason)

def _format_follow_up_timestamp(value: object) -> str:
    """Format API timestamps while keeping malformed values visible for debugging."""
    if not isinstance(value, str) or not value.strip():
        return "Not available"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return value


def _follow_up_assignee_label(assignee_user_id: object, current_user: dict[str, object]) -> str:
    """Resolve the signed-in assignee locally; the API exposes IDs for other users."""
    if not isinstance(assignee_user_id, int) or isinstance(assignee_user_id, bool):
        return "Not available"
    if assignee_user_id == current_user.get("id"):
        name = current_user.get("full_name") or current_user.get("email")
        if isinstance(name, str) and name.strip():
            return name
    return f"User #{assignee_user_id} (name unavailable)"


def render_follow_up_workflow(
    client: APIClient,
    student_id: str,
    history: list[dict[str, object]],
    student_info: dict[str, object] | None = None,
) -> None:
    """Display follow-up history and expose the Advisor create action."""
    st.markdown("### Advisor Follow-Ups")
    try:
        with st.spinner("Loading follow-up history…"):
            follow_ups = client.student_follow_up_history(student_id)
    except APIError as exc:
        show_api_error(exc, "load this student's follow-up history")
        follow_ups = []

    notice_key = f"follow_up_notice_{student_id}"
    notice = st.session_state.pop(notice_key, None)
    if isinstance(notice, str) and notice:
        st.success(notice)

    current_user = st.session_state.user
    status_indicators = {
        "Open": "\U0001f7e2 Open",
        "In progress": "\U0001f535 In Progress",
        "Resolved": "\U0001f7e3 Resolved",
        "Closed": "\u26ab Closed",
    }
    next_status = {
        "Open": "In progress",
        "In progress": "Resolved",
        "Resolved": "Closed",
    }

    if follow_ups:
        for action in follow_ups:
            action_id = action.get("action_id")
            status = action.get("status")
            action_type = action.get("action_type", "Follow-up")
            with st.expander(f"{action_type} - {status or 'Unknown'}"):
                st.markdown(f"**Current status:** {status_indicators.get(status, '[UNKNOWN] Unknown')}")
                details_left, details_right = st.columns(2)
                details_left.caption(f"Created: {_format_follow_up_timestamp(action.get('created_at'))}")
                details_left.caption(f"Due: {action.get('due_date', 'Not available')}")
                details_right.caption(
                    f"Assigned to: {_follow_up_assignee_label(action.get('assignee_user_id'), current_user)}"
                )
                if action.get("prediction_id"):
                    details_right.caption(f"Linked prediction: {action['prediction_id']}")

                history_entries = action.get("history", [])
                if isinstance(history_entries, list) and history_entries:
                    st.markdown("**Notes and status history**")
                    for entry in history_entries:
                        if not isinstance(entry, dict):
                            continue
                        event_type = entry.get("event_type")
                        changed_at = _format_follow_up_timestamp(entry.get("changed_at"))
                        changed_by = _follow_up_assignee_label(
                            entry.get("changed_by_user_id"), current_user
                        )
                        if event_type == "CREATED":
                            event_label = "Follow-up created"
                        elif event_type == "STATUS_CHANGED":
                            old_status = entry.get("old_status") or "Unknown"
                            new_status = entry.get("new_status") or "Unknown"
                            event_label = f"Status changed: {old_status} -> {new_status}"
                        elif event_type == "NOTE_ADDED":
                            event_label = "Note added"
                        else:
                            event_label = str(event_type or "Follow-up updated")
                        st.caption(f"{changed_at} | {event_label} | by {changed_by}")
                        note = entry.get("note")
                        if isinstance(note, str) and note.strip():
                            st.write(note)
                else:
                    st.caption("No status history is available.")

                if current_user.get("role") == "Advisor" and status in next_status:
                    with st.form(f"update_follow_up_{action_id}"):
                        st.caption(f"Next status: {status_indicators[next_status[status]]}")
                        note_update = st.text_area(
                            "Add a note (optional)",
                            max_chars=4000,
                            key=f"follow_up_note_{action_id}",
                        )
                        status_options = ["No status change", next_status[status]]
                        status_choice = st.selectbox(
                            "Status update",
                            status_options,
                            key=f"follow_up_status_{action_id}",
                        )
                        submitted = st.form_submit_button("Save follow-up update", type="primary")
                    if submitted:
                        clean_note = note_update.strip()
                        selected_status = None if status_choice == "No status change" else status_choice
                        if not clean_note and selected_status is None:
                            st.error("Add a note or select the available next status.")
                        else:
                            try:
                                with st.spinner("Saving follow-up update…"):
                                    client.update_follow_up(
                                        action_id,
                                        note=clean_note or None,
                                        status=selected_status,
                                    )
                                st.session_state[notice_key] = "Follow-up updated successfully."
                                st.rerun()
                            except APIError as exc:
                                show_api_error(exc, "update this follow-up")
    else:
        st.info("No follow-up actions are recorded for this student.")

    if st.session_state.user.get("role") != "Advisor":
        return

    predictions = [
        item for item in history
        if isinstance(item.get("prediction_id"), str)
    ]
    current_user = st.session_state.user
    assignee_labels: dict[int, str] = {}
    current_user_id = current_user.get("id")
    if isinstance(current_user_id, int) and not isinstance(current_user_id, bool):
        current_name = current_user.get("full_name") or current_user.get("email") or f"User #{current_user_id}"
        assignee_labels[current_user_id] = f"{current_name} (signed-in Advisor)"
    for follow_up in follow_ups:
        assignee_id = follow_up.get("assignee_user_id")
        if isinstance(assignee_id, int) and not isinstance(assignee_id, bool):
            assignee_labels.setdefault(assignee_id, f"Existing assignee (user #{assignee_id})")
    assignee_options = [None, *sorted(assignee_labels)]

    with st.expander("Create a follow-up", expanded=False, key=f"follow_up_create_expander_{student_id}"):
        student_info = student_info or {}
        student_name = student_info.get("synthetic_name") or "Name unavailable"
        course = student_info.get("course") or "Not available"
        st.caption(f"Student: {student_name} · ID: {student_id} · Course: {course}")
        st.info(
            "The API has no assignee directory. Choose from the signed-in Advisor or IDs "
            "already present in this student's follow-up history. The API will validate that "
            "the selected account is active."
        )
        with st.form(f"create_follow_up_{student_id}"):
            action_type = st.text_input("Follow-up action type *", max_chars=100)
            note = st.text_area("Notes *", max_chars=4000)
            due_date = st.date_input("Due date", value=date.today())
            assignee_id = st.selectbox(
                "Assignee *",
                assignee_options,
                format_func=lambda value: "Select an assignee" if value is None else assignee_labels[value],
                key=f"follow_up_assignee_{student_id}",
            )
            prediction_options = [None, *[item["prediction_id"] for item in predictions]]
            prediction_id = st.selectbox(
                "Linked prediction (optional)",
                prediction_options,
                format_func=lambda value: "No linked prediction" if value is None else value,
                key=f"follow_up_prediction_{student_id}",
            )
            submitted = st.form_submit_button(
                "Create follow-up", type="primary", key=f"follow_up_create_submit_{student_id}"
            )

        if submitted:
            if not action_type.strip():
                st.error("Enter a follow-up action type.")
            elif not note.strip():
                st.error("Enter a note. The API requires an initial note.")
            elif assignee_id is None:
                st.error("Select an assignee before creating the follow-up.")
            else:
                try:
                    with st.spinner("Creating follow-up…"):
                        client.create_follow_up(
                            student_id,
                            assignee_user_id=assignee_id,
                            action_type=action_type.strip(),
                            note=note.strip(),
                            due_date=due_date.isoformat(),
                            prediction_id=prediction_id,
                        )
                    st.session_state[notice_key] = "Follow-up created successfully."
                    st.rerun()
                except APIError as exc:
                    show_api_error(exc, "create this follow-up")

def change_student_page(delta: int) -> None:
    st.session_state.students_current_page = max(1, st.session_state.students_current_page + delta)
    st.session_state.pop("student_profile_choice", None)


def change_prediction_student_page(delta: int) -> None:
    st.session_state.prediction_students_current_page = max(
        1, st.session_state.prediction_students_current_page + delta
    )
    st.session_state.pop("prediction_student_selector", None)


def change_audit_page(delta: int) -> None:
    st.session_state.audit_current_page = max(1, st.session_state.audit_current_page + delta)


def qualification_grade(value: object) -> str:
    """The UCI previous qualification scale differs from semester grades."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and pd.notna(value):
        return f"{value:g} / 200"
    return "Not available"


def display_feature_section(title: str, fields: list[tuple[str, str]], features: dict) -> None:
    """Render requested profile fields in a card, using exact dataset keys."""
    with st.container(border=True):
        st.subheader(title)
        columns = st.columns(2)
        for index, (label, feature_key) in enumerate(fields):
            value = features.get(feature_key)
            missing = value is None or (isinstance(value, str) and not value.strip())
            if not missing and isinstance(value, float):
                missing = pd.isna(value)
            if missing:
                shown_value = "Not available"
            elif feature_key == "Previous qualification (grade)":
                shown_value = qualification_grade(value)
            elif isinstance(value, float) and value.is_integer():
                shown_value = f"{value:.0f}"
            else:
                shown_value = str(value)
            columns[index % 2].metric(label, shown_value)

if not st.session_state.user or not st.session_state.access_token:
    with st.sidebar:
        st.markdown("## 🎓 Student Success")
        st.caption("Authorized Advisor and Administrator access")
        # Streamlit removes widget keys when their page disappears.
        address = st.text_input("API base URL", value=st.session_state.api_base_url, key="login_api_address")
        st.session_state.api_base_url = address.strip() or DEFAULT_API_BASE_URL
    _, card, _ = st.columns([1, 1.05, 1])
    with card:
        st.markdown('<div class="login-brand">AI Student Success Support System</div>', unsafe_allow_html=True)
        st.markdown('<div class="login-caption">Sign in to continue to your dashboard</div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.subheader("Welcome back")
            with st.form("login_form", clear_on_submit=False):
                email = st.text_input("Email address", placeholder="user@example.com", autocomplete="email")
                password = st.text_input("Password", type="password", autocomplete="current-password")
                submitted = st.form_submit_button("Login", type="primary", use_container_width=True)
            if submitted:
                normalized_email = email.strip()
                if not normalized_email or not password:
                    st.error("Enter both your email address and password.")
                else:
                    try:
                        with st.spinner("Signing in…"):
                            result = APIClient(st.session_state.api_base_url).login(normalized_email, password)
                        access_token = result.get("access_token")
                        user = result.get("user")
                        if not access_token or not isinstance(user, dict):
                            st.error("The API returned an incomplete sign-in response. Please try again.")
                        else:
                            st.session_state.access_token = access_token
                            st.session_state.user = user
                            st.session_state.current_page = "Dashboard"
                            st.rerun()
                    except APIError as exc:
                        if exc.status_code == 401:
                            st.error("The email or password is incorrect. Check your details and try again.")
                        elif exc.status_code is not None:
                            st.error(f"Sign-in failed: {exc}")
                        else:
                            st.error(f"Unable to connect to the sign-in service. {exc}")
        st.caption("Authorized Advisors and Administrators only")
    st.stop()

with st.sidebar:
    st.markdown("## 🎓 Student Success")
    st.caption("AI Student Success Support System")

    st.markdown(f"**{st.session_state.user.get('full_name', 'User')}**")
    st.caption(st.session_state.user.get("role", "Staff"))
    st.divider()

    st.markdown("### Workspace")
    if st.button(
        "Dashboard", key="nav_dashboard", use_container_width=True,
        type="primary" if st.session_state.get("current_page", "Dashboard") == "Dashboard" else "secondary",
    ):
        st.session_state.current_page = "Dashboard"

    if st.button(
        "Model Information", key="nav_model_limitations", use_container_width=True,
        type="primary" if st.session_state.get("current_page") == "Model Limitations" else "secondary",
    ):
        st.session_state.current_page = "Model Limitations"

    if st.button(
        "Student Records", key="nav_students", use_container_width=True,
        type="primary" if st.session_state.get("current_page") in {"Student List", "Student Profile"} else "secondary",
    ):
        st.session_state.current_page = "Student List"

    if st.button(
        "Predictions & Follow-Ups", key="nav_prediction", use_container_width=True,
        type="primary" if st.session_state.get("current_page") == "Student Prediction" else "secondary",
    ):
        st.session_state.current_page = "Student Prediction"

    if st.session_state.user.get("role") == "Administrator":
        st.markdown("### Administration")
        if st.button(
            "User Management", key="nav_user_management", use_container_width=True,
            type="primary" if st.session_state.get("current_page") == "User Management" else "secondary",
        ):
            st.session_state.current_page = "User Management"
        if st.button(
            "Audit Log", key="nav_audit_logs", use_container_width=True,
            type="primary" if st.session_state.get("current_page") == "Audit Logs" else "secondary",
        ):
            st.session_state.current_page = "Audit Logs"
        if st.button(
            "Cohort Reports", key="nav_cohort_reports", use_container_width=True,
            type="primary" if st.session_state.get("current_page") == "Cohort Reports" else "secondary",
        ):
            st.session_state.current_page = "Cohort Reports"

    if st.session_state.selected_student_id:
        if st.button(
            "Current Student Profile", key="nav_profile", use_container_width=True,
            type="primary" if st.session_state.get("current_page") == "Student Profile" else "secondary",
        ):
            st.session_state.current_page = "Student Profile"

    page = st.session_state.get("current_page", "Dashboard")

    st.divider()
    if st.button("Sign out", key="nav_sign_out", use_container_width=True):
        sign_out()

client = APIClient(st.session_state.api_base_url, st.session_state.access_token)

if page == "Dashboard":
    page_heading(
        "Dashboard",
        f"Welcome, {st.session_state.user.get('full_name', 'User')}. Here is the latest cohort overview.",
    )
    decision_support_notice()
    try:
        with st.spinner("Loading cohort outcomes…"):
            summary = client.outcome_summary()
        counts = summary.get("counts", {})
        total = int(summary.get("total", 0))
        kpi_cards(total, counts)

        st.subheader("Latest prediction risk")
        risks = summary.get("risk_level_counts")
        assessments = summary.get("assessment_counts")
        if isinstance(risks, dict) and isinstance(assessments, dict):
            st.caption("Each student is counted once using the latest original estimate, before Advisor review.")
            for column, level in zip(st.columns(4), ("High", "Medium", "Low", "Not assessed")):
                if level == "Not assessed":
                    column.metric(level, assessments[level])
                else:
                    column.metric(f"{level} risk", risks[level])
            if assessments.get("Invalid"):
                st.warning(f"{assessments['Invalid']} invalid estimates were excluded from risk groups.")
            risk_level_chart(risks)
        else:
            st.info("Risk totals are unavailable from this API.")

        st.markdown("### Global Feature Importance")
        st.caption(
            "These values show which features influence the model overall, not causes of student outcomes."
        )
        try:
            render_global_importance(client, client.active_model_version())
        except APIError as exc:
            if exc.status_code == 401:
                show_api_error(exc, "load global feature importance")
            else:
                st.info("Global feature importance is unavailable because the active version could not be resolved.")

        st.markdown("### Student outcomes")
        donut_col, bar_col = st.columns(2)
        with donut_col:
            st.subheader("Outcome distribution")
            outcome_chart(counts)
        with bar_col:
            st.subheader("Outcome counts")
            outcome_bar_chart(counts)
    except APIError as exc:
        show_api_error(exc, "load dashboard outcomes")
elif page == "Model Limitations":
    page_heading(
        "Model Limitations",
        "Understand what this model can and cannot tell you before using a prediction.",
        "MODEL INFORMATION",
    )
    st.warning(
        "Predictions are decision-support information, not guaranteed outcomes or automatic "
        "decisions about students. Advisor judgment and the student's broader context remain important."
    )
    try:
        with st.spinner("Loading model information…"):
            active_version = client.active_model_version()
    except APIError as exc:
        if exc.status_code == 401:
            show_api_error(exc, "load the active model")
        st.warning("Active model information is unavailable. No version has been selected.")
        st.stop()
    history_versions = {
        item["model_version_id"]
        for records in st.session_state.get("prediction_history_cache", {}).values()
        for item in records if item.get("model_version_id") and item["model_version_id"] != active_version
    }
    model_version = active_version
    if history_versions:
        model_version = st.selectbox(
            "Model information for", [active_version, *sorted(history_versions)],
            format_func=lambda v: f"{v} (active)" if v == active_version else f"{v} (history)",
        )
    st.caption("Active model" if model_version == active_version else "Historical model from prediction history")
    try:
        with st.spinner("Loading model metadata…"):
            metadata = client.model_metadata(model_version)
    except APIError as exc:
        if exc.status_code == 401:
            show_api_error(exc, "load model metadata")
        st.warning(f"Model metadata and limitations are unavailable for {model_version}.")
        st.stop()
    algorithm = metadata.get("algorithm") or "Not documented"
    dataset = metadata.get("dataset") or {}

    version_col, algorithm_col, data_col = st.columns(3)
    version_col.metric("Model version", str(model_version))
    algorithm_col.metric("Model type", str(algorithm))
    record_count = dataset.get("records")
    data_col.metric(
        "Historical source records",
        f"{record_count:,}" if isinstance(record_count, int) else "Not documented",
    )

    st.markdown("### Model purpose and intended use")
    class_order = metadata.get("class_order") if metadata else None
    classes = ", ".join(str(label) for label in class_order) if isinstance(class_order, list) else "Dropout, Enrolled, and Graduate"
    st.write(
        f"The model estimates one of the documented student outcome classes: {classes}. "
        "The prediction landmark is the end of the first semester. Authorized staff may review "
        "an estimate alongside the student record and other relevant context."
    )
    intended_use = metadata.get("intended_use") if metadata else None
    if isinstance(intended_use, str) and intended_use.strip():
        st.info(intended_use)
    else:
        st.info("Intended use is not documented in the available model metadata.")
    st.write(
        "Do not use estimates to make admission, progression, dismissal, scholarship, eligibility, "
        "or support-access decisions. Do not automatically trigger an intervention or follow-up."
    )

    try:
        with st.spinner("Loading saved model performance…"):
            performance = client.model_performance(model_version)
        model_performance_summary(performance)
    except APIError as exc:
        if exc.status_code == 401:
            show_api_error(exc, "load model performance")
        else:
            st.info(f"Saved performance is unavailable for {model_version}.")

    if model_version != active_version:
        st.markdown("### Global Feature Importance")
        render_global_importance(client, model_version)

    st.markdown("### Training data")
    source = dataset.get("source") or (metadata.get("dataset_source") if metadata else None)
    source_feature_count = dataset.get("source_feature_count")
    st.write(
        f"The published metadata identifies the source as **{source}**. The source dataset "
        f"contains **{source_feature_count} predictor fields** when that count is documented. "
        "It consists of historical records from a particular higher-education setting; that "
        "population may differ from the students and policies where this dashboard is used."
        if isinstance(source, str) and isinstance(source_feature_count, int)
        else "The source dataset or its feature count is not fully documented in the available metadata."
    )
    st.write(
        "The documented input timing is at the end of the first semester, using enrollment "
        "information and first-semester academic results. Source records do not establish when "
        "every field became available, so check that the information was available at that time."
    )
    target_counts = dataset.get("target_counts")
    if isinstance(target_counts, dict) and target_counts:
        st.caption("Recorded outcome counts in the source dataset (not dashboard predictions):")
        st.dataframe(
            pd.DataFrame(
                [{"Recorded outcome": label, "Source records": count}
                 for label, count in target_counts.items()]
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.markdown("### Known limitations")
    known_limitations = metadata.get("known_limitations") if metadata else None
    if isinstance(known_limitations, list) and known_limitations:
        for limitation in known_limitations:
            if isinstance(limitation, str) and limitation.strip():
                st.markdown(f"- {limitation}")
    else:
        st.info("Known limitations are not documented in the available model metadata.")
    st.warning(
        "Held-out scores alone cannot establish performance on future cohorts. "
        "Check for prospective validation and monitoring evidence for this version."
    )

    st.markdown("### Potential sources of bias")
    st.write(
        "Gender, nationality, marital status, and age at enrollment are excluded from model "
        "inputs. Other retained features, including prior qualifications and financial indicators, "
        "may still correlate with sensitive attributes. Excluding sensitive fields does not prove "
        "the model is fair."
    )
    st.warning(
        "Overall scores cannot establish fairness across groups. "
        "Do not infer ability, motivation, or protected characteristics from a score."
    )

    st.markdown("### Prediction uncertainty")
    st.write(
        "A probability is the model's score for one outcome class. Probability calibration has not "
        "been established, so a displayed value such as 0.8 is not evidence that 80% of comparable "
        "students will have that outcome. The model can make both false-positive and false-negative errors."
    )
    st.info(
        "A Low risk label does not rule out a student needing support, and a High risk label does "
        "not establish that the predicted outcome will happen."
    )

    st.markdown("### Interpreting risk levels")
    risk_rows = [
        {"Original predicted outcome": "Dropout", "Displayed risk level": "High"},
        {"Original predicted outcome": "Enrolled", "Displayed risk level": "Medium"},
        {"Original predicted outcome": "Graduate", "Displayed risk level": "Low"},
        {"Original predicted outcome": "No prediction", "Displayed risk level": "Not assessed"},
    ]
    st.dataframe(pd.DataFrame(risk_rows), hide_index=True, use_container_width=True)
    st.write(
        "These labels map directly from the original predicted class. They are not numeric "
        "probability thresholds, equal intervals, measured need levels, or action recommendations. "
        "A missing prediction is Not assessed; an invalid prediction is reported separately, not Low."
    )

    st.markdown("### Responsible use and human review")
    st.write(
        "Review the model version, generation time, class probabilities, feature timing, and any "
        "available explanation. Consider circumstances the record may omit and use independent "
        "judgment before contacting a student or planning support. A model explanation describes "
        "associations in model behavior; it does not establish causes or show that an intervention will help."
    )
    st.info(
        "Advisor review is separate from the model estimate. An Advisor can accept, override with "
        "a reason, or dismiss with a reason. The original prediction remains unchanged, and a "
        "human review does not turn the estimate into an observed outcome."
    )
    st.caption(f"Model information from registered version {model_version}.")
elif page == "User Management":
    if st.session_state.user.get("role") != "Administrator":
        st.error("User management is available to Administrators only.")
    else:
        page_heading(
            "User Management",
            "Create staff accounts and update supported role or account-status settings.",
            "ADMINISTRATION",
        )
        st.warning(
            "The API does not provide an account directory. To update an existing account, enter its user ID."
        )

        st.markdown("### Create a user")
        with st.form("create_managed_user", clear_on_submit=True):
            name_column, email_column = st.columns(2)
            with name_column:
                new_full_name = st.text_input("Full name", max_chars=200)
            with email_column:
                new_email = st.text_input("Email address", max_chars=254)
            new_password = st.text_input("Temporary password", type="password", max_chars=256)
            new_role = st.selectbox("Role", ["Advisor", "Administrator"])
            create_submitted = st.form_submit_button("Create user", type="primary")

        if create_submitted:
            clean_name = new_full_name.strip()
            clean_email = new_email.strip()
            email_parts = clean_email.split("@")
            if not clean_name:
                st.error("Enter the user's full name.")
            elif (
                len(email_parts) != 2
                or not email_parts[0]
                or "." not in email_parts[1]
                or any(character.isspace() for character in clean_email)
            ):
                st.error("Enter a valid email address.")
            elif len(new_password) < 8:
                st.error("The password must contain at least 8 characters.")
            else:
                try:
                    with st.spinner("Creating user account…"):
                        created = client.create_user(
                            email=clean_email,
                            full_name=clean_name,
                            password=new_password,
                            role=new_role,
                        )
                    st.success("User account created successfully.")
                    st.dataframe(
                        pd.DataFrame(
                            [{
                                "User ID": created.get("id"),
                                "Name": created.get("full_name"),
                                "Email": created.get("email"),
                                "Role": created.get("role"),
                                "Status": "Active" if created.get("is_active") else "Inactive",
                            }]
                        ),
                        hide_index=True,
                        use_container_width=True,
                    )
                except APIError as exc:
                    show_admin_api_error(exc, "create the user account")

        st.markdown("### Update an account")
        st.caption(
            "Role and active status can be changed. Name, email and password edits are not supported here."
        )
        with st.form("update_managed_user", clear_on_submit=True):
            user_id_value = st.number_input(
                "User ID", min_value=0, step=1, value=0,
                help="Enter an existing account ID. The API currently provides no user directory.",
            )
            role_choice = st.selectbox(
                "Role", ["No change", "Advisor", "Administrator"], key="managed_user_role"
            )
            status_choice = st.selectbox(
                "Account status", ["No change", "Active", "Inactive"], key="managed_user_status"
            )
            confirm_update = st.checkbox("I confirm this account change.")
            update_submitted = st.form_submit_button("Save account changes", type="primary")

        if update_submitted:
            update_role = None if role_choice == "No change" else role_choice
            update_active = (
                None if status_choice == "No change" else status_choice == "Active"
            )
            if int(user_id_value) < 1:
                st.error("Enter a valid user ID greater than zero.")
            elif update_role is None and update_active is None:
                st.error("Choose a role or account-status change.")
            elif not confirm_update:
                st.error("Confirm the account change before saving it.")
            elif (
                int(user_id_value) == st.session_state.user.get("id")
                and update_active is False
            ):
                st.error("You cannot deactivate your own Administrator account.")
            else:
                try:
                    with st.spinner("Saving account changes…"):
                        updated = client.update_user(
                            int(user_id_value), role=update_role, is_active=update_active
                        )
                    if updated.get("id") == st.session_state.user.get("id"):
                        st.session_state.user["role"] = updated.get(
                            "role", st.session_state.user.get("role")
                        )
                    st.success("User account updated successfully.")
                    st.dataframe(
                        pd.DataFrame(
                            [{
                                "User ID": updated.get("id"),
                                "Name": updated.get("full_name"),
                                "Email": updated.get("email"),
                                "Role": updated.get("role"),
                                "Status": "Active" if updated.get("is_active") else "Inactive",
                            }]
                        ),
                        hide_index=True,
                        use_container_width=True,
                    )
                except APIError as exc:
                    show_admin_api_error(exc, "update the user account")
elif page == "Audit Logs":
    if st.session_state.user.get("role") != "Administrator":
        st.error("Audit logs are available to Administrators only.")
    else:
        page_heading(
            "Audit Logs",
            "Review recorded administrative actions and their available details.",
            "ADMINISTRATION",
        )
        st.caption(
            "Filter by the exact action or target type recorded in the audit event."
        )
        saved_audit_filters = st.session_state.applied_audit_filters
        with st.form("audit_log_filters"):
            action_filter = st.text_input(
                "Action type", value=saved_audit_filters["action"],
                placeholder="e.g. user_created",
            )
            target_filter = st.text_input(
                "Target type", value=saved_audit_filters["target_type"],
                placeholder="e.g. user or report",
            )
            audit_filters_submitted = st.form_submit_button("Apply filters", type="primary")
        if audit_filters_submitted:
            st.session_state.applied_audit_filters = {
                "action": action_filter.strip(),
                "target_type": target_filter.strip(),
            }
            st.session_state.audit_current_page = 1

        audit_filters = st.session_state.applied_audit_filters
        try:
            with st.spinner("Loading audit events…"):
                audit_page = client.audit_events(
                    page=st.session_state.audit_current_page,
                    page_size=50,
                    action=audit_filters["action"] or None,
                    target_type=audit_filters["target_type"] or None,
                )
            audit_items = audit_page.get("items", [])
            actual_page = int(audit_page.get("page", 1))
            total_pages = int(audit_page.get("total_pages", 0))
            total_events = int(audit_page.get("total", 0))
            st.session_state.audit_current_page = actual_page
            st.markdown(f"**{total_events:,} matching audit event{'s' if total_events != 1 else ''}**")

            if not audit_items:
                st.info("No audit events match these filters.")
            else:
                audit_rows = []
                for event in audit_items:
                    details = _safe_audit_details(event.get("details", {}))
                    try:
                        details_text = json.dumps(details, ensure_ascii=False, sort_keys=True)
                    except (TypeError, ValueError):
                        details_text = "Details unavailable"
                    actor_name = event.get("actor_full_name") or "Name unavailable"
                    actor_email = event.get("actor_email") or "Email unavailable"
                    target_type = event.get("target_type") or "Unknown entity"
                    target_id = event.get("target_id") or "Not available"
                    audit_rows.append(
                        {
                            "User": actor_name,
                            "Email": actor_email,
                            "Action": event.get("action") or "Unknown action",
                            "Entity": f"{target_type} · {target_id}",
                            "Timestamp": _format_audit_timestamp(event.get("occurred_at")),
                            "Details": details_text,
                        }
                    )
                st.dataframe(pd.DataFrame(audit_rows), hide_index=True, use_container_width=True)

            previous_col, page_col, next_col = st.columns([1, 2, 1])
            previous_col.button(
                "← Previous",
                disabled=actual_page <= 1,
                key="audit_previous_page",
                on_click=change_audit_page,
                args=(-1,),
                use_container_width=True,
            )
            page_col.markdown(
                f"<div style='text-align:center;padding:.5rem'>Page {actual_page} of "
                f"{max(total_pages, 1)}</div>",
                unsafe_allow_html=True,
            )
            next_col.button(
                "Next →",
                disabled=actual_page >= total_pages,
                key="audit_next_page",
                on_click=change_audit_page,
                args=(1,),
                use_container_width=True,
            )
        except APIError as exc:
            show_admin_api_error(exc, "load the audit log")
        except (TypeError, ValueError) as exc:
            st.error(f"The audit-log response could not be displayed: {exc}")
elif page == "Cohort Reports":
    if st.session_state.user.get("role") != "Administrator":
        st.error("Cohort reports are available to Administrators only.")
    else:
        page_heading(
            "Cohort Reports",
            "Review the latest saved model estimates by course and risk level.",
            "REPORTING",
        )
        decision_support_notice()
        try:
            with st.spinner("Loading course options…"):
                course_options = ["All courses", *available_courses(client)]
            filter_left, filter_right = st.columns(2)
            with filter_left:
                course_value = st.selectbox("Course", course_options, key="cohort_course_filter")
            with filter_right:
                risk_value = st.selectbox(
                    "Risk level", ["All risk levels", "High", "Medium", "Low"],
                    key="cohort_risk_filter",
                )
            selected_course = None if course_value == "All courses" else course_value
            selected_risk = None if risk_value == "All risk levels" else risk_value

            with st.spinner("Loading the filtered cohort report…"):
                report = client.cohort_report(course=selected_course, risk_level=selected_risk)

            items = report.get("items", [])
            counts = report.get("counts", {})
            risk_counts = report.get("risk_level_counts", {})
            assessment_counts = report.get("assessment_counts", {})
            total = int(report.get("total", len(items)))
            cohort_summary_cards(total, risk_counts)

            cohort_population = sum(int(value) for value in assessment_counts.values())
            assessed = int(assessment_counts.get("Assessed", 0))
            not_assessed = int(assessment_counts.get("Not assessed", 0))
            invalid = int(assessment_counts.get("Invalid", 0))
            assessment_columns = st.columns(4)
            assessment_columns[0].metric("Course population", f"{cohort_population:,}")
            assessment_columns[1].metric("Assessed before risk filter", f"{assessed:,}")
            assessment_columns[2].metric("Not assessed", f"{not_assessed:,}")
            assessment_columns[3].metric("Invalid latest prediction", f"{invalid:,}")
            st.caption(
                "Assessment counts describe the selected course before applying the risk-level filter. "
                "Report totals and charts reflect both selected filters."
            )

            probability_values = [
                float(item["probability"])
                for item in items
                if isinstance(item, dict)
                and isinstance(item.get("probability"), (int, float))
                and 0 <= float(item["probability"]) <= 1
            ]
            if probability_values:
                average_probability = sum(probability_values) / len(probability_values)
                probability_column, coverage_column = st.columns(2)
                probability_column.metric(
                    "Mean predicted-outcome probability", f"{average_probability:.1%}"
                )
                coverage = assessed / cohort_population if cohort_population else 0.0
                coverage_column.metric("Assessment coverage", f"{coverage:.1%}")
                st.caption(
                    "Average probability assigned to each student's selected predicted outcome; "
                    "this is a confidence summary, not measured accuracy."
                )
            else:
                st.info("No valid prediction probabilities are available for this filtered report.")
                coverage = assessed / cohort_population if cohort_population else 0.0
                st.metric("Assessment coverage", f"{coverage:.1%}")
            st.caption(
                "The cohort report does not include verified actual outcomes matched to these "
                "predictions, so cohort accuracy, precision, and recall cannot be calculated here."
            )

            chart_left, chart_right = st.columns(2)
            with chart_left:
                outcome_chart(counts)
            with chart_right:
                risk_level_chart(risk_counts)

            st.markdown("### Cohort summary")
            summary_rows = [
                {"Measure": "Students in report", "Count": total},
                {"Measure": "High risk", "Count": int(risk_counts.get("High", 0))},
                {"Measure": "Medium risk", "Count": int(risk_counts.get("Medium", 0))},
                {"Measure": "Low risk", "Count": int(risk_counts.get("Low", 0))},
                {"Measure": "Predicted Dropout", "Count": int(counts.get("Dropout", 0))},
                {"Measure": "Predicted Enrolled", "Count": int(counts.get("Enrolled", 0))},
                {"Measure": "Predicted Graduate", "Count": int(counts.get("Graduate", 0))},
            ]
            st.dataframe(pd.DataFrame(summary_rows), hide_index=True, use_container_width=True)

            st.markdown("### Students in this report")
            if not items:
                st.info("No students match these filters. Choose another course or risk level.")
            else:
                report_table = pd.DataFrame(items).rename(
                    columns={
                        "student_id": "Student ID",
                        "synthetic_name": "Student",
                        "course": "Course",
                        "predicted_outcome": "Predicted outcome",
                        "risk_level": "Risk level",
                        "probability": "Predicted-outcome probability",
                        "model_version_id": "Model version",
                        "generated_at": "Generated at",
                    }
                )
                st.dataframe(report_table, hide_index=True, use_container_width=True)

            st.markdown("### Export this cohort")
            filter_signature = (
                st.session_state.user.get("id"), selected_course, selected_risk
            )
            if st.session_state.get("cohort_export_filters") != filter_signature:
                st.session_state.pop("cohort_export_csv", None)
                st.session_state.pop("cohort_export_filters", None)
            course_label = selected_course or "All courses"
            risk_label = selected_risk or "All risk levels"
            st.caption(f"Export filters: {course_label} · {risk_label}")
            st.caption(
                "The CSV uses the existing report fields, including prediction date/time as "
                "generated_at. Follow-up status is not included in the cohort export API response."
            )
            if not items:
                st.info("There are no matching students to export.")
            else:
                if st.button("Prepare filtered CSV", key="prepare_cohort_csv", type="primary"):
                    try:
                        with st.spinner("Preparing the filtered CSV…"):
                            csv_data = client.export_cohort_report(
                                course=selected_course,
                                risk_level=selected_risk,
                            )
                        if not csv_data:
                            st.error("The API returned an empty CSV response.")
                        else:
                            st.session_state.cohort_export_csv = csv_data
                            st.session_state.cohort_export_filters = filter_signature
                    except APIError as exc:
                        show_api_error(exc, "prepare the filtered cohort CSV")

                csv_data = st.session_state.get("cohort_export_csv")
                if (
                    isinstance(csv_data, str)
                    and st.session_state.get("cohort_export_filters") == filter_signature
                ):
                    st.download_button(
                        "Download CSV",
                        data=csv_data,
                        file_name="cohort-report.csv",
                        mime="text/csv",
                        key="download_cohort_csv",
                    )
        except APIError as exc:
            show_api_error(exc, "load cohort courses or the report")
        except (TypeError, ValueError) as exc:
            st.error(f"The cohort report response could not be displayed: {exc}")
elif page == "Student List":
    page_heading(
        "Student List",
        "Search and filter the synthetic student records available to your account.",
        "STUDENT RECORDS",
    )
    try:
        course_choices = available_courses(client)
        saved_filters = st.session_state.applied_student_filters
        with st.form("student_filters"):
            search_value = st.text_input(
                "Search by student ID or name",
                value=saved_filters["search"],
                placeholder="e.g. STU0001 or Student 0001",
                key="student_search_input",
            )
            course_options = ["All courses", *course_choices]
            saved_course = saved_filters["course"]
            course_index = course_options.index(saved_course) if saved_course in course_options else 0
            course_filter_col, outcome_filter_col, predicted_filter_col = st.columns(3)
            with course_filter_col:
                course_value = st.selectbox(
                    "Course", course_options, index=course_index, key="student_course_input"
                )
            outcome_options = ["All", "Dropout", "Enrolled", "Graduate"]
            saved_outcome = saved_filters["outcome"]
            outcome_index = outcome_options.index(saved_outcome) if saved_outcome in outcome_options else 0
            with outcome_filter_col:
                outcome_value = st.selectbox(
                    "Actual outcome", outcome_options, index=outcome_index, key="student_outcome_input"
                )
            predicted_options = ["All", "Dropout", "Enrolled", "Graduate"]
            saved_predicted = saved_filters.get("predicted_outcome")
            predicted_index = predicted_options.index(saved_predicted) if saved_predicted in predicted_options else 0
            with predicted_filter_col:
                predicted_value = st.selectbox(
                    "Latest predicted outcome",
                    predicted_options,
                    index=predicted_index,
                    key="student_predicted_outcome_input",
                )
            attendance_col, scholarship_col = st.columns(2)
            attendance_options = ["All", "Daytime", "Evening"]
            scholarship_options = ["All", "Yes", "No"]
            attendance_value = attendance_col.selectbox(
                "Attendance schedule", attendance_options,
                index=attendance_options.index(saved_filters.get("attendance") or "All"),
                key="student_attendance_input",
            )
            scholarship_value = scholarship_col.selectbox(
                "Scholarship holder", scholarship_options,
                index=scholarship_options.index(saved_filters.get("scholarship") or "All"),
                key="student_scholarship_input",
            )
            filters_submitted = st.form_submit_button("Apply filters", type="primary")
        if filters_submitted:
            st.session_state.applied_student_filters = {
                "search": search_value.strip(),
                "attendance": None if attendance_value == "All" else attendance_value,
                "scholarship": None if scholarship_value == "All" else scholarship_value,
                "course": None if course_value == "All courses" else course_value,
                "outcome": None if outcome_value == "All" else outcome_value,
                "predicted_outcome": None if predicted_value == "All" else predicted_value,
            }
            st.session_state.students_current_page = 1
            st.session_state.pop("student_profile_choice", None)

        filters = st.session_state.applied_student_filters
        with st.spinner("Loading matching student records…"):
            result = client.list_students(
                page=st.session_state.students_current_page,
                page_size=20,
                search=filters["search"] or None,
                course=filters["course"],
                outcome=filters["outcome"],
                predicted_outcome=filters.get("predicted_outcome"),
                attendance=filters.get("attendance"),
                scholarship=filters.get("scholarship"),
            )
        actual_page = int(result.get("page", 1))
        total_pages = int(result.get("total_pages", 0))
        total_matches = int(result.get("total", 0))
        st.session_state.students_current_page = actual_page
        st.markdown(f"**{total_matches:,} matching student{'s' if total_matches != 1 else ''}**")

        items = result.get("items", [])
        if not items:
            st.info("No students match these filters. Try changing the search text or filters.")
        else:
            student_frame = pd.DataFrame(items).rename(
                columns={
                    "student_id": "Student ID",
                    "synthetic_name": "Student name",
                    "course": "Course",
                    "outcome": "Actual outcome",
                }
            )
            st.dataframe(
                student_frame[["Student ID", "Student name", "Course", "Actual outcome"]],
                use_container_width=True,
                hide_index=True,
            )
            student_labels = {
                item["student_id"]: f"{item['student_id']} · {item.get('synthetic_name') or 'Name unavailable'}"
                for item in items
            }
            open_col, _ = st.columns([2, 3])
            with open_col:
                profile_choice = st.selectbox(
                    "Open a student profile",
                    [None, *student_labels],
                    format_func=lambda value: "Choose a student" if value is None else student_labels[value],
                    key="student_profile_choice",
                )
                st.button(
                    "Open selected profile",
                    key="open_selected_profile",
                    type="primary",
                    disabled=profile_choice is None,
                    on_click=navigate_to_profile,
                    args=(profile_choice,) if profile_choice is not None else (),
                )

        previous_col, page_col, next_col = st.columns([1, 2, 1])
        previous_col.button(
            "← Previous",
            type="primary",
            disabled=actual_page <= 1,
            on_click=change_student_page,
            args=(-1,),
            use_container_width=True,
        )
        page_col.markdown(
            f"<div style='text-align:center;padding:.5rem'>Page {actual_page} of {max(total_pages, 1)}</div>",
            unsafe_allow_html=True,
        )
        next_col.button(
            "Next →",
            type="primary",
            disabled=actual_page >= total_pages,
            on_click=change_student_page,
            args=(1,),
            use_container_width=True,
        )
    except APIError as exc:
        show_api_error(exc, "load student records")
elif page == "Student Profile":
    student_id = st.session_state.selected_student_id
    st.button("← Back to Student List", on_click=navigate_to_students)
    if not student_id:
        page_heading("Student Profile", "Select a student from the Student List to view their profile.", "STUDENT RECORDS")
        st.info("No student has been selected yet.")
    else:
        try:
            with st.spinner("Loading student profile…"):
                profile = client.student_profile(student_id)

            display_name = profile.get("synthetic_name") or "Name not available"
            display_id = profile.get("student_id") or student_id
            page_heading(display_name, f"Student ID: {display_id}", "STUDENT PROFILE")
            summary_cols = st.columns(2)
            summary_cols[0].metric("Course", profile.get("course") or "Not available")
            summary_cols[1].metric("Actual outcome", profile.get("outcome") or "Not available")

            features = profile.get("features")
            features = features if isinstance(features, dict) else {}
            display_feature_section(
                "Demographic Information",
                [
                    ("Gender", "Gender"),
                    ("Age at enrollment", "Age at enrollment"),
                    ("Nationality", "Nacionality"),
                    ("Marital Status", "Marital status"),
                ],
                features,
            )
            display_feature_section(
                "Enrollment Information",
                [
                    ("Application mode", "Application mode"),
                    ("Application order", "Application order"),
                    ("Previous qualification", "Previous qualification"),
                    ("Previous qualification grade", "Previous qualification (grade)"),
                    ("Admission grade", "Admission grade"),
                    ("Daytime/evening attendance", "Daytime/evening attendance"),
                ],
                features,
            )
            display_feature_section(
                "Academic Performance",
                [
                    ("First semester curricular units enrolled", "Curricular units 1st sem (enrolled)"),
                    ("First semester approved units", "Curricular units 1st sem (approved)"),
                    ("First semester grade", "Curricular units 1st sem (grade)"),
                    ("Second semester curricular units enrolled", "Curricular units 2nd sem (enrolled)"),
                    ("Second semester approved units", "Curricular units 2nd sem (approved)"),
                    ("Second semester grade", "Curricular units 2nd sem (grade)"),
                ],
                features,
            )
            st.markdown("### Predictions and follow-ups")
            st.caption(
                "Open this student's saved predictions, explanations and Advisor follow-up history."
            )
            st.button(
                "Open predictions and follow-ups",
                key=f"profile_prediction_{student_id}",
                type="primary",
                on_click=navigate_to_student_prediction,
                args=(student_id,),
            )
        except APIError as exc:
            show_api_error(exc, "load this student profile")
elif page == "Student Prediction":
    page_heading(
        "Student Prediction",
        "Generate an academic outcome prediction for a selected student.",
        "STUDENT SUCCESS SUPPORT",
    )
    st.info(
        "This prediction is intended to support academic advisors in identifying students who may benefit from additional support. "
        "It is not a definitive assessment and must not be used as an automatic decision about a student. "
        "Advisors should consider individual circumstances and other relevant information."
    )
    try:
        if "prediction_student_search" not in st.session_state:
            st.session_state.prediction_student_search = ""
        with st.form("prediction_student_search_form"):
            search_student = st.text_input(
                "Find a student by ID or name",
                value=st.session_state.prediction_student_search,
                placeholder="e.g. STU0001 or Student 0001",
                key="prediction_student_search_input",
            )
            search_submitted = st.form_submit_button("Search students", type="primary")
        if search_submitted:
            st.session_state.prediction_student_search = search_student.strip()
            st.session_state.prediction_students_current_page = 1
            st.session_state.pop("prediction_student_selector", None)

        with st.spinner("Loading matching student records..."):
            prediction_students = client.list_students(
                page=st.session_state.prediction_students_current_page,
                page_size=50,
                search=st.session_state.prediction_student_search or None,
            )
        prediction_items = prediction_students.get("items", [])

        student_by_id = {item["student_id"]: item for item in prediction_items if item.get("student_id")}
        student_ids = list(student_by_id)
        prediction_page = int(prediction_students.get("page", 1))
        prediction_total_pages = int(prediction_students.get("total_pages", 0))
        st.session_state.prediction_students_current_page = prediction_page
        selected_student_id = None
        previous_prediction_page, prediction_page_label, next_prediction_page = st.columns([1, 2, 1])
        previous_prediction_page.button(
            "← Previous students",
            disabled=prediction_page <= 1,
            key="prediction_previous_students",
            on_click=change_prediction_student_page,
            args=(-1,),
            use_container_width=True,
        )
        prediction_page_label.markdown(
            f"<div style='text-align:center;padding:.5rem'>Student results page {prediction_page} of "
            f"{max(prediction_total_pages, 1)}</div>",
            unsafe_allow_html=True,
        )
        next_prediction_page.button(
            "Next students →",
            disabled=prediction_page >= prediction_total_pages,
            key="prediction_next_students",
            on_click=change_prediction_student_page,
            args=(1,),
            use_container_width=True,
        )
        if not student_ids:
            st.session_state.prediction_student_id = None
            st.info("No students match this search. Try a student ID or name.")
        else:
            selected_student_id = st.selectbox(
                "Student ID",
                [None, *student_ids],
                index=0,
                format_func=lambda value: (
                    "Choose a student" if value is None else
                    f"{value} - {student_by_id[value].get('synthetic_name', 'Name not available')}"
                ),
                key="prediction_student_selector",
            )
            st.session_state.prediction_student_id = selected_student_id

            if selected_student_id is None:
                st.info("Choose a student to view their details or generate a prediction. The session history table remains available below.")
            else:
                selected_student = student_by_id.get(selected_student_id)
                if selected_student is None:
                    st.warning("Select a valid student record before requesting a prediction.")
                else:
                    saved_history: list[dict[str, object]] = []
                    try:
                        with st.spinner("Loading saved prediction history..."):
                            api_history = client.student_prediction_history(selected_student_id)
                            saved_history = api_history if isinstance(api_history, list) else []
                        if isinstance(saved_history, list):
                            remember_prediction_history(list(reversed(saved_history)), st.session_state.user.get("id"))
                    except APIError as exc:
                        show_api_error(exc, "load this student's prediction history")

                    try:
                        with st.spinner("Loading student information..."):
                            profile = client.student_profile(selected_student_id)
                        features = profile.get("features") if isinstance(profile.get("features"), dict) else {}
                        age = features.get("Age at enrollment")
                        previous_grade = features.get("Previous qualification (grade)")
                        first_semester_grade = features.get("Curricular units 1st sem (grade)")
                        attendance_code = features.get("Daytime/evening attendance")
                        attendance = "Daytime" if attendance_code == 1 else "Evening" if attendance_code == 0 else "Not available"
                        st.markdown("#### Student information")
                        student_cols = st.columns(2)
                        student_cols[0].metric("Age at enrollment", f"{age:g}" if isinstance(age, (int, float)) else "Not available")
                        student_cols[1].metric("Course", selected_student.get("course") or "Not available")
                        student_cols[0].metric("Previous qualification grade", qualification_grade(previous_grade))
                        student_cols[1].metric("Attendance schedule", attendance)
                        student_cols[0].caption(
                            f"First semester grade: {first_semester_grade:g}" if isinstance(first_semester_grade, (int, float)) else "First semester grade: Not available"
                        )
                    except APIError as exc:
                        show_api_error(exc, "load student information")

                    latest_prediction = None
                    if st.session_state.user.get("role") == "Advisor":
                        if st.button("Generate Prediction", key="request_student_prediction", type="primary", use_container_width=True):
                            # Remove the prior result before starting a new request so a
                            # failed request cannot leave an old estimate looking current.
                            st.session_state.pop("latest_prediction", None)
                            try:
                                with st.spinner("Generating prediction with the evaluated model..."):
                                    latest_prediction = client.request_student_prediction(selected_student_id)
                                if isinstance(latest_prediction, dict):
                                    st.session_state.latest_prediction = latest_prediction
                                    st.session_state.prediction_review_selector = latest_prediction["prediction_id"]
                                    remember_prediction_history([latest_prediction], st.session_state.user.get("id"))
                                    saved_history = [
                                        latest_prediction,
                                        *[
                                            item for item in saved_history
                                            if item.get("prediction_id") != latest_prediction.get("prediction_id")
                                        ],
                                    ]
                                    st.success("Prediction generated and saved.")
                                else:
                                    st.error("The API returned an incomplete prediction response.")
                            except APIError as exc:
                                show_api_error(exc, "generate a prediction for this student")

                    st.markdown("### Prediction Results")
                    latest_prediction = st.session_state.get("latest_prediction")
                    if latest_prediction and latest_prediction.get("student_id") == selected_student_id:
                        latest_saved = next(
                            (
                                item for item in saved_history
                                if item.get("prediction_id") == latest_prediction.get("prediction_id")
                            ),
                            None,
                        )
                        if latest_saved is not None:
                            latest_prediction = latest_saved
                            st.session_state.latest_prediction = latest_saved
                        prediction_result(latest_prediction)
                        prediction_review_summary(latest_prediction)
                        prediction_explanation(latest_prediction)
                    else:
                        st.info("Press Generate Prediction to request and display a prediction for this student.")

                    st.markdown("### Prediction Review")
                    render_prediction_review(client, saved_history)
                    render_follow_up_workflow(
                        client, selected_student_id, saved_history, student_by_id.get(selected_student_id)
                    )
        history_title, clear_col = st.columns([4, 1])
        history_title.markdown("### Prediction History")
        if selected_student_id is None:
            clear_history = clear_col.button(
                "Clear session history",
                key="clear_prediction_history",
                disabled=not any(st.session_state.get("prediction_history_cache", {}).values()),
            )
            if clear_history:
                st.session_state.prediction_history_cache = {}
                st.session_state.prediction_history_next_order = 0
                st.session_state.pop("latest_prediction", None)
                st.success("Current-session prediction history cleared.")
        else:
            clear_col.caption("Showing saved history for the selected student.")

        cached_history = [
            prediction
            for student_predictions in st.session_state.get("prediction_history_cache", {}).values()
            for prediction in student_predictions
        ]
        if selected_student_id is not None:
            cached_history = [
                prediction for prediction in cached_history
                if prediction.get("student_id") == selected_student_id
            ]
        cached_history.sort(key=lambda item: item.get("_session_order", 0))
        if cached_history:
            decision_support_notice()
            history_rows = []
            for row_number, prediction in enumerate(cached_history, start=1):
                student_id = prediction.get("student_id")
                student_name = student_by_id.get(student_id, {}).get("synthetic_name") or "Name unavailable"
                outcome = prediction.get("predicted_outcome")
                review = prediction.get("review")
                review = review if isinstance(review, dict) else {}
                human_outcome = review.get("human_reviewed_outcome")
                review_action = review.get("action", "Pending")
                history_rows.append({
                    "": row_number,
                    "Student ID": f"{student_id} - {student_name}",
                    "Model version": prediction.get("model_version_id") or "Unavailable",
                    "Generated": prediction.get("generated_at") or "Unavailable",
                    "Original model prediction": outcome if isinstance(outcome, str) and outcome.strip() else "Not available",
                    "Review action": review_action,
                    "Human-reviewed outcome": (
                        human_outcome if isinstance(human_outcome, str)
                        else "None (dismissed)" if review_action == "Dismissed"
                        else "—"
                    ),
                })
            history_frame = pd.DataFrame(history_rows)
            history_style = (
                history_frame.style
                .set_table_styles([
                    {"selector": "table", "props": [("width", "100%"), ("border-collapse", "collapse"), ("border", "1px solid currentColor"), ("border-radius", "0")]},
                    {"selector": "th", "props": [("border", "1px solid currentColor"), ("border-radius", "0"), ("font-size", "1.05rem"), ("font-weight", "bold"), ("text-align", "center")]},
                    {"selector": "td", "props": [("border", "1px solid currentColor"), ("border-radius", "0"), ("text-align", "center")]},
                    {"selector": "td.col0", "props": [("text-align", "center"), ("font-size", "0.9rem"), ("font-weight", "bold")]},
                ])
                .hide(axis="index")
            )
            st.dataframe(history_style, use_container_width=True)
        else:
            if selected_student_id is not None:
                st.info("No saved predictions are available for this student yet.")
            else:
                st.info("Select a student to load saved prediction history. Predictions generated this session appear here when no student is selected.")
    except APIError as exc:
        show_api_error(exc, "load students for prediction")
