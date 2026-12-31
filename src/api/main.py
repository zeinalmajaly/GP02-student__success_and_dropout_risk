"""Authentication API for the v0.1.0 demo."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
import sqlite3
from typing import Annotated, Any, Callable, Literal

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from src.auth.security import hash_password, hash_session_token, new_session_token, verify_password
from src.db.administration import (
    create_audit_event,
    create_managed_user,
    get_audit_events,
    summarize_cohort,
    get_managed_user,
    update_managed_user,
)
from src.db.database import database_connection, initialize_database
from src.ml.risk import RISK_LEVEL_BY_OUTCOME
from src.ml.performance import PerformanceUnavailable, load_performance_summary
from src.db.predictions import (
    active_model_registration,
    create_prediction,
    get_prediction_explanation,
    get_student_prediction_history,
)
from src.db.workflow import (
    PredictionAlreadyReviewedError,
    create_follow_up,
    get_follow_up,
    get_student_follow_ups,
    record_prediction_decision,
    record_prediction_review,
    update_follow_up,
)
from src.ml.predictor import (
    InvalidPredictionInputError,
    ModelUnavailableError,
    _artifact_file,
    predict_student,
)
from src.ml.preprocessing import FEATURE_COLUMNS, OUTCOME_ORDER


SESSION_HOURS = 8
bearer_scheme = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(lifespan=lifespan, title="AI Student Success Support API", version="1.0.0")


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class UserView(BaseModel):
    id: int
    email: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: UserView


class StudentListItem(BaseModel):
    student_id: str
    synthetic_name: str
    course: str | None
    outcome: str | None


class StudentPage(BaseModel):
    items: list[StudentListItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class StudentProfile(StudentListItem):
    features: dict[str, Any]


class OutcomeSummary(BaseModel):
    risk_level_counts: dict[str, int] | None = None
    assessment_counts: dict[str, int] | None = None
    counts: dict[str, int]
    total: int


class PredictionHistoryItem(BaseModel):
    prediction_id: str
    student_id: str
    requested_by_user_id: int
    model_version_id: str
    predicted_outcome: str
    override_outcome: str | None
    probabilities: dict[str, float]
    explanation_factors: list[dict[str, Any]]
    prediction_probability: float | None = None
    explanation_method: str | None = None
    generated_at: str
    decision_status: str
    decision_reason: str | None
    decision_at: str | None
    review: dict[str, Any] | None = None


class CreatedPrediction(PredictionHistoryItem):
    decision_support_notice: str


class CreateFollowUpRequest(BaseModel):
    assignee_user_id: int
    prediction_id: str | None = None
    action_type: str = Field(min_length=1, max_length=100)
    note: str = Field(min_length=1, max_length=4000)
    due_date: str = Field(min_length=10, max_length=10)


class UpdateFollowUpRequest(BaseModel):
    status: str | None = None
    note: str | None = Field(default=None, min_length=1, max_length=4000)


class FollowUpHistoryItem(BaseModel):
    history_id: str
    event_type: str
    old_status: str | None
    new_status: str | None
    note: str | None
    changed_by_user_id: int
    changed_at: str


class FollowUpAction(BaseModel):
    action_id: str
    student_id: str
    created_by_user_id: int
    assignee_user_id: int
    prediction_id: str | None
    action_type: str
    due_date: str
    status: str
    created_at: str
    updated_at: str
    history: list[FollowUpHistoryItem]


class OverridePredictionRequest(BaseModel):
    override_outcome: str
    reason: str = Field(min_length=1, max_length=4000)


class DismissPredictionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=4000)


class PredictionDecision(BaseModel):
    review_id: str
    prediction_id: str
    student_id: str
    model_version_id: str
    predicted_outcome: str
    probabilities: dict[str, float]
    generated_at: str
    override_outcome: str | None
    decision_status: str
    decision_reason: str | None
    decision_at: str
    action: str
    human_reviewed_outcome: str | None
    reason: str | None
    reviewed_at: str


class PredictionExplanation(BaseModel):
    prediction_id: str
    student_id: str
    model_version_id: str
    predicted_outcome: str
    generated_at: str
    explanation_factors: list[dict[str, Any]]
    prediction_probability: float | None = None
    explanation_method: str | None = None


class StudentExplanationResponse(BaseModel):
    student_id: str
    prediction_id: str
    predicted_class: str
    prediction_probability: float
    probabilities: dict[str, float]
    model_version_id: str
    explanation_method: str
    generated_at: str
    explanation_factors: list[dict[str, Any]]


class GlobalImportanceFeature(BaseModel):
    rank: int
    feature_name: str
    mean_absolute_contribution: float
    by_outcome: dict[str, float]


class GlobalFeatureImportanceResponse(BaseModel):
    model_version_id: str
    model_artifact_sha256: str
    method: str
    output_space: str
    class_order: list[str]
    aggregation: str
    background_id: str
    evaluation_dataset: dict[str, Any]
    generated_at: str
    features: list[GlobalImportanceFeature]


class CreateUserRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["Advisor", "Administrator"]


class UpdateUserRequest(BaseModel):
    role: Literal["Advisor", "Administrator"] | None = None
    is_active: bool | None = None


class ManagedUserView(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class AuditEventItem(BaseModel):
    event_id: str
    actor_user_id: int
    actor_email: str
    actor_full_name: str
    action: str
    target_type: str
    target_id: str
    occurred_at: str
    details: dict[str, Any]


class AuditEventPage(BaseModel):
    items: list[AuditEventItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class CohortReportItem(BaseModel):
    student_id: str
    synthetic_name: str
    course: str | None
    predicted_outcome: str
    risk_level: str
    probability: float
    model_version_id: str
    generated_at: str


class CohortReportResponse(BaseModel):
    course: str | None
    risk_level: str | None
    items: list[CohortReportItem]
    counts: dict[str, int]
    risk_level_counts: dict[str, int]
    assessment_counts: dict[str, int]
    total: int


def _user_view(row: sqlite3.Row) -> UserView:
    return UserView(id=row["id"], email=row["email"], full_name=row["full_name"], role=row["role"])


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in is required.")

    now = datetime.now(timezone.utc).isoformat()
    row = connection.execute(
        """SELECT users.id, users.email, users.full_name, users.role, sessions.token_hash
           FROM sessions JOIN users ON users.id = sessions.user_id
           WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.is_active = 1""",
        (hash_session_token(credentials.credentials), now),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is invalid or expired.")
    return dict(row)


def require_roles(*allowed_roles: str) -> Callable[..., dict[str, Any]]:
    """Build an API dependency that permits only the listed roles."""
    def role_dependency(user: Annotated[dict[str, Any], Depends(get_current_user)]) -> dict[str, Any]:
        if user["role"] not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your role cannot use this function.")
        return user

    return role_dependency


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> LoginResponse:
    email = payload.email.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    user = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user is None or not user["is_active"] or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")

    token = new_session_token()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat()
    connection.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (hash_session_token(token), user["id"], expires_at),
    )
    connection.commit()
    return LoginResponse(access_token=token, expires_at=expires_at, user=_user_view(user))


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    user: Annotated[dict[str, Any], Depends(get_current_user)],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> None:
    connection.execute("DELETE FROM sessions WHERE token_hash = ?", (user["token_hash"],))
    connection.commit()


@app.get("/auth/me", response_model=UserView)
def who_am_i(user: Annotated[dict[str, Any], Depends(get_current_user)]) -> UserView:
    return UserView(id=user["id"], email=user["email"], full_name=user["full_name"], role=user["role"])


@app.get("/students", response_model=StudentPage)
def list_students(
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    course: str | None = None,
    outcome: str | None = None,
    predicted_outcome: str | None = None,
    attendance: Literal["Daytime", "Evening"] | None = None,
    scholarship: Literal["Yes", "No"] | None = None,
) -> StudentPage:
    """Return a paginated, searchable student list for signed-in staff."""
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(status_code=422, detail="Page must be positive and page_size must be between 1 and 100.")
    if outcome is not None and outcome not in {"Dropout", "Enrolled", "Graduate"}:
        raise HTTPException(status_code=422, detail="Outcome must be Dropout, Enrolled, or Graduate.")
    if predicted_outcome is not None and predicted_outcome not in {"Dropout", "Enrolled", "Graduate"}:
        raise HTTPException(status_code=422, detail="Predicted outcome must be Dropout, Enrolled, or Graduate.")

    clauses: list[str] = []
    values: list[Any] = []
    if search and search.strip():
        query = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(student_id LIKE ? ESCAPE '\\' OR synthetic_name LIKE ? ESCAPE '\\')")
        values.extend((f"%{query}%", f"%{query}%"))
    if course and course.strip():
        clauses.append("course = ?")
        values.append(course.strip())
    if outcome:
        clauses.append("outcome = ?")
        values.append(outcome)
    if attendance is not None:
        clauses.append("""json_extract(features_json, '$."Daytime/evening attendance"') = ?""")
        values.append(int(attendance == "Daytime"))
    if scholarship is not None:
        clauses.append("""json_extract(features_json, '$."Scholarship holder"') = ?""")
        values.append(int(scholarship == "Yes"))
    if predicted_outcome:
        clauses.append(
            """EXISTS (
                   SELECT 1
                   FROM predictions latest
                   WHERE latest.student_id = students.student_id
                     AND latest.predicted_outcome = ?
                     AND NOT EXISTS (
                         SELECT 1
                         FROM predictions newer
                         WHERE newer.student_id = latest.student_id
                           AND (
                               newer.generated_at > latest.generated_at
                               OR (newer.generated_at = latest.generated_at
                                   AND newer.rowid > latest.rowid)
                           )
                     )
               )"""
        )
        values.append(predicted_outcome)

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    total = connection.execute(f"SELECT COUNT(*) FROM students{where_sql}", values).fetchone()[0]
    rows = connection.execute(
        f"SELECT student_id, synthetic_name, course, outcome FROM students{where_sql} "
        "ORDER BY student_id LIMIT ? OFFSET ?",
        (*values, page_size, (page - 1) * page_size),
    ).fetchall()
    return StudentPage(
        items=[StudentListItem(**dict(row)) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@app.get("/courses")
def course_choices(
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> list[str]:
    rows = connection.execute("SELECT DISTINCT course FROM students WHERE trim(course) <> '' ORDER BY course")
    return [row["course"] for row in rows]


@app.get("/students/{student_id}", response_model=StudentProfile)
def get_student(
    student_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> StudentProfile:
    """Return a student profile after checking that the caller is signed in."""
    row = connection.execute(
        "SELECT student_id, synthetic_name, course, outcome, features_json FROM students WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Student was not found.")
    try:
        features = json.loads(row["features_json"])
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored student profile is invalid.") from None
    return StudentProfile(
        student_id=row["student_id"],
        synthetic_name=row["synthetic_name"],
        course=row["course"],
        outcome=row["outcome"],
        features=features,
    )


@app.get("/dashboard/outcomes", response_model=OutcomeSummary, response_model_exclude_none=True)
def outcome_summary(
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
    include_risk: bool = False,
) -> OutcomeSummary:
    """Share aggregate statistics only. Report rows remain administrator-only."""
    counts = {name: 0 for name in ("Dropout", "Enrolled", "Graduate")}
    for row in connection.execute(
        "SELECT outcome, COUNT(*) AS count FROM students WHERE outcome IS NOT NULL GROUP BY outcome"
    ):
        counts[row["outcome"]] = row["count"]
    result = OutcomeSummary(counts=counts, total=sum(counts.values()))
    if include_risk:
        summary = summarize_cohort(connection)
        result.risk_level_counts = summary.risk_level_counts
        result.assessment_counts = summary.assessment_counts
    return result


@app.get("/students/{student_id}/predictions", response_model=list[PredictionHistoryItem])
def student_prediction_history(
    student_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> list[PredictionHistoryItem]:
    """Return the signed-in user's authorized view of one student's saved estimates."""
    student = connection.execute(
        "SELECT 1 FROM students WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    if student is None:
        raise HTTPException(status_code=404, detail="Student was not found.")
    return [PredictionHistoryItem(**_prediction_explanation_metadata(item)) for item in get_student_prediction_history(connection, student_id)]


def _prediction_explanation_metadata(item: dict[str, Any]) -> dict[str, Any]:
    """Add derived explanation metadata to the persisted prediction envelope."""
    result = dict(item)
    predicted = result.get("predicted_outcome")
    probabilities = result.get("probabilities", {})
    if isinstance(predicted, str) and isinstance(probabilities, dict):
        result["prediction_probability"] = probabilities.get(predicted)
    factors = result.get("explanation_factors", [])
    if isinstance(factors, list) and factors and isinstance(factors[0], dict):
        result["explanation_method"] = factors[0].get("explanation_method")
    return result


@app.get("/predictions/{prediction_id}/explanation", response_model=PredictionExplanation)
def prediction_explanation(
    prediction_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> PredictionExplanation:
    """Return the explanation saved with one prediction, without recomputing it."""
    explanation = get_prediction_explanation(connection, prediction_id)
    if explanation is None:
        raise HTTPException(status_code=404, detail="Prediction was not found.")
    return PredictionExplanation(**_prediction_explanation_metadata(explanation))


@app.get("/students/{student_id}/explanation", response_model=StudentExplanationResponse)
def latest_student_explanation(
    student_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> StudentExplanationResponse:
    """Return the latest saved explanation; do not run a second prediction."""
    student = connection.execute(
        "SELECT 1 FROM students WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    if student is None:
        raise HTTPException(status_code=404, detail="Student was not found.")
    history = get_student_prediction_history(connection, student_id)
    if not history:
        raise HTTPException(status_code=404, detail="No saved prediction exists for this student.")
    latest = history[0]
    factors = latest.get("explanation_factors", [])
    if not factors:
        raise HTTPException(status_code=503, detail="The saved prediction has no available explanation.")
    method = factors[0].get("explanation_method") if isinstance(factors[0], dict) else None
    probabilities = latest.get("probabilities", {})
    predicted_class = latest.get("predicted_outcome")
    probability = probabilities.get(predicted_class) if isinstance(probabilities, dict) else None
    if not isinstance(method, str) or not isinstance(probability, (float, int)):
        raise HTTPException(status_code=503, detail="The saved explanation response is incomplete.")
    return StudentExplanationResponse(
        student_id=latest["student_id"],
        prediction_id=latest["prediction_id"],
        predicted_class=predicted_class,
        prediction_probability=float(probability),
        probabilities=probabilities,
        model_version_id=latest["model_version_id"],
        explanation_method=method,
        generated_at=latest["generated_at"],
        explanation_factors=factors,
    )


def _registered_artifact(connection: sqlite3.Connection, model_version_id: str) -> Path:
    """Resolve only registered artifacts, including historical versions."""
    row = connection.execute(
        "SELECT artifact_path FROM model_versions WHERE model_version_id = ?",
        (model_version_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Model version was not found.")
    return _artifact_file(str(row["artifact_path"]))


@app.get("/models/active")
def active_model(
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> dict[str, str]:
    row = active_model_registration(connection)
    if row is None:
        raise HTTPException(status_code=404, detail="No model has been published.")
    return {"model_version_id": row["model_version_id"], "published_at": row["published_at"]}


@app.get("/models/{model_version_id}/metadata")
def model_metadata(
    model_version_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> dict[str, Any]:
    """Expose display fields only, excluding local paths and training internals."""
    _, metadata, _ = _verified_model_metadata(connection, model_version_id)
    dataset = metadata.get("dataset")
    if not isinstance(dataset, dict):
        raise HTTPException(status_code=503, detail="Model dataset metadata is unavailable.")
    return {
        **{key: metadata.get(key) for key in (
            "model_version_id", "algorithm", "class_order", "known_limitations", "intended_use",
        )},
        "dataset": {key: dataset.get(key) for key in (
            "records", "source", "source_feature_count", "target_counts",
        )},
    }


@app.get("/models/{model_version_id}/performance")
def model_performance(
    model_version_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> dict[str, Any]:
    """Return version-verified saved metrics without running inference or evaluation."""
    artifact = _registered_artifact(connection, model_version_id)
    try:
        return load_performance_summary(model_version_id, artifact)
    except PerformanceUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def _verified_model_metadata(
    connection: sqlite3.Connection, model_version_id: str,
) -> tuple[Path, dict[str, Any], str]:
    artifact = _registered_artifact(connection, model_version_id)
    metadata_path = artifact.parent / "metadata.json"
    if not artifact.is_file():
        raise HTTPException(status_code=503, detail="The registered model artifact is unavailable.")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Registered model metadata is unavailable.") from error
    if (
        not isinstance(metadata, dict)
        or metadata.get("model_version_id") != model_version_id
        or digest != str(metadata.get("artifact_sha256")).lower()
    ):
        raise HTTPException(status_code=503, detail="Registered model version or checksum is incompatible.")
    return artifact, metadata, digest


def _global_importance_json_path(connection: sqlite3.Connection, model_version_id: str) -> tuple[Path, str]:
    artifact, _, digest = _verified_model_metadata(connection, model_version_id)
    result_path = artifact.parent / "explainability" / "results" / "global_feature_importance.json"
    return result_path, digest


@app.get(
    "/models/{model_version_id}/feature-importance",
    response_model=GlobalFeatureImportanceResponse,
)
def model_global_feature_importance(
    model_version_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> GlobalFeatureImportanceResponse:
    """Return the precomputed global summary bound to one registered model."""
    result_path, artifact_digest = _global_importance_json_path(connection, model_version_id)
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Global feature importance is unavailable.") from error
    if not isinstance(result, dict):
        raise HTTPException(status_code=503, detail="Global feature importance has an invalid response format.")
    result_digest = result.get("model_artifact_sha256")
    if (
        result.get("model_version_id") != model_version_id
        or not isinstance(result_digest, str)
        or result_digest.lower() != artifact_digest.lower()
        or result.get("class_order") != list(OUTCOME_ORDER)
        or not isinstance(result.get("features"), list)
        or len(result["features"]) != len(FEATURE_COLUMNS)
        or {item.get("feature_name") for item in result["features"] if isinstance(item, dict)}
        != set(FEATURE_COLUMNS)
    ):
        raise HTTPException(status_code=503, detail="Global feature importance does not match this model version.")
    try:
        return GlobalFeatureImportanceResponse(**result)
    except Exception as error:
        raise HTTPException(status_code=503, detail="Global feature importance has an invalid response format.") from error


@app.post("/students/{student_id}/predictions", response_model=CreatedPrediction, status_code=201)
def request_student_prediction(
    student_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> CreatedPrediction:
    """Request and persist one estimate; unavailable models produce no saved result."""
    student = connection.execute(
        "SELECT features_json FROM students WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    if student is None:
        raise HTTPException(status_code=404, detail="Student was not found.")
    try:
        features = json.loads(student["features_json"])
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=422, detail="This student's feature data is invalid.") from None

    try:
        result = predict_student(features, student_id=student_id)
    except InvalidPredictionInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except ModelUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None

    required = {"model_version_id", "predicted_outcome", "probabilities"}
    if not isinstance(result, dict) or not required.issubset(result):
        raise HTTPException(status_code=503, detail="The model service returned an incomplete result.")
    version_id = result["model_version_id"]
    if not isinstance(version_id, str) or connection.execute(
        "SELECT 1 FROM model_versions WHERE model_version_id = ?", (version_id,)
    ).fetchone() is None:
        raise HTTPException(status_code=503, detail="The model version is not registered in the application.")

    try:
        prediction_id = create_prediction(
            connection,
            student_id=student_id,
            requested_by_user_id=user["id"],
            model_version_id=version_id,
            predicted_outcome=result["predicted_outcome"],
            probabilities=result["probabilities"],
            explanation_factors=result.get("explanation_factors", []),
        )
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=502, detail=f"The model returned an invalid result: {error}") from None

    connection.commit()
    saved = next(
        item for item in get_student_prediction_history(connection, student_id)
        if item["prediction_id"] == prediction_id
    )
    return CreatedPrediction(
        **_prediction_explanation_metadata(saved),
        decision_support_notice=(
            "This estimate is for human review and decision support only. "
            "It is not an automatic decision about the student."
        ),
    )


@app.post("/students/{student_id}/follow-ups", response_model=FollowUpAction, status_code=201)
def create_student_follow_up(
    student_id: str,
    request: CreateFollowUpRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> FollowUpAction:
    """Create an Open follow-up for one student."""
    try:
        action_id = create_follow_up(
            connection,
            student_id=student_id,
            created_by_user_id=user["id"],
            assignee_user_id=request.assignee_user_id,
            prediction_id=request.prediction_id,
            action_type=request.action_type,
            note=request.note,
            due_date=request.due_date,
        )
    except LookupError as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from None
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from None
    connection.commit()
    return FollowUpAction(**get_follow_up(connection, action_id))


@app.patch("/follow-ups/{action_id}", response_model=FollowUpAction)
def change_follow_up(
    action_id: str,
    request: UpdateFollowUpRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> FollowUpAction:
    """Add a note or advance one follow-up through its valid status sequence."""
    try:
        result = update_follow_up(
            connection,
            action_id=action_id,
            changed_by_user_id=user["id"],
            note=request.note,
            status=request.status,
        )
    except LookupError as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from None
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from None
    connection.commit()
    return FollowUpAction(**result)


@app.get("/students/{student_id}/follow-ups", response_model=list[FollowUpAction])
def student_follow_up_history(
    student_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor", "Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> list[FollowUpAction]:
    """Return a student's follow-up actions and append-only history."""
    if connection.execute(
        "SELECT 1 FROM students WHERE student_id = ?", (student_id,)
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="Student was not found.")
    return [FollowUpAction(**item) for item in get_student_follow_ups(connection, student_id)]


