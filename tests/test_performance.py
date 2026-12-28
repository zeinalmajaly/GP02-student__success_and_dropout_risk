"""Verify published performance without fitting or loading an estimator."""

import json
from pathlib import Path

import pytest

from src.ml.performance import PerformanceUnavailable, load_performance_summary


ROOT = Path(__file__).resolve().parents[1]
VERSION = "student-outcome-v0.2.0"
MODEL = ROOT / "models" / VERSION
RESULTS = MODEL / "evaluation" / "evaluation_results.json"


def test_saved_summary_keeps_validation_and_test_separate():
    summary = load_performance_summary(VERSION, MODEL / "model.joblib")
    snapshot = ROOT / "docs" / "v0.5.0_model_performance.json"
    assert json.loads(snapshot.read_text(encoding="utf-8")) == summary
    saved = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert summary["training"]["metrics"] is None
    assert summary["held_out_test"]["baseline_metrics"] is None
    assert summary["evaluation_generated_at"] == saved["generated_at"]
    assert summary["methodology"]["split_sizes"] == saved["split_sizes"]
    pairs = [(summary["held_out_test"]["metrics"], saved["final_test_selected_model"])]
    for key in ("logistic_regression", "random_forest"):
        pairs.append((summary["validation"]["candidates"][key], saved["validation_candidates"][key]))
    for metrics, original in pairs:
        for key in ("accuracy", "macro_f1", "per_class", "weighted_f1"):
            assert metrics[key] == original[key]
        assert metrics["confusion_matrix"] == {
            "actual_rows": original["class_order"], "predicted_columns": original["class_order"],
            "values": original["confusion_matrix"],
        }


@pytest.fixture
def evaluation_copy(tmp_path):
    # Only temporary copies are changed during malformed-source tests.
    import shutil

    (tmp_path / "evaluation").mkdir()
    for source in (MODEL / "metadata.json", MODEL / "model.joblib", RESULTS):
        shutil.copyfile(source, tmp_path / source.relative_to(MODEL))
    return tmp_path / "evaluation" / RESULTS.name


@pytest.mark.parametrize("field", ["model_version_id", "artifact_sha256", "dataset_sha256", "class_order"])
def test_reject_mismatched_sources(evaluation_copy, field):
    report = json.loads(evaluation_copy.read_text(encoding="utf-8"))
    report[field] = "wrong"
    evaluation_copy.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(PerformanceUnavailable):
        load_performance_summary(VERSION, evaluation_copy.parents[1] / "model.joblib")


def test_summary_labels_dimensions_and_split_identity():
    summary = load_performance_summary(VERSION, MODEL / "model.joblib")
    assert summary["model_version_id"] == VERSION
    labels = ["Dropout", "Enrolled", "Graduate"]
    candidates = summary["validation"]["candidates"]
    final = summary["held_out_test"]["metrics"]
    assert round(candidates["random_forest"]["macro_f1"], 4) == 0.6666
    assert round(final["macro_f1"], 4) == 0.6807
    for block in [*candidates.values(), final]:
        matrix = block["confusion_matrix"]
        assert matrix["actual_rows"] == matrix["predicted_columns"] == labels
        assert len(matrix["values"]) == 3
        for label, row in zip(labels, matrix["values"]):
            assert len(row) == 3
            assert sum(row) == block["per_class"][label]["support"]


@pytest.mark.parametrize("issue", ["ragged", "swapped", "accuracy", "support", "precision"])
def test_reject_inconsistent_partition_metrics(evaluation_copy, issue):
    report = json.loads(evaluation_copy.read_text(encoding="utf-8"))
    final = report["final_test_selected_model"]
    if issue == "ragged":
        final["confusion_matrix"][0].pop()
    elif issue == "swapped":
        report["final_test_selected_model"] = report["validation_candidates"]["random_forest"]
    elif issue == "accuracy":
        final["accuracy"] = report["validation_candidates"]["random_forest"]["accuracy"]
    else:
        final["per_class"]["Dropout"][issue] = 0
    evaluation_copy.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(PerformanceUnavailable):
        load_performance_summary(VERSION, evaluation_copy.parents[1] / "model.joblib")


def test_unavailable_optional_scores_never_use_validation(evaluation_copy):
    report = json.loads(evaluation_copy.read_text(encoding="utf-8"))
    final = report["final_test_selected_model"]
    for key, alternate in [("precision", "precision"), ("f1_score", "f1-score")]:
        del final["per_class"]["Enrolled"][key]
        del final["classification_report"]["Enrolled"][alternate]
    evaluation_copy.write_text(json.dumps(report), encoding="utf-8")
    summary = load_performance_summary(VERSION, evaluation_copy.parents[1] / "model.joblib")
    scores = summary["held_out_test"]["metrics"]["per_class"]["Enrolled"]
    assert scores["precision"] is None and scores["f1_score"] is None
    assert scores["recall"] == final["per_class"]["Enrolled"]["recall"]


def test_missing_optional_values_are_null_and_damaged_artifact_rejected(evaluation_copy):
    report = json.loads(evaluation_copy.read_text(encoding="utf-8"))
    del report["generated_at"]
    test = report["final_test_selected_model"]
    del test["accuracy"], test["classification_report"]["accuracy"]
    evaluation_copy.write_text(json.dumps(report), encoding="utf-8")
    artifact = evaluation_copy.parents[1] / "model.joblib"
    summary = load_performance_summary(VERSION, artifact)
    assert summary["evaluation_generated_at"] is None
    assert summary["held_out_test"]["metrics"]["accuracy"] is None
    artifact.write_bytes(b"invalid")
    with pytest.raises(PerformanceUnavailable):
        load_performance_summary(VERSION, artifact)
