"""Tests for validated model publication using isolated temporary SQLite files."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from src.db.database import connection_scope, initialize_database
from src.ml import predictor, train
from src.ml.publish import (
    DuplicateModelVersionError,
    PublishingError,
    publish_model,
)


OUTCOMES = ("Dropout", "Enrolled", "Graduate")
SOURCE = Path(__file__).resolve().parents[1] / "models" / "student-outcome-v0.2.0"


@pytest.fixture
def app_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    database_path = tmp_path / "test-app.db"
    monkeypatch.setenv("APP_DB_PATH", str(database_path))
    initialize_database()
    return database_path


def make_metadata(tmp_path: Path, **overrides: object) -> Path:
    artifact = tmp_path / "small-model.joblib"
    shutil.copyfile(SOURCE / "model.joblib", artifact)
    companion = tmp_path / "explainability"
    companion.mkdir()
    shutil.copyfile(SOURCE / "explainability/background.joblib", companion / "background.joblib")
    background = json.loads((SOURCE / "explainability/background_metadata.json").read_text())
    background["model_version_id"] = "test-model-v1.0.0"
    (companion / "background_metadata.json").write_text(json.dumps(background))
    evaluation = {
        "macro_f1": 0.71,
        "per_class_recall": {"Dropout": 0.7, "Enrolled": 0.6, "Graduate": 0.8},
        "confusion_matrix": [[7, 2, 1], [2, 6, 2], [1, 1, 8]],
    }
    metadata: dict[str, object] = {
        "feature_list": background["feature_list"],
        "target_classes": list(OUTCOMES),
        "algorithm": "RandomForestClassifier",
        "model_version_id": "test-model-v1.0.0",
        "artifact_path": str(artifact),
        "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "final_test_selected_model": evaluation,
        "intended_use": "Decision support only; not an automatic student decision.",
        "known_limitations": ["Small synthetic test artifact."],
    }
    metadata.update(overrides)
    path = tmp_path / "metadata.json"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    return path


def test_successful_publish_stores_required_fields(app_db: Path, tmp_path: Path) -> None:
    metadata_path = make_metadata(tmp_path)
    with connection_scope() as connection:
        published = publish_model(metadata_path, connection)
        row = connection.execute(
            "SELECT * FROM model_versions WHERE model_version_id = ?",
            ("test-model-v1.0.0",),
        ).fetchone()

    assert published["model_version_id"] == "test-model-v1.0.0"
    assert row["artifact_path"] == (tmp_path / "small-model.joblib").as_posix()
    assert row["published_at"]
    assert row["intended_use"].startswith("Decision support")
    assert row["macro_f1"] == pytest.approx(0.71)
    assert json.loads(row["per_class_recall_json"]) == {
        label: value for label, value in zip(OUTCOMES, (0.7, 0.6, 0.8), strict=True)
    }
    assert json.loads(row["confusion_matrix_json"]) == [
        [7, 2, 1], [2, 6, 2], [1, 1, 8]
    ]
    assert "synthetic test artifact" in row["limitations"]


def test_publisher_accepts_training_metadata_evaluation_metrics_shape(
    app_db: Path, tmp_path: Path
) -> None:
    evaluation = {
        "class_order": list(OUTCOMES),
        "macro_f1": 0.71,
        "per_class_recall": {"Dropout": 0.7, "Enrolled": 0.6, "Graduate": 0.8},
        "confusion_matrix": [[7, 2, 1], [2, 6, 2], [1, 1, 8]],
    }
    metadata_path = make_metadata(
        tmp_path,
        final_test_selected_model=None,
        evaluation_metrics={"final_test_selected_model": evaluation},
    )
    with connection_scope() as connection:
        result = publish_model(metadata_path, connection)
    assert result["macro_f1"] == pytest.approx(0.71)

def test_missing_artifact_is_not_published(app_db: Path, tmp_path: Path) -> None:
    metadata_path = make_metadata(tmp_path, artifact_path=str(tmp_path / "missing.joblib"))
    with connection_scope() as connection:
        with pytest.raises(PublishingError, match="does not exist"):
            publish_model(metadata_path, connection)
        assert connection.execute("SELECT count(*) FROM model_versions").fetchone()[0] == 0


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"model_version_id": "../bad"}, "invalid"),
        ({"final_test_selected_model": None}, "evaluation"),
        ({"final_test_selected_model": {"macro_f1": 2}}, "macro_f1"),
        ({"intended_use": ""}, "intended_use"),
        ({"known_limitations": []}, "known_limitations"),
    ],
)
def test_invalid_metadata_is_not_published(
    app_db: Path, tmp_path: Path, overrides: dict[str, object], message: str
) -> None:
    metadata_path = make_metadata(tmp_path, **overrides)
    with connection_scope() as connection:
        with pytest.raises(PublishingError, match=message):
            publish_model(metadata_path, connection)
        assert connection.execute("SELECT count(*) FROM model_versions").fetchone()[0] == 0


def test_duplicate_version_is_rejected_without_overwrite(
    app_db: Path, tmp_path: Path
) -> None:
    metadata_path = make_metadata(tmp_path)
    with connection_scope() as connection:
        publish_model(metadata_path, connection)
        with pytest.raises(DuplicateModelVersionError, match="already registered"):
            publish_model(metadata_path, connection)
        assert connection.execute("SELECT count(*) FROM model_versions").fetchone()[0] == 1


def test_sql_failure_rolls_back_registry_insert(app_db: Path, tmp_path: Path) -> None:
    metadata_path = make_metadata(tmp_path)
    with connection_scope() as connection:
        connection.execute(
            """CREATE TRIGGER reject_test_model BEFORE INSERT ON model_versions
               WHEN NEW.model_version_id = 'test-model-v1.0.0'
               BEGIN SELECT RAISE(ABORT, 'forced insert failure'); END"""
        )
        with pytest.raises(PublishingError, match="rolled back"):
            publish_model(metadata_path, connection)
        assert connection.execute("SELECT count(*) FROM model_versions").fetchone()[0] == 0


@pytest.mark.parametrize("problem", [
    "algorithm", "feature_list", "target_classes", "missing_metadata",
    "missing_background", "checksum", "wrong_version", "invalid_model", "shap",
])
def test_failed_preflight_preserves_active_model(app_db, tmp_path, monkeypatch, problem):
    path = make_metadata(tmp_path)
    metadata = json.loads(path.read_text())
    companion = tmp_path / "explainability"
    info = companion / "background_metadata.json"
    background = companion / "background.joblib"
    with connection_scope() as connection:
        original = publish_model(SOURCE / "metadata.json", connection)
        if problem == "algorithm":
            metadata["algorithm"] = "LogisticRegression"
        elif problem in ("feature_list", "target_classes"):
            metadata[problem].reverse()
        elif problem == "missing_metadata":
            info.unlink()
        elif problem == "missing_background":
            background.unlink()
        elif problem == "checksum":
            background.write_bytes(b"damaged")
        elif problem == "wrong_version":
            data = json.loads(info.read_text())
            data["model_version_id"] = "other"
            info.write_text(json.dumps(data))
        elif problem == "invalid_model":
            Path(metadata["artifact_path"]).write_bytes(b"invalid")
            metadata["artifact_sha256"] = hashlib.sha256(b"invalid").hexdigest()
        elif problem == "shap":
            def fail_explanation(**kwargs):
                raise predictor.ExplanationError("reconstruction failed")
            monkeypatch.setattr(predictor, "explain_prediction", fail_explanation)
        path.write_text(json.dumps(metadata))
        with pytest.raises(PublishingError, match="compatibility"):
            publish_model(path, connection)
        assert connection.execute("SELECT count(*) FROM model_versions").fetchone()[0] == 1
    assert predictor._active_model()[0] == original["model_version_id"]


def test_training_rejects_existing_directory_before_reading_data(tmp_path):
    version = tmp_path / "existing"
    version.mkdir()
    artifact = version / "model.joblib"
    artifact.write_bytes(b"unchanged")
    with pytest.raises(train.TrainingError, match="immutable"):
        train.train_and_save(dataset_path=artifact, output_dir=tmp_path, model_version_id="existing")
    assert artifact.read_bytes() == b"unchanged"