@app.post("/predictions/{prediction_id}/override", response_model=PredictionDecision)
def override_prediction(
    prediction_id: str,
    request: OverridePredictionRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> PredictionDecision:
    """Record an Advisor override while preserving the original estimate."""
    try:
        result = record_prediction_decision(
            connection,
            prediction_id=prediction_id,
            actor_user_id=user["id"],
            decision_status="Overridden",
            reason=request.reason,
            override_outcome=request.override_outcome,
        )
    except LookupError as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from None
    except PredictionAlreadyReviewedError as error:
        connection.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from None
    except PermissionError as error:
        connection.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from None
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from None
    connection.commit()
    return PredictionDecision(**result)


@app.post("/predictions/{prediction_id}/dismiss", response_model=PredictionDecision)
def dismiss_prediction(
    prediction_id: str,
    request: DismissPredictionRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> PredictionDecision:
    """Record a dismissal while preserving the original estimate."""
    try:
        result = record_prediction_decision(
            connection,
            prediction_id=prediction_id,
            actor_user_id=user["id"],
            decision_status="Dismissed",
            reason=request.reason,
        )
    except LookupError as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from None
    except PredictionAlreadyReviewedError as error:
        connection.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from None
    except PermissionError as error:
        connection.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from None
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from None
    connection.commit()
    return PredictionDecision(**result)


@app.post("/predictions/{prediction_id}/accept", response_model=PredictionDecision)
def accept_prediction(
    prediction_id: str,
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> PredictionDecision:
    """Record Advisor acceptance as a separate review of the original prediction."""
    try:
        result = record_prediction_review(
            connection,
            prediction_id=prediction_id,
            actor_user_id=user["id"],
            action="Accepted",
        )
    except LookupError as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from None
    except PredictionAlreadyReviewedError as error:
        connection.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from None
    except PermissionError as error:
        connection.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from None
    except (TypeError, ValueError, sqlite3.IntegrityError) as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from None
    connection.commit()
    return PredictionDecision(**result)


@app.get("/admin/users", response_model=list[ManagedUserView])
def list_accounts(
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
):
    return [dict(row) for row in connection.execute(
        "SELECT id, full_name, email, role, is_active FROM users ORDER BY full_name, id"
    )]


@app.get("/assignees")
def list_assignees(
    user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
):
    return [dict(row) for row in connection.execute(
        "SELECT id, full_name FROM users WHERE is_active = 1 ORDER BY full_name, id"
    )]


@app.post("/admin/users", response_model=ManagedUserView, status_code=201)
def create_user(
    request: CreateUserRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> ManagedUserView:
    """Create one staff account and append an auditable account-change event."""
    email = request.email.strip().casefold()
    full_name = request.full_name.strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if not full_name:
        raise HTTPException(status_code=422, detail="Full name cannot be blank.")

    try:
        user_id = create_managed_user(
            connection,
            email=email,
            full_name=full_name,
            password_hash=hash_password(request.password),
            role=request.role,
        )
        create_audit_event(
            connection,
            actor_user_id=user["id"],
            action="user_created",
            target_type="user",
            target_id=str(user_id),
            details={"email": email, "full_name": full_name, "role": request.role},
        )
        connection.commit()
    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise HTTPException(status_code=409, detail="A user with this email already exists.") from error

    row = get_managed_user(connection, user_id)
    if row is None:
        raise HTTPException(status_code=500, detail="The created user could not be read.")
    return ManagedUserView(**dict(row))


@app.patch("/admin/users/{user_id}", response_model=ManagedUserView)
def update_user(
    user_id: int,
    request: UpdateUserRequest,
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
) -> ManagedUserView:
    """Assign a role or activate/deactivate one staff account."""
    if request.role is None and request.is_active is None:
        raise HTTPException(status_code=422, detail="Provide a role or activation change.")

    current = get_managed_user(connection, user_id)
    if current is None:
        raise HTTPException(status_code=404, detail="User was not found.")
    if user_id == user["id"] and request.is_active is False:
        raise HTTPException(status_code=409, detail="An administrator cannot deactivate their own account.")

    try:
        updated = update_managed_user(
            connection,
            user_id=user_id,
            role=request.role,
            is_active=request.is_active,
        )
        if updated is None:
            connection.rollback()
            raise HTTPException(status_code=404, detail="User was not found.")
        if request.role is not None and request.role != current["role"]:
            create_audit_event(
                connection,
                actor_user_id=user["id"],
                action="user_role_changed",
                target_type="user",
                target_id=str(user_id),
                details={"old_role": current["role"], "new_role": request.role},
            )
        if request.is_active is not None and request.is_active != bool(current["is_active"]):
            create_audit_event(
                connection,
                actor_user_id=user["id"],
                action="user_deactivated" if not request.is_active else "user_activated",
                target_type="user",
                target_id=str(user_id),
                details={
                    "old_is_active": bool(current["is_active"]),
                    "new_is_active": request.is_active,
                },
            )
        connection.commit()
    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail="The requested account change is invalid.") from error

    return ManagedUserView(**dict(updated))


@app.get("/admin/audit-events", response_model=AuditEventPage)
def audit_events(
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
    page: int = 1,
    page_size: int = 50,
    action: str | None = None,
    target_type: str | None = None,
) -> AuditEventPage:
    """Return the append-only audit log to Administrators."""
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(status_code=422, detail="Page must be positive and page_size must be between 1 and 100.")
    try:
        items, total = get_audit_events(
            connection,
            page=page,
            page_size=page_size,
            action=action.strip() if action and action.strip() else None,
            target_type=target_type.strip() if target_type and target_type.strip() else None,
        )
    except sqlite3.DatabaseError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    return AuditEventPage(
        items=[AuditEventItem(**item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


def _cohort_report(
    connection: sqlite3.Connection,
    course: str | None,
    risk_level: str | None,
) -> CohortReportResponse:
    """Validate and build one cohort report response."""
    normalized_course = course.strip() if course and course.strip() else None
    normalized_risk = risk_level.strip() if risk_level and risk_level.strip() else None
    if normalized_risk is not None and normalized_risk not in RISK_LEVEL_BY_OUTCOME.values():
        raise HTTPException(status_code=422, detail="Risk level must be High, Medium, or Low.")

    summary = summarize_cohort(
        connection,
        course=normalized_course,
        risk_level=normalized_risk,
    )
    return CohortReportResponse(
        course=normalized_course,
        risk_level=normalized_risk,
        items=[CohortReportItem(**item) for item in summary.items],
        counts=summary.counts,
        risk_level_counts=summary.risk_level_counts,
        assessment_counts=summary.assessment_counts,
        total=len(summary.items),
    )


@app.get("/reports/cohort", response_model=CohortReportResponse)
def cohort_report(
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
    course: str | None = None,
    risk_level: str | None = None,
) -> CohortReportResponse:
    """Return latest-prediction cohort counts and rows for an Administrator."""
    return _cohort_report(connection, course, risk_level)


@app.get("/reports/cohort/export")
def export_cohort_report(
    user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))],
    connection: Annotated[sqlite3.Connection, Depends(database_connection)],
    course: str | None = None,
    risk_level: str | None = None,
) -> Response:
    """Export permitted cohort rows as CSV and append an audit event."""
    report = _cohort_report(connection, course, risk_level)
    buffer = StringIO(newline="")
    fieldnames = [
        "student_id",
        "synthetic_name",
        "course",
        "predicted_outcome",
        "risk_level",
        "probability",
        "model_version_id",
        "generated_at",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(item.model_dump() for item in report.items)

    create_audit_event(
        connection,
        actor_user_id=user["id"],
        action="cohort_report_exported",
        target_type="report",
        target_id="cohort",
        details={
            "course": report.course,
            "risk_level": report.risk_level,
            "row_count": report.total,
        },
    )
    connection.commit()
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="cohort-report.csv"'},
    )


@app.get("/auth/advisor-only")
def advisor_only(user: Annotated[dict[str, Any], Depends(require_roles("Advisor"))]) -> dict[str, str]:
    """Small example endpoint for checking server-side Advisor permissions."""
    return {"message": "Advisor access granted.", "signed_in_as": user["email"]}


@app.get("/auth/administrator-only")
def administrator_only(user: Annotated[dict[str, Any], Depends(require_roles("Administrator"))]) -> dict[str, str]:
    """Small example endpoint for checking server-side Administrator permissions."""
    return {"message": "Administrator access granted.", "signed_in_as": user["email"]}
