"""Tests for loading and using the registered evaluated prediction model."""
from __future__ import annotations

from contextlib import nullcontext
import json
from pathlib import Path
import sqlite3
from unittest.mock import Mock

import pytest

from src.db.database import connection_scope, initialize_database
from src.db.predictions import register_model_version
from src.ml import predictor
from src.ml.preprocessing import FEATURE_COLUMNS, NUMERICAL_FEATURES
from src.ml.publish import publish_model

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_METADATA = PROJECT_ROOT / "models" / "student-outcome-v0.2.0" / "metadata.json"


@pytest.fixture
def prediction_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "prediction-test.db"))
    initialize_database()
    predictor._load_registered_model.cache_clear()


def _model_features() -> dict[str, int | float]:
    return {name: 1.0 if name in NUMERICAL_FEATURES else 1 for name in FEATURE_COLUMNS}


def test_registered_checksum_mismatch_rejected_before_deserialization(
    prediction_database, tmp_path, monkeypatch
):
    metadata = json.loads(MODEL_METADATA.read_text(encoding="utf-8"))
    artifact = tmp_path / "model.joblib"
    artifact.write_bytes(b"damaged after publication")
    metadata["artifact_path"] = str(artifact)
    (tmp_path / "metadata.json").write_text(json.dumps(metadata))
    with connection_scope() as connection:
        register_model_version(connection, model_version_id=metadata["model_version_id"],
                               artifact_path=str(artifact), intended_use="Test")
    load = Mock()
    monkeypatch.setattr(predictor.joblib, "load", load)
    with pytest.raises(predictor.ModelUnavailableError, match="checksum"):
        predictor.predict_student(_model_features(), student_id="STU-TEST")
    load.assert_not_called()


@pytest.mark.parametrize("vector", [
    [True, 0, 0], ["0.7", 0.2, 0.1], [float("nan"), 0, 1],
    [0.6, 0.1, 0.1], [0.7, 0.3], [1.1, -0.1, 0],
])
def test_malformed_model_probabilities_rejected_before_shap(monkeypatch, vector):
    model = Mock(classes_=["Dropout", "Enrolled", "Graduate"])
    model.predict.return_value = ["Dropout"]
    model.predict_proba.return_value = [vector]
    monkeypatch.setattr(predictor, "_active_model", lambda: ("test", "unused", "a" * 64, model))
    explain = Mock(side_effect=AssertionError("Invalid output reached SHAP"))
    monkeypatch.setattr(predictor, "explain_prediction", explain)
    with pytest.raises(predictor.ModelUnavailableError, match="invalid result"):
        predictor.predict_student(_model_features(), student_id="STU-TEST")
    explain.assert_not_called()


def test_prediction_maps_probability_columns_by_class_label(monkeypatch):
    model = Mock(classes_=["Graduate", "Dropout", "Enrolled"])
    model.predict.return_value = ["Enrolled"]
    model.predict_proba.return_value = [[0.2, 0.1, 0.7]]
    monkeypatch.setattr(predictor, "_active_model", lambda: ("test", "unused", "a" * 64, model))
    explain = Mock(return_value={"prediction_probability": 0.7, "explanation_method": "fixture",
                                 "feature_contributions": []})
    monkeypatch.setattr(predictor, "explain_prediction", explain)
    result = predictor.predict_student(_model_features(), student_id="STU-TEST")
    expected = {"Dropout": 0.1, "Enrolled": 0.7, "Graduate": 0.2}
    assert result["probabilities"] == expected
    assert explain.call_args.kwargs["probabilities"] == expected
    assert explain.call_args.kwargs["predicted_outcome"] == "Enrolled"


def test_no_registered_model_raises_clear_error(prediction_database: None) -> None:
    with pytest.raises(predictor.ModelUnavailableError, match="No evaluated model"):
        predictor.predict_student(_model_features(), student_id="STU-TEST")


@pytest.mark.parametrize("fail", [False, True])
def test_registry_connection_closes_after_commit_or_rollback(prediction_database, fail):
    with pytest.raises(RuntimeError, match="Rollback") if fail else nullcontext():
        with connection_scope() as db:
            register_model_version(db, model_version_id="trial", artifact_path="trial.joblib",
                                   intended_use="Test")
            if fail:
                raise RuntimeError("Rollback")
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        db.execute("SELECT 1")
    with connection_scope() as check:
        assert check.execute("SELECT count(*) FROM model_versions").fetchone()[0] == int(not fail)


def test_all_missing_allowlisted_values_rejected_before_model_lookup(prediction_database):
    features = dict.fromkeys(FEATURE_COLUMNS)
    features["student_id"] = "STU-TEST"
    with pytest.raises(predictor.InvalidPredictionInputError, match="observed"):
        predictor.predict_student(features, student_id="STU-TEST")


def test_registered_project_artifact_returns_real_model_probabilities(prediction_database: None) -> None:
    with connection_scope() as connection:
        published = publish_model(MODEL_METADATA, connection)
        connection.commit()

    result = predictor.predict_student(_model_features(), student_id="STU-TEST")

    assert result["model_version_id"] == published["model_version_id"] == "student-outcome-v0.2.0"
    assert result["predicted_outcome"] in {"Dropout", "Enrolled", "Graduate"}
    assert set(result["probabilities"]) == {"Dropout", "Enrolled", "Graduate"}
    assert all(0 <= value <= 1 for value in result["probabilities"].values())
    assert sum(result["probabilities"].values()) == pytest.approx(1.0)
    partial = dict.fromkeys(FEATURE_COLUMNS)
    partial[FEATURE_COLUMNS[0]] = 1
    imputed = predictor.predict_student(partial, student_id="STU-PARTIAL")
    assert imputed["explanation_factors"]
    predictor._load_registered_model.cache_clear()
