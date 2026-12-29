"""Create the deterministic UCI 697 SHAP companion for a new model directory."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import tempfile

import joblib
import pandas as pd

from src.ml.explain import DEFAULT_BACKGROUND_SIZE, _sha256_file
from src.ml.predictor import ModelUnavailableError, validate_model_metadata
from src.ml.publish import PublishingError, VERSION_PATTERN, _read_metadata, _resolve_artifact
from src.ml.train import (
    DEFAULT_DATASET_PATH, DEFAULT_MODEL_VERSION, DEFAULT_OUTPUT_DIR, FEATURE_COLUMNS,
    RANDOM_SEED, TrainingError, _load_local_dataset, stratified_split,
)


def generate_background(metadata_path: Path, dataset_path: Path = DEFAULT_DATASET_PATH) -> dict:
    """Rebuild the fitting cohort and install a new companion without registering a model."""
    path = metadata_path.resolve()
    directory = path.parent
    destination = directory / "explainability"
    if directory == (DEFAULT_OUTPUT_DIR / DEFAULT_MODEL_VERSION).resolve():
        raise ValueError("The production model directory is protected.")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Refusing to overwrite {destination}")
    metadata = _read_metadata(path)
    model_id = metadata.get("model_version_id")
    if not isinstance(model_id, str) or not VERSION_PATTERN.fullmatch(model_id):
        raise ValueError("Invalid model version.")
    artifact = _resolve_artifact(metadata, path)
    if path.name != "metadata.json" or artifact != directory / "model.joblib":
        raise ValueError("Expected adjacent metadata.json and model.joblib.")
    digest = validate_model_metadata(metadata, model_id)
    if _sha256_file(artifact) != digest:
        raise ValueError("Model checksum mismatch.")
    if metadata.get("algorithm") != "RandomForestClassifier":
        raise ValueError("The current SHAP service requires a RandomForestClassifier.")
    strategy = metadata["split_strategy"]
    if (metadata["random_seed"] != RANDOM_SEED or strategy["random_seed"] != RANDOM_SEED
            or strategy["stratified"] is not True
            or strategy["proportions"] != {"train": 0.70, "validation": 0.15, "test": 0.15}):
        raise ValueError("Expected the seed-42 stratified 70/15/15 split.")
    features, target, source = _load_local_dataset(dataset_path.resolve())
    if (metadata["dataset"]["uci_dataset_id"] != 697
            or source["sha256"] != metadata["dataset"]["sha256"]
            or source["sha256"] != metadata["dataset_fingerprint"]["value"]):
        raise ValueError("UCI dataset fingerprint mismatch.")
    split = stratified_split(features, target, random_state=RANDOM_SEED)
    cohort = pd.concat([split.X_train, split.X_validation], ignore_index=True)
    if len(cohort) != metadata["training_parameters"]["final_fit_rows"]:
        raise ValueError("Fitting cohort size mismatch.")
    sample = cohort.sample(n=DEFAULT_BACKGROUND_SIZE, replace=False, random_state=RANDOM_SEED)
    if list(sample.columns) != list(FEATURE_COLUMNS):
        raise ValueError("Unexpected background feature order.")

    # Stage both files on the same volume. Never open a destination file for writing.
    with tempfile.TemporaryDirectory(dir=directory) as staging:
        folder = Path(staging) / "explainability"
        folder.mkdir()
        background = folder / "background.joblib"
        joblib.dump(sample.reset_index(drop=True), background, protocol=5)
        result = {
            "model_version_id": model_id,
            "model_artifact_sha256": digest,
            "background_sha256": _sha256_file(background),
            "background_id": f"{model_id}-uci697-trainval-seed{RANDOM_SEED}-{len(sample)}-v1",
            "feature_list": list(FEATURE_COLUMNS),
            "sample_count": len(sample),
            "dataset_uci_id": 697,
            "dataset_sha256": source["sha256"],
            "selection_seed": RANDOM_SEED,
            "selected_row_indices": sample.index.tolist(),
            "selection_source": "train plus validation partitions",
            "shap_version": version("shap"),
            "scikit_learn_version": version("scikit-learn"),
        }
        (folder / "background_metadata.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        folder.rename(destination)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATASET_PATH)
    args = parser.parse_args()
    try:
        result = generate_background(args.metadata, args.input)
    except (KeyError, TypeError, ValueError, OSError, ModelUnavailableError,
            TrainingError, PublishingError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
