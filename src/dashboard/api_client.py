"""Small HTTP client for the existing FastAPI service."""
from __future__ import annotations

import os
from typing import Any

import requests

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"


class APIError(RuntimeError):
    """An API request failed or the service could not be reached."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class APIClient:
    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: float = 10.0):
        configured_url = base_url or os.getenv("STUDENT_SUCCESS_API_URL", DEFAULT_API_BASE_URL)
        self.base_url = configured_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _require_token(self) -> None:
        if not self.token:
            raise APIError("Sign in is required to access this resource.", status_code=401)

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response_format = kwargs.pop("_response_format", "json")
        headers = dict(kwargs.pop("headers", {}))
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            response = requests.request(
                method, f"{self.base_url}{path}", headers=headers, timeout=self.timeout, **kwargs
            )
        except requests.RequestException as exc:
            raise APIError(
                f"Could not reach the API at {self.base_url}. Check that the FastAPI server is running."
            ) from exc
        if not response.ok:
            try:
                body = response.json()
                detail = body.get("detail", response.text) if isinstance(body, dict) else response.text
            except ValueError:
                detail = response.text
            raise APIError(str(detail) or f"API request failed ({response.status_code}).", response.status_code)
        if response.status_code == 204 or not response.content:
            return None
        if response_format == "text":
            return response.text
        try:
            return response.json()
        except ValueError as exc:
            raise APIError("The API returned a response that could not be read.", response.status_code) from exc

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._request("POST", "/auth/login", json={"email": email, "password": password})

    def logout(self) -> None:
        self._require_token()
        self._request("POST", "/auth/logout")

    def current_user(self) -> dict[str, Any]:
        self._require_token()
        return self._request("GET", "/auth/me")

    def list_students(
        self, *, page: int = 1, page_size: int = 20, search: str | None = None,
        course: str | None = None, outcome: str | None = None,
        predicted_outcome: str | None = None,
        attendance: str | None = None, scholarship: str | None = None,
    ) -> dict[str, Any]:
        self._require_token()
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if search:
            params["search"] = search
        if course:
            params["course"] = course
        if outcome:
            params["outcome"] = outcome
        if attendance is not None:
            params["attendance"] = attendance
        if scholarship is not None:
            params["scholarship"] = scholarship
        if predicted_outcome:
            params["predicted_outcome"] = predicted_outcome
        return self._request("GET", "/students", params=params)

    def course_choices(self) -> list[str]:
        self._require_token()
        return self._request("GET", "/courses")

    def outcome_summary(self) -> dict[str, Any]:
        self._require_token()
        return self._request("GET", "/dashboard/outcomes", params={"include_risk": True})

    def cohort_report(
        self, *, course: str | None = None, risk_level: str | None = None
    ) -> dict[str, Any]:
        """Fetch the existing Administrator cohort report with optional filters."""
        self._require_token()
        params: dict[str, str] = {}
        if course:
            params["course"] = course
        if risk_level:
            params["risk_level"] = risk_level
        return self._request("GET", "/reports/cohort", params=params)

    def export_cohort_report(
        self, *, course: str | None = None, risk_level: str | None = None
    ) -> str:
        """Fetch the existing filtered cohort CSV export."""
        self._require_token()
        params: dict[str, str] = {}
        if course:
            params["course"] = course
        if risk_level:
            params["risk_level"] = risk_level
        return self._request(
            "GET", "/reports/cohort/export", params=params, _response_format="text"
        )

    def accounts(self) -> list[dict[str, Any]]:
        self._require_token()
        return self._request("GET", "/admin/users")

    def assignees(self) -> list[dict[str, Any]]:
        self._require_token()
        return self._request("GET", "/assignees")

    def create_user(
        self, *, email: str, full_name: str, password: str, role: str
    ) -> dict[str, Any]:
        """Create a staff account through the existing Administrator endpoint."""
        self._require_token()
        return self._request(
            "POST",
            "/admin/users",
            json={"email": email, "full_name": full_name, "password": password, "role": role},
        )

    def update_user(
        self, user_id: int, *, role: str | None = None, is_active: bool | None = None
    ) -> dict[str, Any]:
        """Change supported account role or activation fields."""
        self._require_token()
        payload: dict[str, Any] = {}
        if role is not None:
            payload["role"] = role
        if is_active is not None:
            payload["is_active"] = is_active
        return self._request("PATCH", f"/admin/users/{user_id}", json=payload)

    def audit_events(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        action: str | None = None,
        target_type: str | None = None,
    ) -> dict[str, Any]:
        """Fetch a page of audit events using the filters supported by the API."""
        self._require_token()
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if action:
            params["action"] = action
        if target_type:
            params["target_type"] = target_type
        return self._request("GET", "/admin/audit-events", params=params)

    def student_profile(self, student_id: str) -> dict[str, Any]:
        self._require_token()
        return self._request("GET", f"/students/{student_id}")

    def student_prediction_history(self, student_id: str) -> list[dict[str, Any]]:
        self._require_token()
        return self._request("GET", f"/students/{student_id}/predictions")

    def request_student_prediction(self, student_id: str) -> dict[str, Any]:
        self._require_token()
        return self._request("POST", f"/students/{student_id}/predictions")

    def accept_prediction(self, prediction_id: str) -> dict[str, Any]:
        self._require_token()
        return self._request("POST", f"/predictions/{prediction_id}/accept")

    def override_prediction(
        self, prediction_id: str, human_reviewed_outcome: str, reason: str
    ) -> dict[str, Any]:
        self._require_token()
        return self._request(
            "POST",
            f"/predictions/{prediction_id}/override",
            json={"override_outcome": human_reviewed_outcome, "reason": reason},
        )

    def dismiss_prediction(self, prediction_id: str, reason: str) -> dict[str, Any]:
        self._require_token()
        return self._request(
            "POST", f"/predictions/{prediction_id}/dismiss", json={"reason": reason}
        )

    def student_follow_up_history(self, student_id: str) -> list[dict[str, Any]]:
        self._require_token()
        return self._request("GET", f"/students/{student_id}/follow-ups")

    def create_follow_up(
        self,
        student_id: str,
        *,
        assignee_user_id: int,
        action_type: str,
        note: str,
        due_date: str,
        prediction_id: str | None = None,
    ) -> dict[str, Any]:
        self._require_token()
        return self._request(
            "POST",
            f"/students/{student_id}/follow-ups",
            json={
                "assignee_user_id": assignee_user_id,
                "action_type": action_type,
                "note": note,
                "due_date": due_date,
                "prediction_id": prediction_id,
            },
        )

    def update_follow_up(
        self,
        action_id: str,
        *,
        note: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        self._require_token()
        return self._request(
            "PATCH",
            f"/follow-ups/{action_id}",
            json={"note": note, "status": status},
        )

    def active_model_version(self) -> str:
        self._require_token()
        result = self._request("GET", "/models/active")
        version = result.get("model_version_id") if isinstance(result, dict) else None
        if not isinstance(version, str) or not version.strip():
            raise APIError("Active model version unavailable.", 503)
        return version

    def _model_report(self, version: str, resource: str) -> dict[str, Any]:
        self._require_token()
        result = self._request("GET", f"/models/{version}/{resource}")
        if not isinstance(result, dict) or result.get("model_version_id") != version:
            raise APIError("The report does not match the requested model version.", 503)
        return result

    def model_metadata(self, model_version_id: str) -> dict[str, Any]:
        return self._model_report(model_version_id, "metadata")

    def model_performance(self, model_version_id: str) -> dict[str, Any]:
        """Fetch the saved performance for the version shown in a report."""
        return self._model_report(model_version_id, "performance")

    def global_feature_importance(self, model_version_id: str) -> dict[str, Any]:
        return self._model_report(model_version_id, "feature-importance")
