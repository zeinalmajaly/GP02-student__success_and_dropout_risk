"""Deterministic companion generation and release checks in isolated directories."""

import json
import os
from pathlib import Path
import shutil

import joblib
import pandas as pd
import pytest

from src.db.database import connection_scope, initialize_database
from src.ml import background, explain, predictor, train
from src.ml.publish import publish_model


RELEASE = train.DEFAULT_OUTPUT_DIR / train.DEFAULT_MODEL_VERSION


def candidate(folder):
    folder.mkdir()
    artifact = folder / "model.joblib"
    shutil.copyfile(RELEASE / "model.joblib", artifact)
    metadata = json.loads((RELEASE / "metadata.json").read_text(encoding="utf-8"))
    metadata.update(model_version_id="test-forest", artifact_path=str(artifact))
    path = folder / "metadata.json"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    return path


def test_repeatable_training_cohort_only(tmp_path, monkeypatch):
    frame = pd.DataFrame(1, index=range(4424), columns=train.FEATURE_COLUMNS)
    frame["GDP"] = range(len(frame))
    labels = pd.Series([train.OUTCOME_ORDER[i % 3] for i in range(len(frame))])
    metadata = json.loads((RELEASE / "metadata.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(background, "_load_local_dataset", lambda path: (frame, labels, metadata["dataset"]))
    first = candidate(tmp_path / "one")
    info = background.generate_background(first)
    assert info == background.generate_background(candidate(tmp_path / "two"))
    assert info["model_version_id"] == "test-forest"
    assert info["model_artifact_sha256"] == metadata["artifact_sha256"]
    assert info["selection_seed"] == 42
    assert info["sample_count"] == len(set(info["selected_row_indices"])) == 100
    sample = joblib.load(first.parent / "explainability/background.joblib")
    split = train.stratified_split(frame, labels, random_state=42)
    assert set(sample.GDP).isdisjoint(split.X_test.GDP)
    assert list(sample.columns) == list(train.FEATURE_COLUMNS)
    with pytest.raises(FileExistsError):
        background.generate_background(first)
    assert background._sha256_file(first.parent / "explainability/background.joblib") == info["background_sha256"]


@pytest.mark.parametrize("change", ["model", "dataset", "seed", "schema", "classifier"])
def test_invalid_provenance_writes_nothing(tmp_path, monkeypatch, change):
    path = candidate(tmp_path / "trial")
    metadata = json.loads(path.read_text())
    if change == "model":
        metadata["artifact_sha256"] = "0" * 64
    elif change == "dataset":
        monkeypatch.setattr(background, "_load_local_dataset", lambda path: (None, None, {"sha256": "bad"}))
    elif change == "seed":
        metadata["split_strategy"]["random_seed"] = 7
    elif change == "schema":
        metadata["feature_list"].reverse()
    else:
        metadata["algorithm"] = "LogisticRegression"
    path.write_text(json.dumps(metadata))
    with pytest.raises((ValueError, predictor.ModelUnavailableError)):
        background.generate_background(path)
    assert not (path.parent / "explainability").exists()


@pytest.mark.skipif(not train.DEFAULT_DATASET_PATH.is_file(), reason="Requires local UCI CSV")
def test_release_companion_publication_and_all_predicted_classes(tmp_path, monkeypatch):
    path = candidate(tmp_path / "trial")
    info = background.generate_background(path)
    saved = RELEASE / "explainability"
    expected = json.loads((saved / "background_metadata.json").read_text())
    assert info["selected_row_indices"] == expected["selected_row_indices"]
    pd.testing.assert_frame_equal(joblib.load(path.parent / "explainability/background.joblib"),
                                  joblib.load(saved / "background.joblib"), check_exact=True)
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "trial.db"))
    initialize_database()
    with connection_scope() as connection:
        publish_model(path, connection)
    version, artifact, digest, model = predictor._active_model()
    assert version == info["model_version_id"]
    X, y, _ = train._load_local_dataset(train.DEFAULT_DATASET_PATH)
    rows = train.stratified_split(X, y, random_state=42).X_test
    predictions = list(model.predict(rows))
    for label in train.OUTCOME_ORDER:
        row = rows.iloc[[predictions.index(label)]]
        probabilities = dict(zip(model.classes_, model.predict_proba(row)[0], strict=True))
        result = explain.explain_prediction(
            student_id="TEST", features=row, model_version_id=version, model=model,
            predicted_outcome=label, probabilities=probabilities, artifact_path=artifact,
            model_sha256=digest,
        )
        assert result["predicted_class"] == label
        assert result["prediction_probability"] == probabilities[label]
        factors = result["feature_contributions"]
        assert len(factors) == 26
        assert {f["feature_name"] for f in factors} == set(train.FEATURE_COLUMNS)
        reconstructed = result["base_value"] + sum(f["contribution"] for f in factors)
        assert abs(reconstructed - probabilities[label]) <= 1e-5


def test_global_export_matches_release():
    if not os.environ.get("SHAP_REPRO_DIR"):
        pytest.skip("Set SHAP_REPRO_DIR to the regenerated global export directory")
    output = Path(os.environ["SHAP_REPRO_DIR"]).resolve()
    saved = RELEASE / "explainability/results"
    assert output != saved.resolve()
    name = "global_feature_importance.json"
    original = json.loads((saved / name).read_text(encoding="utf-8"))
    actual = json.loads((output / name).read_text(encoding="utf-8"))
    assert actual["model_artifact_sha256"] == original["model_artifact_sha256"]
    assert actual["evaluation_dataset"]["dataset_sha256"] == original["evaluation_dataset"]["dataset_sha256"]
    assert actual["features"] == original["features"]
