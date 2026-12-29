"""Read-only, JSON-ready performance reporting for the published UCI 697 model."""

from __future__ import annotations

import hashlib
import json
from math import isclose
from pathlib import Path
from typing import Any


class PerformanceUnavailable(ValueError):
    """The evaluation cannot be safely attributed to the requested model."""


def _score(value: Any) -> float | None:
    if value is None:
        return None
    if type(value) not in (float, int) or not 0 <= value <= 1:
        raise PerformanceUnavailable("Invalid evaluation score.")
    return value


def _verified_score(primary: Any, alternate: Any, expected: float | None = None) -> float | None:
    """Check redundant evidence without filling missing scores from matrix arithmetic."""
    value = _score(primary) if primary is not None else _score(alternate)
    if value is not None:
        for reference in (_score(alternate), expected):
            if reference is not None and not isclose(value, reference, abs_tol=1e-12):
                raise PerformanceUnavailable("Score disagrees with its evaluation partition.")
    return value


def _metrics(result: dict, saved: dict, labels: list[str], samples: int) -> dict:
    """Verify the overlapping metadata and return only public evaluation fields."""
    matrix = result["confusion_matrix"]
    if (
        result["class_order"] != labels or saved["class_order"] != labels
        or result["confusion_matrix_rows"] != "actual"
        or result["confusion_matrix_columns"] != "predicted"
        or matrix != saved["confusion_matrix"]
        or len(matrix) != len(labels)
        or any(len(row) != len(labels) for row in matrix)
        or any(type(n) is not int or n < 0 for row in matrix for n in row)
        or sum(map(sum, matrix)) != samples or result["samples"] != samples
        or result["macro_f1"] != saved["macro_f1"]
    ):
        raise PerformanceUnavailable("Inconsistent evaluation partition or matrix.")
    classification = result.get("classification_report", {})
    per_class = {}
    for index, label in enumerate(labels):
        scores = result["per_class"][label]
        if scores["recall"] != saved["per_class_recall"][label]:
            raise PerformanceUnavailable("Recall disagrees with published metadata.")
        detail = classification.get(label, {})
        actual = sum(matrix[index])
        predicted = sum(row[index] for row in matrix)
        correct = matrix[index][index]
        for support in (scores.get("support"), detail.get("support")):
            if support is not None and support != actual:
                raise PerformanceUnavailable("Class support disagrees with confusion matrix.")
        per_class[label] = {
            "precision": _verified_score(
                scores.get("precision"), detail.get("precision"), correct / predicted if predicted else None
            ),
            "recall": _verified_score(
                scores["recall"], detail.get("recall"), correct / actual if actual else None
            ),
            "f1_score": _verified_score(
                scores.get("f1_score"), detail.get("f1-score"),
                2 * correct / (actual + predicted) if actual + predicted else None,
            ),
            "support": scores.get("support", detail.get("support")),
        }
    return {
        "samples": samples,
        "accuracy": _verified_score(
            result.get("accuracy"), classification.get("accuracy"),
            sum(row[i] for i, row in enumerate(matrix)) / samples if samples else None,
        ),
        "macro_f1": _verified_score(result["macro_f1"], classification.get("macro avg", {}).get("f1-score")),
        "weighted_f1": _verified_score(
            result.get("weighted_f1"), classification.get("weighted avg", {}).get("f1-score")
        ),
        "per_class": per_class,
        "confusion_matrix": {
            "actual_rows": labels, "predicted_columns": labels, "values": matrix,
        },
    }


def load_performance_summary(model_version_id: str, artifact_path: str | Path) -> dict[str, Any]:
    """Read sibling metadata and evaluation JSON without deserializing the estimator."""
    artifact = Path(artifact_path)
    try:
        metadata = json.loads((artifact.parent / "metadata.json").read_text(encoding="utf-8"))
        report = json.loads(
            (artifact.parent / "evaluation" / "evaluation_results.json").read_text(encoding="utf-8")
        )
        with artifact.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return _summary(model_version_id, digest, metadata, report)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise PerformanceUnavailable("Model performance is unavailable or inconsistent.") from exc


def _summary(version: str, digest: str, metadata: dict, report: dict) -> dict:
    labels = metadata["class_order"]
    dataset = metadata["dataset"]
    split = metadata["split_strategy"]
    sizes = report["split_sizes"]
    if (
        metadata["model_version_id"] != version or report["model_version_id"] != version
        or digest != metadata["artifact_sha256"] or digest != report["artifact_sha256"]
        or dataset["uci_dataset_id"] != 697 or dataset["sha256"] != report["dataset_sha256"]
        or labels != ["Dropout", "Enrolled", "Graduate"] or labels != report["class_order"]
        or metadata["algorithm"] != "RandomForestClassifier"
        or metadata["algorithm"] != report["selected_model"]
        or report["random_seed"] != split["random_seed"]
        or report["split_proportions"] != split["proportions"]
        or sizes != {name: part["records"] for name, part in split["partitions"].items()}
    ):
        raise PerformanceUnavailable("Unexpected evaluation provenance.")

    saved = metadata["evaluation_metrics"]
    candidates = {
        name: _metrics(report["validation_candidates"][name],
                       saved["validation_candidates"][name], labels, sizes["validation"])
        for name in ("logistic_regression", "random_forest")
    }
    test = _metrics(report["final_test_selected_model"], saved["final_test_selected_model"],
                    labels, sizes["test"])
    weaknesses = []
    recalls = {label: test["per_class"][label]["recall"] for label in labels}
    if None not in recalls.values():
        weakest = min(recalls, key=recalls.get)
        if list(recalls.values()).count(recalls[weakest]) == 1:
            weaknesses.append(f"{weakest} has the lowest held-out recall. Aggregate scores hide this weakness.")
    forest = candidates["random_forest"]["per_class"]["Dropout"]["recall"]
    baseline = candidates["logistic_regression"]["per_class"]["Dropout"]["recall"]
    if forest is not None and baseline is not None and forest < baseline:
        weaknesses.append("Random Forest had lower validation Dropout recall than Logistic Regression.")
    weaknesses.append("Subgroup fairness and probability calibration were not evaluated.")
    return {
        "model_name": version.rsplit("-v", 1)[0],
        "model_version_id": version,
        "algorithm": metadata["algorithm"],
        "artifact_sha256": digest,
        "dataset": {
            "name": "Predict Students' Dropout and Academic Success",
            "source": dataset["source"], "records": dataset["records"],
            "uci_dataset_id": dataset["uci_dataset_id"], "sha256": dataset["sha256"],
        },
        "evaluation_generated_at": report.get("generated_at"),
        "methodology": {
            "split_method": split["method"], "random_seed": split["random_seed"],
            "split_sizes": sizes, "split_proportions": split["proportions"],
            "selection_rule": report["selection_rule"],
            "final_fit_partitions": ["train", "validation"],
        },
        "training": {"metrics": None, "unavailable_reason": "Training scores were not recorded."},
        "validation": {
            "baseline": "logistic_regression", "selected": "random_forest",
            "candidates": candidates,
        },
        "held_out_test": {
            "selected": "random_forest", "metrics": test,
            "baseline_metrics": None,
            "unavailable_reason": "Only the selected model was evaluated on the held-out test set.",
        },
        "performance_weaknesses": weaknesses,
        "limitations": metadata["known_limitations"],
        "intended_use": metadata["intended_use"],
    }
