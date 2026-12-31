"""Advisor review and follow-up forms, including shared session recovery."""
from datetime import date, datetime

import streamlit as st

from src.dashboard.api_client import APIClient, APIError
from src.dashboard.components import prediction_result, prediction_review_option_label, prediction_review_summary
from src.dashboard.labels import course_label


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
    try:
        staff = client.assignees()
    except APIError as exc:
        show_api_error(exc, "load active assignees")
        return
    for person in staff:
        identifier = person["id"]
        suffix = " (you)" if identifier == current_user.get("id") else ""
        assignee_labels[identifier] = f"{person['full_name']} #{identifier}{suffix}"
    assignee_options = [None, *assignee_labels]

    with st.expander("Create a follow-up", expanded=False, key=f"follow_up_create_expander_{student_id}"):
        student_info = student_info or {}
        student_name = student_info.get("synthetic_name") or "Name unavailable"
        course = course_label(student_info.get("course"))
        st.caption(f"Student: {student_name} · ID: {student_id} · Course: {course}")
        st.caption("Search active staff by name or ID. Check the ID when names match.")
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
            prediction_labels = {
                item["prediction_id"]: f"#{len(predictions) - i} · {prediction_review_option_label(item)}"
                for i, item in enumerate(predictions)
            }
            prediction_id = st.selectbox(
                "Linked prediction (optional)",
                prediction_options,
                format_func=lambda value: "No linked prediction" if value is None else prediction_labels[value],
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
