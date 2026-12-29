"""Load the active registered student outcome model and make one estimate."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from numbers import Real
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.db.database import PROJECT_ROOT, connection_scope
from src.db.predictions import active_model_registration
from src.ml.explain import ExplanationError, explain_prediction
from src.ml.risk import validate_probabilities
from src.ml.preprocessing import FEATURE_COLUMNS, OUTCOME_ORDER, PreprocessingError, validate_feature_frame


class ModelUnavailableError(RuntimeError):
    """Raised when no published model is ready for prediction."""


class InvalidPredictionInputError(ValueError):
    """Raised when stored student features cannot be passed to the model."""


def _artifact_file(raw_path: str) -> Path:
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate.resolve()


def read_model(version_id: str, artifact_path: str, expected_sha256: str) -> Any:
    """Load one checksum-verified artifact registered in the application DB."""
    artifact = _artifact_file(artifact_path)
    if not artifact.is_file():
        raise ModelUnavailableError(f"Registered model artifact is missing: {artifact}")
    actual_sha256 = hashlib.sha256(artifact.read_bytes()).hexdigest()
    if actual_sha256.lower() != expected_sha256.lower():
        raise ModelUnavailableError(f"Registered model artifact checksum does not match for {version_id}.")
    try:
        model = joblib.load(artifact)
    except Exception as error:
        raise ModelUnavailableError(f"Could not load registered model {version_id}: {error}") from error
    if not callable(getattr(model, "predict", None)) or not callable(getattr(model, "predict_proba", None)):
        raise ModelUnavailableError(f"Registered model {version_id} does not support class probabilities.")
    trained_features = getattr(model, "feature_names_in_", None)
    if trained_features is None or tuple(str(name) for name in trained_features) != tuple(FEATURE_COLUMNS):
        raise ModelUnavailableError(f"Registered model {version_id} has an incompatible feature schema.")
    return model


_load_registered_model = lru_cache(maxsize=2)(read_model)


def _active_model() -> tuple[str, str, str, Any]:
    try:
        with connection_scope() as connection:
            row = active_model_registration(connection)
    except Exception as error:
        raise ModelUnavailableError(f"Could not read the published model registry: {error}") from error
    if row is None:
        raise ModelUnavailableError("No evaluated model has been published yet.")

    version_id = str(row["model_version_id"])
    registered_path = str(row["artifact_path"])
    metadata_path = _artifact_file(registered_path).parent / "metadata.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ModelUnavailableError(f"Could not read registered model metadata at {metadata_path}: {error}") from error
    expected_sha256 = validate_model_metadata(metadata, version_id)
    try:
        return (
            version_id,
            str(_artifact_file(registered_path)),
            expected_sha256,
            _load_registered_model(version_id, registered_path, expected_sha256),
        )
    except ModelUnavailableError:
        raise
    except Exception as error:
        raise ModelUnavailableError(f"Could not load registered model {version_id}: {error}") from error


def validate_model_metadata(metadata: dict[str, Any], version_id: str) -> str:
    if not isinstance(metadata, dict) or metadata.get("model_version_id") != version_id:
        raise ModelUnavailableError("Registered model version does not match its metadata.")
    expected_sha256 = metadata.get("artifact_sha256")
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        raise ModelUnavailableError("Registered model metadata has no valid artifact checksum.")
    if metadata.get("feature_list") != list(FEATURE_COLUMNS):
        raise ModelUnavailableError("Registered model metadata has an incompatible feature schema.")
    if metadata.get("target_classes") != list(OUTCOME_ORDER):
        raise ModelUnavailableError("Registered model metadata has an incompatible outcome order.")
    return expected_sha256


def predict_student(features: dict[str, Any], *, student_id: str | None = None) -> dict[str, Any]:
    """Return one versioned estimate with its matching individual explanation."""
    if not isinstance(student_id, str) or not student_id.strip():
        raise InvalidPredictionInputError("A student identifier is required to explain this prediction.")
    if not isinstance(features, dict) or not features:
        raise InvalidPredictionInputError("The student has no usable feature data.")
    try:
        validated = validate_feature_frame(pd.DataFrame([features]))
    except (PreprocessingError, TypeError, ValueError) as error:
        raise InvalidPredictionInputError(str(error)) from error

    if validated.isna().all(axis=None):
        raise InvalidPredictionInputError("At least one model feature must have an observed value.")
    return predict_with_model(validated, student_id, *_active_model())


def predict_with_model(
    validated: pd.DataFrame, student_id: str, version_id: str,
    artifact_path: str, model_sha256: str, model: Any,
) -> dict[str, Any]:
    """Run the same inference and SHAP checks for a candidate or active model."""
    try:
        predicted = str(model.predict(validated)[0])
        raw_probabilities = model.predict_proba(validated)[0]
        classes = tuple(str(value) for value in model.classes_)
        if (predicted not in OUTCOME_ORDER or set(classes) != set(OUTCOME_ORDER)
                or len(classes) != len(OUTCOME_ORDER) or len(raw_probabilities) != len(classes)):
            raise ValueError("The model returned an unknown or incomplete outcome class set.")
        if any(isinstance(value, bool) or not isinstance(value, Real) for value in raw_probabilities):
            raise ValueError("Model probabilities must be real numeric values.")
        probabilities = {label: float(raw_probabilities[classes.index(label)]) for label in OUTCOME_ORDER}
        validate_probabilities(probabilities)
    except (AttributeError, IndexError, OverflowError, TypeError, ValueError) as error:
        raise ModelUnavailableError(f"The registered model returned an invalid result: {error}") from error

    try:
        explanation = explain_prediction(
            student_id=student_id,
            features=validated,
            model_version_id=version_id,
            model=model,
            predicted_outcome=predicted,
            probabilities=probabilities,
            artifact_path=artifact_path,
            model_sha256=model_sha256,
        )
    except ExplanationError as error:
        raise ModelUnavailableError(f"The model explanation is unavailable: {error}") from error

    return {
        "model_version_id": version_id,
        "predicted_outcome": predicted,
        "probabilities": probabilities,
        "prediction_probability": explanation["prediction_probability"],
        "explanation_method": explanation["explanation_method"],
        "explanation_factors": explanation["feature_contributions"],
    }
