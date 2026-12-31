# Model evaluation for application v1.0.0

The retained model is `student-outcome-v0.2.0`. The original evaluation and two [reproduction runs](#verified-reproduction-on-2026-12-29) concern the same fitted methodology and held-out records. The [ML report chapter](report.md) summarizes these findings for the team report.

## Run details

| Item | Value |
|---|---|
| Model version | `student-outcome-v0.2.0` |
| Run timestamp (UTC) | 2026-12-19 19:54:39 |
| Dataset | UCI dataset 697, local `data/raw/data.csv` |
| Dataset rows | 4,424 |
| Dataset SHA-256 | `a1b1a6531bbb93a5c7fdf0093b47172776652a4ffb12342fb79655c85b74801b` |
| Random seed | 42 |
| Split | Stratified 70% train / 15% validation / 15% test |
| Runtime | Python 3.13.0, scikit-learn 1.10.0, pandas 3.1.2, NumPy 2.5.5, joblib 1.6.0 |
| Selected model | `RandomForestClassifier` |
| Evaluation report generated (UTC) | 2026-12-19 20:37:10 |

UCI's *Predict Students' Dropout and Academic Success* dataset contains 4,424 higher-education records, 36 source predictors and the three-class `Target`. The checked-in local CSV passed loader validation with no missing values and no duplicate source rows. The target distribution was Dropout 1,421, Enrolled 794 and Graduate 2,209.

The local CSV passed the repository dataset validator: no missing cells or duplicate rows were found. The selected model used the documented end-of-first-semester allowlist, excluding the target, identifiers, gender, nationality, marital status, age at enrollment, and second-semester fields.

## Validation comparison

Candidate selection used validation macro-F1, with Dropout recall as the first tie-breaker. The Logistic Regression baseline wins only if both metrics tie. The test partition was not used to choose the model or its parameters.

| Candidate | Macro-F1 | Dropout recall | Enrolled recall | Graduate recall |
|---|---:|---:|---:|---:|
| Logistic Regression | 0.6575 | 0.7277 | 0.3277 | 0.8976 |
| Random Forest | **0.6666** | 0.7089 | 0.4034 | 0.8705 |

Full validation metrics and measured times:

| Candidate | Accuracy | Macro-F1 | Weighted F1 | Train time (s) | Validation prediction time (s) |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.7410 | 0.6575 | 0.7270 | 0.3241 | 0.0139 |
| Random Forest | 0.7349 | 0.6666 | 0.7282 | 1.9200 | 0.0812 |

Validation per-class precision, recall and F1:

| Candidate | Class | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| Logistic Regression | Dropout | 0.7561 | **0.7277** | 0.7416 |
| Logistic Regression | Enrolled | 0.4937 | 0.3277 | 0.3939 |
| Logistic Regression | Graduate | 0.7842 | 0.8976 | 0.8371 |
| Random Forest | Dropout | 0.7475 | 0.7089 | 0.7277 |
| Random Forest | Enrolled | 0.4848 | 0.4034 | 0.4404 |
| Random Forest | Graduate | 0.7961 | 0.8705 | 0.8317 |

Random Forest was selected by its higher validation macro-F1. It had lower Dropout recall than Logistic Regression, so the selection reflects the documented macro-F1 priority and does not imply that every class improved.

## Final held-out test evaluation

After selection, Random Forest was refit on the combined training and validation partitions (3,760 rows), then evaluated once on the held-out test partition (664 rows).

| Metric | Result |
|---|---:|
| Accuracy | 0.7560 |
| Macro-F1 | 0.6807 |
| Weighted F1 | 0.7486 |
| Dropout recall | 0.7664 |
| Enrolled recall | 0.3782 |
| Graduate recall | 0.8852 |
| Test prediction time | 0.0863 seconds total (0.000130 seconds per row) |

Final test per-class precision, recall and F1:

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Dropout | 0.7810 | **0.7664** | 0.7736 | 214 |
| Enrolled | 0.4639 | 0.3782 | 0.4167 | 119 |
| Graduate | 0.8207 | 0.8852 | 0.8517 | 331 |

Confusion matrix rows are actual outcomes and columns are predicted outcomes, ordered Dropout, Enrolled, Graduate:

| Actual \\ Predicted | Dropout | Enrolled | Graduate |
|---|---:|---:|---:|
| Dropout | 164 | 29 | 21 |
| Enrolled | 31 | 45 | 43 |
| Graduate | 15 | 23 | 293 |

Enrolled recall remains comparatively low (45 of 119 Enrolled test examples correctly identified). This limitation should be visible in any discussion of the model; an estimate must not be treated as a student's automatic status or decision.

## Experimental setup

- `Target` classes and metric/matrix order: Dropout, Enrolled, Graduate.
- Split: `train_test_split` twice with stratification by Target, random seed 42. The run contained 3,096 training rows, 664 validation rows and 664 test rows.
- The two validation candidate pipelines were independently fitted on the training rows only. Preprocessing imputers, scaling and category encoders were fit inside each pipeline, preventing validation leakage.
- Following validation selection, the published Random Forest pipeline (fit on 3,760 train plus validation rows) was evaluated against the held-out 664-row test partition. No test score influenced selection.
- Features follow [the ML preprocessing design](ml_documentation.md): 12 numeric, 7 categorical and 7 binary predictors available at the proposed end-of-first-semester landmark. Gender, nationality, marital status, age at enrollment, second-semester fields, identifiers, and target-derived outcome fields were excluded.
- Numeric values use median imputation and standard scaling; categorical values use most-frequent imputation and one-hot encoding with unseen-category ignoring; binary indicators use most-frequent imputation.

Candidate parameters:

| Model | Parameters |
|---|---|
| Logistic Regression | `solver=lbfgs`, `C=1.0`, `max_iter=2000`, `random_state=42` |
| Random Forest | `n_estimators=300`, `max_features=sqrt`, `min_samples_leaf=2`, `class_weight=balanced_subsample`, `random_state=42`, `n_jobs=1` |

The validation training and prediction times are measurements from this execution environment, not service latency guarantees. The test prediction timing measures only `predict()` on this run. The installed scikit-learn version emitted a deprecation warning for the existing explicit Logistic Regression `C=1.0` parameter; metrics were produced successfully.

## Limitations and potential sources of bias

**Which records support these scores?** The evaluation uses 664 held-out records. The 664 validation records are a different partition and were included in the 3,760-row final fit. The demonstration can load all 4,424 records, so some displayed predictions concern records used during development. Dashboard outcome and risk distributions do not establish independent performance. Neither the repeated runs nor SHAP checks add a new test cohort. Performance on future cohorts and at other institutions remains unverified.

The test set contains only 119 Enrolled cases, and recall for that class was 0.3782. Class imbalance and classification errors make a single aggregate score insufficient. The source records are historical and drawn from a specific higher-education context; program, policy and cohort shifts may change performance. Sensitive attributes are excluded from prediction, but correlated features can act as proxies. This evaluation does not provide a fairness audit by subgroup, prospective validation, probability calibration, or causal evidence about student outcomes or interventions.

Model outputs are decision-support estimates for human review. They are not automatic decisions about student status, eligibility, interventions, or notifications.

## Reproducibility

### Use the retained model

Follow the [isolated installation and registration instructions](../PROJECT_GUIDE.md#ml-release-setup). The repository already contains `models/student-outcome-v0.2.0/`. Serving requires the saved pipeline, adjacent metadata and matched SHAP companions. It requires no training CSV or fitting.

### Optional independent training and evaluation

From the repository root, extract the original semicolon-delimited [UCI 697 dataset](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) to `data/raw/data.csv`. Re-exporting it can change its fingerprint. The commands below use the verification environment from the 2026-12-29 run. For a fresh [release setup](../PROJECT_GUIDE.md#ml-release-setup), change only the interpreter path to `.\.venv-release\Scripts\python.exe`. Each run creates a unique temporary root. The experiment version is separate from the registry and the production directory.

```powershell
$python = ".\data\processed\verify-1c25522\Scripts\python.exe"
$csv = "data/raw/data.csv"
$root = Join-Path $env:TEMP ("se-gp02-" + [guid]::NewGuid().ToString("N"))
$version = "reproduction-fe0c567"
Write-Output $root
if ((Get-FileHash $csv -Algorithm SHA256).Hash -ne "a1b1a6531bbb93a5c7fdf0093b47172776652a4ffb12342fb79655c85b74801b") { throw "Unexpected UCI CSV" }
& $python -c "import json,platform; from src.ml.train import FEATURE_COLUMNS,RANDOM_SEED; m=json.load(open('models/student-outcome-v0.2.0/metadata.json')); assert len(FEATURE_COLUMNS)==26 and list(FEATURE_COLUMNS)==m['feature_list'] and RANDOM_SEED==42; print(platform.platform(),platform.python_version())"
if ($LASTEXITCODE) { throw "Configuration check failed" }
& $python -m src.ml.train --input $csv --output-dir $root --model-version $version
if ($LASTEXITCODE) { throw "Training failed" }
& $python -m src.ml.evaluate --input $csv --model-root $root --model-version $version --output-dir "$root/$version/evaluation"
if ($LASTEXITCODE) { throw "Evaluation failed" }
$env:UCI_REPRO_DIR = "$root\$version"
& $python -m pytest tests/test_train.py tests/test_preprocessing.py tests/test_evaluate.py -q --tb=short
```

Training writes a new pipeline and metadata. Evaluation checks the model and dataset digests, refits the validation candidates and scores the selected artifact on the test split. Compare split counts, class order, confusion matrix and scores against this report. Timestamps and runtime measurements vary. Neither command registers a model. Keep experimental outputs separate from the retained version. Training alone does not create the SHAP companions required for publication. Never copy another version's companions to activate an experiment.

### Verified reproduction on 2026-12-29

The run used `main` at `fe0c567`, Windows 11 build 26300, Python 3.13.0, pandas 3.1.2, NumPy 2.6.0, SciPy 1.18.1, scikit-learn 1.10.0 and joblib 1.6.0. The installed packages matched [the complete constraints](../constraints-win-py313.txt). Training finished at 19:21:17 UTC under `%TEMP%\se-gp02-5100fd7a9c4740b39bb51f5c71bf249c\reproduction-fe0c567`. No publication command ran.

The CSV fingerprint above, ordered 26 features, preprocessing settings, transformed names, candidate parameters, seed 42 and stratified partition counts matched production. Both candidates fitted 3,096 training rows and scored the same 664 validation rows. Random Forest won on validation macro-F1 despite lower accuracy and Dropout recall. Neither tie-breaker was needed. The selected pipeline was fitted afresh on 3,760 rows. Only this winner scored the remaining 664 test rows. Evaluation repeated candidate validation and checked the winner before loading the saved experiment pipeline for test scoring. Both test scores describe the same holdout.

**Published and reproduced scores were exactly equal** before rounding. The comparison used [the published JSON](../models/student-outcome-v0.2.0/evaluation/evaluation_results.json) and the experiment's matching file. Every displayed score has a difference of zero.

| Partition and candidate | Accuracy | Macro-F1 | Weighted F1 | Dropout recall | Enrolled recall | Graduate recall |
|---|---:|---:|---:|---:|---:|---:|
| Validation, Logistic Regression | 0.740964 | 0.657548 | 0.727041 | 0.727700 | 0.327731 | 0.897590 |
| Validation, Random Forest | 0.734940 | 0.666577 | 0.728186 | 0.708920 | 0.403361 | 0.870482 |
| Test, refitted Random Forest | 0.756024 | 0.680665 | 0.748581 | 0.766355 | 0.378151 | 0.885196 |

All 27 confusion-matrix cells matched. Each row below gives predicted counts in Dropout, Enrolled, Graduate order for the indicated actual class.

| Partition and candidate | Actual Dropout | Actual Enrolled | Actual Graduate |
|---|---|---|---|
| Validation, Logistic Regression | 155, 21, 37 | 35, 39, 45 | 15, 19, 298 |
| Validation, Random Forest | 151, 21, 41 | 38, 48, 33 | 13, 30, 289 |
| Test, refitted Random Forest | 164, 29, 21 | 31, 45, 43 | 15, 23, 293 |

**Differences investigated.** The training metadata differed only in path, version, timestamp and NumPy version (2.5.5 originally). Both model files independently hashed to the production SHA-256 below. This establishes byte equality for this run. The evaluation reports differed only in run identifiers, paths, timestamps and elapsed times. For example, validation fit times changed from 0.3241 to 0.2676 seconds for Logistic Regression and 1.9200 to 1.8007 seconds for Random Forest. Timing is measured separately and never enters selection. Scikit-learn warned about the future removal of the Logistic Regression parameter `C`. The approved `C=1.0` and all other parameters were retained.

The [training tests](../tests/test_train.py) trace feature rows and scoring labels through the actual training pipeline on synthetic data and check both tie-breakers. With `UCI_REPRO_DIR` set, they also compare the experiment and release metadata, complete classification reports and matrices, checking each artifact against its own digest. Without that variable only the external comparison skips.

### Independent repeat on 2026-12-29

At 19:25:31 UTC a second fit completed in `%TEMP%\se-gp02-b255b8ba1a244d039ef824ac8d5a04d1\reproduction-fe0c567-repeat`. The commands above were repeated with `$version = "reproduction-fe0c567-repeat"` and a fresh generated root. The environment still matched the constraints. The CSV digest, feature order, split, candidate configurations, selected model, every score and every matrix cell matched the first run and release. The model SHA-256 was again identical. Validation fit times were 0.2564 seconds for Logistic Regression and 1.8100 seconds for Random Forest. No new discrepancies were found.

Additional PowerShell checks used the same shell variables. The two hashes matched and the package comparison returned no differences.

```powershell
Get-FileHash "$env:UCI_REPRO_DIR/model.joblib",models/student-outcome-v0.2.0/model.joblib | Format-List Hash
Compare-Object (Get-Content constraints-win-py313.txt) (& $python -m pip freeze)
```

## Published files

- Artifact: `models/student-outcome-v0.2.0/model.joblib`
- Metadata: `models/student-outcome-v0.2.0/metadata.json`
- Artifact SHA-256: `8e1206e822c759e2fa62d9e6fbba9c038aa964d7a3a61d01e5459d1d7a2f462b`
- Evaluation directory: `models/student-outcome-v0.2.0/evaluation/` (JSON, CSV, classification-report JSON, and SVG visualizations)
- Registry: `model_versions` in the local SQLite application database

The evaluation directory contains a full JSON result, a comparison CSV, validation classification reports and confusion matrices for both candidates, a final test classification report and confusion matrix for the selected model, a class-distribution chart, and a validation metric-comparison chart.

The metadata file contains the full precision metrics, class distributions by split, feature and preprocessing configuration, estimator parameters, dataset fingerprint, library versions, artifact checksum, intended use, and limitations. The model artifact and metadata are local generated files and should be reviewed before any reuse.
