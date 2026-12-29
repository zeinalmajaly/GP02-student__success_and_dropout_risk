"""Training isolation, selection rules and optional UCI release comparison."""

import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from src.ml import evaluate, train


def test_candidates_only_see_train_and_validation_before_final_fit(tmp_path, monkeypatch):
    # Splitting resets indices. Carry a unique row marker in a numeric feature.
    features = pd.DataFrame(1, index=range(120), columns=train.FEATURE_COLUMNS)
    features["GDP"] = range(len(features))
    target = pd.Series(list(train.OUTCOME_ORDER) * 40)
    split = train.stratified_split(features, target, random_state=42)
    training = tuple(split.X_train.GDP)
    validation = tuple(split.X_validation.GDP)
    test = tuple(split.X_test.GDP)
    assert len(set(training + validation + test)) == 120
    assert (len(training), len(validation), len(test)) == (84, 18, 18)

    source = tmp_path / "synthetic.csv"
    source.touch()
    def load_synthetic(path):
        return features, target, {"source": "synthetic", "sha256": hashlib.sha256(b"").hexdigest()}

    monkeypatch.setattr(train, "_load_local_dataset", load_synthetic)
    events = []
    fit, predict = train.Pipeline.fit, train.Pipeline.predict
    score = train._classification_metrics

    def record_fit(self, X, y):
        events.append(("fit", type(self.steps[-1][1]).__name__, tuple(X.GDP)))
        assert list(y) == list(target.iloc[list(X.GDP)])
        return fit(self, X, y)

    def record_predict(self, X):
        events.append(("predict", type(self.steps[-1][1]).__name__, tuple(X.GDP)))
        return predict(self, X)

    def record_score(y, predictions):
        events.append(("score", tuple(y)))
        return score(y, predictions)

    monkeypatch.setattr(train, "_classification_metrics", record_score)
    monkeypatch.setattr(train.Pipeline, "fit", record_fit)
    monkeypatch.setattr(train.Pipeline, "predict", record_predict)
    result = train.train_and_save(dataset_path=source, output_dir=tmp_path, model_version_id="trial")
    scores = result["validation_metrics"]
    winner = max(scores, key=lambda name: (
        scores[name]["macro_f1"], scores[name]["per_class_recall"]["Dropout"],
        name == "logistic_regression",
    ))
    lr, rf = "LogisticRegression", "RandomForestClassifier"
    selected = lr if winner == "logistic_regression" else rf
    assert result["algorithm"] == selected
    assert events == [
        ("fit", lr, training), ("predict", lr, validation),
        ("score", tuple(split.y_validation)),
        ("fit", rf, training), ("predict", rf, validation),
        ("score", tuple(split.y_validation)),
        ("fit", selected, training + validation), ("predict", selected, test),
        ("score", tuple(split.y_test)),
    ]

    # Evaluation refits both candidates but must select before scoring the saved pipeline.
    events.clear()
    choose = evaluate._choose_model
    score = evaluate.calculate_metrics

    def record_selection(validation_results):
        choice = choose(validation_results)
        events.append(("select", choice))
        return choice

    monkeypatch.setattr(evaluate, "_load_local_dataset", load_synthetic)
    monkeypatch.setattr(evaluate, "calculate_metrics", record_score)
    monkeypatch.setattr(evaluate, "_choose_model", record_selection)
    report = evaluate.evaluate_published_model(
        dataset_path=source, model_root=tmp_path, model_version_id="trial",
    )
    assert report["selected_model"] == selected
    assert events == [
        ("fit", lr, training), ("predict", lr, validation),
        ("score", tuple(split.y_validation)),
        ("fit", rf, training), ("predict", rf, validation),
        ("score", tuple(split.y_validation)),
        ("select", winner),
        ("predict", selected, test), ("score", tuple(split.y_test)),
    ]


@pytest.mark.parametrize("forest_f1,forest_recall,winner", [
    (0.71, 0.40, "random_forest"),
    (0.69, 0.90, "logistic_regression"),
    (0.70, 0.81, "random_forest"),
    (0.70, 0.80, "logistic_regression"),
])
def test_validation_selection_priority(forest_f1, forest_recall, winner):
    assert evaluate._choose_model({
        "logistic_regression": {"macro_f1": 0.70, "dropout_recall": 0.80},
        "random_forest": {"macro_f1": forest_f1, "dropout_recall": forest_recall},
    }) == winner


def test_reproduction_matches_release():
    """Set UCI_REPRO_DIR to a completed experiment to verify its actual outputs."""
    if not os.environ.get("UCI_REPRO_DIR"):
        pytest.skip("Set UCI_REPRO_DIR after running the optional UCI experiment")
    experiment = Path(os.environ["UCI_REPRO_DIR"]).resolve()
    release = train.DEFAULT_OUTPUT_DIR / "student-outcome-v0.2.0"
    assert experiment != release.resolve()

    def read(folder, name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    original = read(release, "metadata.json")
    actual = read(experiment, "metadata.json")
    assert actual["model_version_id"] != original["model_version_id"]
    assert actual["random_seed"] == 42
    assert len(actual["feature_list"]) == 26
    for key in ("algorithm", "dataset_fingerprint", "feature_list", "feature_groups",
                "preprocessing_configuration", "preprocessed_feature_names", "split_strategy",
                "training_parameters", "evaluation_metrics"):
        assert actual[key] == original[key], key

    def report(folder, metadata):
        result = read(folder, "evaluation/evaluation_results.json")
        assert result["model_version_id"] == metadata["model_version_id"]
        assert result["dataset_sha256"] == metadata["dataset_fingerprint"]["value"]
        assert result["artifact_sha256"] == metadata["artifact_sha256"] == train._sha256_file(
            folder / "model.joblib"
        )
        for scores in [*result["validation_candidates"].values(), result["final_test_selected_model"]]:
            for key in ("training_time_seconds", "prediction_time_seconds",
                        "prediction_time_seconds_per_sample"):
                scores.pop(key, None)
        for key in ("model_version_id", "generated_at", "output_dir", "artifact_sha256"):
            result.pop(key)
        return result

    assert report(experiment, actual) == report(release, original)
