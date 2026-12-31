# Verification status

## Release audit evidence

These Windows 11 runs used CPython 3.13.0, isolated SQLite databases and both optional reproduction directories. The first two used the earlier pinned dependencies. The usability pass used the release environment with HTTPX2 and its dependencies loaded from a temporary installation. It used AnyIO 4.17.0 in that overlay. The Windows constraints still specify AnyIO 4.16.0. The test environment passed `pip check`. These are development results, with no submission approval implied.

| Code examined | Passed | Failed / skipped / errors | Warnings | Seconds | Statement coverage |
|---|---:|---|---:|---:|---:|
| [d3ad9bd](https://github.com/zeinalmajaly/SE-GP02/commit/d3ad9bd) before dashboard corrections | 269 | 0 / 0 / 0 | 9 | 198.43 | 71% |
| 527d29d with dashboard regressions | 272 | 0 / 0 / 0 | 8 | 239.42 | 74% (2,982 of 4,027) |
| Usability changes based on ea0aff2 | 285 | 0 / 0 / 0 | 0 | 247.38 | 79% (3,214 of 4,080) |

Dashboard statement coverage across all five modules reached 87.2% (1,258 of 1,442), up from 921 of 1,398 (65.9%) at 527d29d. This comparison includes the extracted [workflow](../src/dashboard/workflows.py) and [label](../src/dashboard/labels.py) modules. The [new tests](../tests/test_dashboard_usability.py) cover controls, validation and feedback. [Directory authorization](../tests/test_administration.py) checks both roles and response fields.


Run from the repository root with a fresh private pytest temporary directory. Use the [training procedure](model_evaluation.md) and [SHAP procedure](explainability_design.md) to set UCI_REPRO_DIR and SHAP_REPRO_DIR. The latest command was `python -m pytest tests/test_dashboard_usability.py tests --tb=short -x -q -rs --cov=src --cov-report=term -p no:cacheprovider --basetemp <fresh-private-directory>`. The latest run used HTTPX2 for TestClient, FastAPI lifespan initialization, numeric 422 status and reciprocal alpha for the logistic regression candidate. The dashboard uses Streamlit stretch widths. No warning filters were added. The [dashboard verification](dashboard_verification.md) records the separate browser and non-coverage runs, usability limitations and historical CI gaps.

### Artifact verification

On 31 December 2026 the retained files and the independently trained audit-d3ad9bd copies were compared directly with SHA-256. The source CSV matched the release fingerprint.

| File | SHA-256 |
|---|---|
| data/raw/data.csv | `a1b1a6531bbb93a5c7fdf0093b47172776652a4ffb12342fb79655c85b74801b` |
| model.joblib, both copies | `8e1206e822c759e2fa62d9e6fbba9c038aa964d7a3a61d01e5459d1d7a2f462b` |
| explainability/background.joblib, both copies | `0480a61fbd2ea62b9b7d0cc7f7cb630defe3d75fc5df639a5947465c4eb8d950` |

`tests/test_train.py::test_reproduction_matches_release` verified the evaluation. `tests/test_background.py::test_release_companion_publication_and_all_predicted_classes` and `test_global_export_matches_release` checked the companion and global results. The global export is compared by content, allowing run-specific metadata. Application v1.0.0 retains student-outcome-v0.2.0.

### Additional audit observations

- NFR-03. The pinned local benchmark used three warm-ups and 50 measured requests with zero failures. Median 0.3457 s, p95 0.3608 s and maximum 0.3641 s. The earlier checked-in JSON is a separate run.
- NFR-05. Restarting the local API preserved identical snapshots of three users, three predictions, three reviews, one follow-up, two history entries and 13 audit entries. No machine reboot or crash simulation.
- NFR-08. After further workflow transitions all 16 sampled events had an actor and timestamp. The audit endpoint is read-only. This verifies application behavior, not resistance to direct database edits.
- NFR-15. Import, pagination and account creation worked with 4,424 synthetic records and three accounts. This is functional growth evidence only.
- Diagram checks. A fresh SQLite schema matched the ERD and class field lists. The [diagram index](../uml/README.md) covers all editable UML, C4 and mock-up sources. The design history, representative Advisor evaluation and independent clean-host checks remain open.

## Contribution counts

`git shortlog -sn 527d29d` and the [GitHub commits at that revision](https://github.com/zeinalmajaly/SE-GP02/commits/527d29d) covered 218 commits including merges. GitHub account associations were checked across all three result pages. Counts group author names using the existing team mapping.

| Team member | Git author and GitHub login | Count |
|---|---|---:|
| Ahmed Sabri | Ahmed Sabri → AhmedSabri12 | 49 |
| Zein Al-Majali | Zein Majali (38) and zeinalmajaly (5) → zeinalmajaly, zeinmajali (23) → zeinmajali | 66 |
| Nicole Ansara | Nicole Ansara (15) and nicole2373 (1) → nicole2373 | 16 |
| Randa Taji | Randaaaaa → Randaaaaa | 87 |

The two Zein logins are distinct. The grouping follows the README and needs personal confirmation. The team must confirm the submission SHA and aliases, then repeat the count if the SHA changed. GitHub identity mapping alone does not certify human review or contribution quality.

## v1.0.0 Member 2 release verification

The [report chapter](report.md) summarizes the release evidence for `student-outcome-v0.2.0`. The results below apply to application v1.0.0. Earlier increment counts describe their original test runs, not additional release tests.

**Evidence boundaries.** The automated suite includes synthetic fixtures, real inference and comparisons against prior reproduction outputs. The [manual browser record](v0.4.0_integration_test_report.md#manual-browser-verification) covers the earlier Advisor review workflow. The [version-selection checks](#model-version-consistency) used Streamlit AppTest. Final browser sign-off, accessibility, three-click navigation and demonstration on a separate clean operating system remain pending. See the [traceability matrix](traceability_matrix.md) for the distinction between implementation and verification.

**Final local run after release-finding fixes:** 267 passed, 2 skipped, 8 warnings on 2026-12-30. The skips require separately supplied UCI reproduction and regenerated SHAP export directories. A separate clean-environment run verified dependency installation, sample import, model publication and browser/API workflows.

**GitHub CI:** Automated Tests run 55 completed successfully for commit `af646c0`.

Run on 2026-12-29 on `main` based on `c6f234e` with the predictor fix and regression tests in this working tree. The benchmark ran separately from pytest and coverage collection.

**Final full suite (NFR-16)** — 232 collected, 232 passed, 0 failed, 0 errors, 0 skipped, 8 warnings in 265.42 seconds. Both optional reproduction comparisons ran. Statement coverage was 63% across `src/` (2,476 of 3,902 statements) and 77.1% in `src/ml/` (995 of 1,290). The eight warnings were one Starlette TestClient HTTPX deprecation, two FastAPI startup-event deprecations, two HTTP 422 constant deprecations and three scikit-learn Logistic Regression `C` future warnings from synthetic training. No SQLite resource warnings remained. The approved training parameters were unchanged.

The production model and SHAP companion matched their pre-run SHA-256 digests, respectively `8e1206e822c759e2fa62d9e6fbba9c038aa964d7a3a61d01e5459d1d7a2f462b` and `0480a61fbd2ea62b9b7d0cc7f7cb630defe3d75fc5df639a5947465c4eb8d950`.

### NFR-03 warmed prediction API

**Passed on the local demonstration setup.** Every timed request returned HTTP 201 and completed within five seconds. The pass criterion uses the slowest request and requires zero failures. [Raw timings in execution order](v1.0.0_prediction_benchmark.json) are in seconds.

| Measurement | Result |
|---|---:|
| Warm-up requests excluded | 3 |
| Timed requests | 50 |
| Minimum | 0.383749 s |
| Median | 0.411223 s |
| 95th percentile | 0.485044 s |
| Maximum | 0.526671 s |
| Failed requests | 0 |
| Requests over 5 seconds | 0 |

These are the final measurements after correcting SQLite connection lifetime. The earlier run also passed all 50 requests (median 0.368884 s, maximum 0.501955 s). The runs were assessed separately.

[`benchmark_prediction.py`](../src/scripts/benchmark_prediction.py) verifies the CSV fingerprint, imports all 4,424 UCI records with synthetic identities into a fresh temporary SQLite database and registers the retained `student-outcome-v0.2.0` pipeline there. It launches one Uvicorn server on an ephemeral loopback port, signs in as a temporary Advisor and samples 53 distinct student IDs without replacement from sorted IDs using seed 42. Startup, model loading, login and the first three complete predictions are excluded.

One Requests session sends sequential `POST /students/{student_id}/predictions` requests. Each `perf_counter` interval runs from immediately before the HTTP request through receipt of the full serialized body. It includes token authentication, SQLite student and registry lookup, feature validation, fitted preprocessing, model inference, probability validation, predicted-class Tree SHAP, probability reconstruction at absolute tolerance 1e-5, prediction and audit persistence, commit, history readback, API serialization and loopback transport.

Outside each interval the client validates the response ID, class probability, version and 26 source factors. A separate SQLite connection verifies the committed prediction and matching factors. The median averages sorted observations 25 and 26. The nearest-rank 95th percentile is observation 48. The evidence applies to warmed single-client local requests. Concurrent load, remote networks and browser rendering were outside this measurement.

### NFR-17 clean environment

Windows 11 Home x64 build 10.0.26300, Intel Core i5-10210U at 1.60 GHz (4 cores, 8 logical processors), 8,415,133,696 bytes of OS-visible RAM. CPython 3.13.0 x64, pip 24.2 and SQLite 3.45.3. The fresh virtual environment excluded system site packages. Installation from the two requirements files with [Windows constraints](../constraints-win-py313.txt) succeeded after allowing package-index access. `pip check` found no broken requirements and `pip freeze` matched all 60 entries.

| Software | Tested versions |
|---|---|
| HTTP and API | FastAPI 0.170.3, Starlette 1.11.2, Uvicorn 0.58.0, Requests 2.34.2, HTTPX 0.29.0 |
| ML | pandas 3.1.2, NumPy 2.6.0, SciPy 1.18.1, scikit-learn 1.10.0, joblib 1.6.0, SHAP 0.54.1 |
| Tests | pytest 9.2.0, pytest-cov 7.1.0, coverage 7.18.1 |

**Verified in a fresh Python environment on the existing Windows host.** A separate clean OS image was not tested. The original [UCI CSV](model_evaluation.md#optional-independent-training-and-evaluation) and the previously verified temporary reproduction outputs were available locally. No production training command ran. The full suite fitted temporary synthetic models and compared the existing independent UCI and global SHAP exports with the release.

Run from the repository root in PowerShell. Use a new environment directory and supply the existing [training](model_evaluation.md#optional-independent-training-and-evaluation) and [SHAP](explainability_design.md#34-verify-in-an-isolated-registry) reproduction directories for the optional comparisons. This run used the temporary version `reproduction-fe0c567-repeat` with its `global-check` subdirectory. Without these inputs the external comparisons skip.

```powershell
python -m venv data/processed/v1-clean-c6f234e
$python = ".\data\processed\v1-clean-c6f234e\Scripts\python.exe"
& $python -m pip install --disable-pip-version-check --retries 1 -r requirements-dev.txt -c constraints-win-py313.txt
& $python -m pip check
Compare-Object (Get-Content constraints-win-py313.txt) (& $python -m pip freeze)
& $python -m src.scripts.benchmark_prediction
$env:UCI_REPRO_DIR = "$env:TEMP\se-gp02-b255b8ba1a244d039ef824ac8d5a04d1\reproduction-fe0c567-repeat"
$env:SHAP_REPRO_DIR = "$env:UCI_REPRO_DIR/global-check"
$env:COVERAGE_FILE = Join-Path $env:TEMP ("se-gp02-coverage-" + [guid]::NewGuid().ToString("N"))
& $python -m pytest tests -q -ra --cov=src --cov-report=term --tb=short
```

### Regression coverage and defect record

Statement coverage includes all of `src/`. The HTTP benchmark runs separately to avoid instrumentation overhead, so its script contributes 103 unexecuted statements to the pytest report. The UCI and global comparisons read previously generated outputs. Their percentages do not include the earlier offline reproduction commands.

| Module under `src/ml/` | Statements | Missed | Coverage |
|---|---:|---:|---:|
| `background.py` | 65 | 15 | 77% |
| `data_source.py` | 34 | 24 | 29% |
| `evaluate.py` | 227 | 29 | 87% |
| `explain.py` | 181 | 44 | 76% |
| `global_importance.py` | 189 | 88 | 53% |
| `performance.py` | 71 | 2 | 97% |
| `predictor.py` | 102 | 15 | 85% |
| `preprocessing.py` | 114 | 16 | 86% |
| `publish.py` | 136 | 30 | 78% |
| `risk.py` | 24 | 1 | 96% |
| `train.py` | 147 | 31 | 79% |
| **ML total** | **1,290** | **295** | **77.1%** |

The main ML coverage gaps are live data retrieval and the offline global export path. The benchmark used the fingerprinted local CSV. A separate temporary-database smoke check also ran the publication CLI entry point and loaded the registered model through `global_importance._load_versioned_model()`, confirming its digest and 26 input columns.

The initial coverage run passed 230 tests with 0 failures, 0 skips and 367 pytest warnings in 145.76 s. Repeated SQLite resource warnings exposed connections left open after transaction exit. In Python, the SQLite connection context manager commits or rolls back without closing the connection. The new `connection_scope()` closes owned handles after either outcome. The registry, publication CLI, global importance lookup, database initialization and affected tests now use that scope. Two regression cases verify closure and transaction results. Callers still own connections passed directly to `publish_model()`.

The next run passed 232 tests with 0 failures, 0 skips and 9 warnings in 159.51 s. The remaining SQLite resource warning prompted an explicit close on the independent raw connection in `tests/test_final_backend.py::test_clean_database_initializes_complete_schema_and_foreign_keys`. Its schema and foreign-key assertions are unchanged.

| Responsibility | Automated evidence |
|---|---|
| Dataset, allowlist and preprocessing | `tests/test_load_dataset.py` and `tests/test_preprocessing.py` check CSV validation, synthetic identities, leakage exclusions, numeric and binary constraints, imputation, unknown categories and stratification. |
| Training, selection and held-out isolation | `tests/test_train.py` traces candidate fitting, validation-only selection, tie-breakers and final test access with temporary synthetic pipelines. `tests/test_evaluate.py` covers metric and report generation. The optional UCI comparison verifies both validation reports and held-out results. |
| Publishing, immutability and checksums | `tests/test_publish.py` exercises compatibility, missing or invalid companions, rollback and rejection of existing versions. `tests/test_predictor.py` checks rejection of a changed artifact before deserialization. |
| Prediction outputs | `tests/test_predictor.py` checks real inference, partial and fully missing features, malformed vectors and reordered class labels. `tests/test_api.py` checks persistence and failure handling. |
| SHAP | `tests/test_background.py` and `tests/test_explainability.py` check deterministic sampling, selected-class reconstruction, mapping to original features, publication and the regenerated global ranking. |
| Integrity and risk | `tests/test_workflow.py` and `tests/test_administration.py` cover original predictions, reviews, follow-ups, outcome-based risk, missing predictions and cohort reporting. |
| Version and performance | `tests/test_performance.py`, `tests/test_api.py` and `tests/test_dashboard_frontend.py` check verified summaries, historical evidence, version switching and explicit unavailable states. See [model version consistency](#model-version-consistency). |

**Defect found and fixed.** Before the fix, the new checksum and malformed-vector selection in `tests/test_predictor.py` had 5 passes and 2 failures (3 deselected). `predict_with_model()` converted a Boolean and a numeric string to floats before validation, allowing both malformed vectors to reach SHAP. It now checks for real numeric values and excludes Booleans before conversion. Regression cases also cover NaN, invalid sums, incorrect lengths, out-of-range values and shuffled class order. All 11 predictor tests passed on rerun.

## Model version consistency

With the UCI and SHAP reproduction directories configured, `python -m pytest tests -q --disable-warnings --tb=short` passed 222 tests with 8 warnings in 135.26 seconds. After adding the generation timestamp to the history table, `python -m pytest tests/test_dashboard_frontend.py -q --disable-warnings --tb=short` passed 27 tests with 3 warnings.

The following checks cover FR-09, FR-16, FR-18–21, FR-27–28, FR-30 and NFR-12 on the 2026-12-29 working tree based on `72cc8f4`.

| Test | Evidence |
|---|---|
| `tests/test_api.py::test_model_switch_preserves_historical_reports_and_explanation` | The temporary registry switches between two version IDs with identical model bytes and distinct report metadata. Both roles receive the requested version. Missing and cross-version artifacts return 503. Historical explanations, predictions and cohort rows retain their saved ID. |
| `tests/test_dashboard_frontend.py::test_model_information_pins_the_selected_version` | Streamlit AppTest exercises the active view and a historical selection with simulated API responses. Missing historical scores and importance show unavailable. The Dashboard requests the active version. |
| `tests/test_dashboard_frontend.py::test_model_client_rejects_fallback_to_another_version` | Metadata, performance and global importance responses with unexpected IDs are rejected. |
| `tests/test_administration.py::test_tied_predictions_use_same_version_for_history_and_risk` | Two predictions share a timestamp. History and cohort reporting both select the later insertion. |
| `tests/test_administration.py::test_risk_uses_original_label_and_validates_complete_vector` | Dropout maps to High, Enrolled to Medium, Graduate to Low and absent predictions to Not assessed. |
| `tests/test_administration.py::test_latest_model_risk_ignores_reviews_and_excludes_unassessed` | Override and dismissal leave original records and model-based risk intact. Students without estimates count separately. |
| `tests/test_workflow.py::test_follow_up_actions_preserve_prediction_class_probabilities_and_version` | Creating and updating a follow-up preserves the prediction snapshot and cohort report items, including risk. |

For frontend and backend review, compare the [API contract](../src/README.md#model-information-contract-for-the-api-and-dashboard) with the running service. Load an older prediction in the Student Prediction view, then open Model Limitations and select its version. Check that the label, limitations, metrics and importance refer to the chosen version. Return to Dashboard and check the active version. Browser review remains separate from the automated checks.

## Member 2 release compatibility checks, 2026-12-29

On `main` with changes based on `1c25522`, a new Windows x64 CPython 3.13.0 virtual environment installed `requirements-dev.txt` including the runtime requirements. `python -m pip check` found no broken dependencies. The [60 resolved packages](../constraints-win-py313.txt) include pandas 3.1.2, NumPy 2.6.0, SciPy 1.18.1, scikit-learn 1.10.0, joblib 1.6.0, SHAP 0.54.1 and pytest 9.2.0. A local pip dry run verified the constraints against both requirement files. See [release setup](../PROJECT_GUIDE.md#ml-release-setup).

`python -m pytest tests -q --disable-warnings --tb=short` completed with **201 passed, 0 failed, 5 warnings in 111.53 seconds**. The suite includes synthetic fitted fixtures. The production model and SHAP background retained their original checksums.

- FR-10 and FR-13 — `tests/test_predictor.py` rejects an all-null allowlist even with an extra identity field and exercises real inference and explanation with one observed value.
- FR-12, FR-20 and NFR-12 — `tests/test_publish.py` covers existing-directory rejection, incompatible metadata, corrupt models, unavailable or mismatched companions, SHAP failure, preservation of the current selection and SQL rollback. A separate CLI check registered the retained version in a temporary database, rejected duplicate publication and confirmed the same active version.
- NFR-16 and NFR-17 — this run verifies the dependency set and automated suite on Windows. It did not retrain the UCI model or measure API latency.

## v0.5.0 ML reporting

**Full suite on 2026-12-28 — 177 passed, 0 failed, 4 warnings in 101.44 seconds.** This includes the 38 focused tests. The warnings concern FastAPI startup events and the deprecated HTTP 422 constant.

Run locally on main with Python 3.13.0. Tests use synthetic students in temporary SQLite databases and copies of the evaluation files for malformed-input cases. The published model is read only.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_administration.py tests/test_performance.py --tb=short --disable-warnings
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

The first focused run had 35 passes and 3 failures. The loader accepted a validation accuracy copied into the test partition, incorrect Dropout support and incorrect Dropout precision. `src/ml/performance.py::_metrics` now checks the saved scores against the classification report and matrix for that same partition. Matrix arithmetic only checks consistency. Missing scores stay null when neither saved representation supplies a value. The focused rerun passed all 38 cases with 2 warnings in 11.45 seconds.

| Design and requirements | Automated evidence | Result |
|---|---|---|
| R1 · FR-09, FR-14, FR-15, NFR-04 | [Administration tests](../tests/test_administration.py) · `test_risk_endpoints_and_invalid_values_by_label`, `test_vector_sum_tolerance_is_inclusive`, `test_probability_sum_just_outside_tolerance`, `test_risk_uses_original_label_and_validates_complete_vector` | Passed for all groups, ties, missing records, invalid inputs, 0 and 1, inclusive vector sums 0.999 and 1.001 and adjacent out-of-range floats. |
| R2 · FR-18, FR-19, FR-22, FR-23, NFR-05, NFR-10 | [Administration tests](../tests/test_administration.py) · `test_review_follow_up_and_reports_preserve_every_prediction`, `test_latest_model_risk_ignores_reviews_and_excludes_unassessed` | Passed. Full prediction rows were identical after overrides, dismissals, linked follow-up creation and updates, report reads and CSV exports. |
| R3 · FR-09, FR-27, FR-28, NFR-06 | [Administration tests](../tests/test_administration.py) · `test_individual_and_aggregate_risk_match_with_out_of_order_history`, `test_corrupt_latest_vector_does_not_restore_old_group` | Passed for label-based Dropout probability, latest timestamps, one row per student, no fallback to an older group, individual versus aggregate counts and empty filters. |
| R4 · FR-11, FR-12, FR-16, FR-30, NFR-12 | [Performance tests](../tests/test_performance.py) · `test_saved_summary_keeps_validation_and_test_separate`, `test_summary_labels_dimensions_and_split_identity`, `test_reject_inconsistent_partition_metrics`, `test_unavailable_optional_scores_never_use_validation` | Passed for versioned evidence, labeled 3×3 matrices, both validation candidates, held-out Random Forest results, unavailable values and rejection of inconsistent evidence. |

The [current risk rule](v0.5.0_ml_reporting_design.md#1-risk-policy-and-approval) maps Dropout to High, Enrolled to Medium and Graduate to Low. There are no approved numeric risk thresholds to exercise. The tested probability bounds and sum tolerance validate inputs only. These backend tests do not establish dashboard presentation or manual demo acceptance.

## Automated tests

Install the development and test dependencies in the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Run the tracked test suite (the local `models/` directory may be unavailable in a checkout):

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

**Earlier v0.4.0 full-suite run** — 102 passed on 2026-12-28. The clean-worktree suite includes the migration and concurrency coverage added by Member 4. Four dependency/framework deprecation warnings were reported and no tests failed.

**Focused explainability run:** 8 passed on 2026-12-25 (`tests/test_explainability.py`). Synthetic fixtures cover individual and global contribution behavior, exact tree-path additivity with `5e-5` absolute tolerance, multiclass outputs, schema mapping, model consistency, errors and deterministic repetition. The real published model and matching background are also exercised by the predictor/API integration tests.

**Focused API/dashboard run:** 25 passed on 2026-12-25 (`tests/test_api.py tests/test_dashboard_frontend.py`), including a real-model prediction through the API, persisted history retrieval, role denial, model error handling, and the dashboard's authenticated history request.

**Focused v0.4.0 workflow run:** 19 passed on 2026-12-25 (`tests/test_workflow.py`). Coverage includes follow-up creation and updates leaving original prediction fields unchanged; optional prediction linkage; append-only follow-up history; valid/invalid transitions; closed-action protection; Advisor/Administrator permissions; Accept/Override/Dismiss outcomes; original prediction snapshot preservation; invalid actions and outcomes; required override/dismissal reasons; duplicate-review rejection preserving the first review; review-to-prediction linkage; database immutability triggers; audit events; and a synthetic dashboard-client-to-backend flow.

**Focused backend/dashboard run:** 40 passed on 2026-12-28 (`tests/test_workflow.py tests/test_dashboard_frontend.py`). The run covers the cross-layer accept/override/dismiss and follow-up workflow, original prediction snapshots, legacy decision migration, and concurrent review attempts. Other client tests cover authenticated route payloads; component tests confirm original and human-reviewed outcomes render under separate labels.

**Member 4 v0.4.0 integration report:** [v0.4.0 integration test report](v0.4.0_integration_test_report.md) records the acceptance areas, test command, exact evidence, migration/concurrency checks, and manual browser verification. The focused backend/dashboard run was rerun on 2026-12-28 with 40 passed.

The suite includes:

- `tests/test_api.py`: login validation, authentication, Advisor/Administrator permissions, logout, student search by ID and name, combined course/outcome filters, pagination, profile lookup, outcome summary, real-model prediction persistence (blocked when local model metadata is unavailable), prediction history retrieval, invalid/unavailable-model handling, and explanation retrieval by prediction ID.
- `tests/test_security.py`: password hashes verify the original password and reject an incorrect password.
- `tests/test_load_dataset.py`: dataset validation, synthetic identities, repeat imports, and database import behavior.
- `tests/test_dashboard_frontend.py`: authenticated frontend API calls for prediction reviews and follow-ups, saved prediction history, separate original/human review rendering, and outcome chart data.
- `tests/test_preprocessing.py`: target/feature selection, leakage exclusions, missing-value preprocessing, unknown categories, invalid input, and deterministic stratified splits.
- `tests/test_evaluate.py`: fixed-order metric calculation, Dropout recall, validation reports, and machine-readable/SVG output generation.
- `tests/test_publish.py`: registry publishing, missing artifact, invalid/incomplete metadata, duplicate version rejection, and transaction rollback using temporary SQLite databases and synthetic artifact files.
- `tests/test_explainability.py`: synthetic student fixture tests for SHAP adapter contract, original-feature mapping, signed/ranked individual factors, same-model prediction consistency, multiclass global importance, exports, errors, additivity and reproducibility.

**Focused ML test run:** 10 passed on 2026-12-19 (`tests/test_preprocessing.py tests/test_evaluate.py`).

**Publishing test run:** 9 passed on 2026-12-19 (`python -m pytest -q tests/test_publish.py`).

API tests use a fresh temporary SQLite database per test and do not modify the local demo database.

## Backend manual checks

The following checks were previously performed in FastAPI's interactive page at `/docs`:

| Check | Observed result |
|---|---|
| Advisor signs in | Successful response |
| Advisor-only endpoint with Advisor account | Successful response |
| Administrator-only endpoint with Advisor account | 403 Forbidden |
| Authenticated student list before dataset load | 200 OK with an empty list |
| Sign-out | 204 No Content |
| Reuse the signed-out token at `/auth/me` | 401 Unauthorized |

These manual checks are separate from the automated tests above.
These manual checks were followed by automated unit, API and integration tests.
## Automated Testing – v0.1.0

Automated tests were added to verify authentication, role-based
access, student retrieval, filtering and the integration between
the API and database.

### Testing environment

- Python 3.11.18
- Pytest and pytest-cov
- FastAPI TestClient
- SQLite temporary database
- GitHub Actions (Ubuntu)

A temporary database was used for each API test to prevent
changes to the application's original data.

### Test cases added

| Test file | Description | Tests |
|---|---|---:|
| test_auth.py | Password hashing and verification | 6 |
| test_permissions.py | Advisor and Administrator permissions | 6 |
| test_students.py | Search, filtering, pagination and profiles | 11 |
| test_integration.py | Login, student retrieval, dashboard and logout | 5 |
| Total | | 28 |

### Test execution results

The complete test suite was executed through GitHub Actions,
including the existing dataset and frontend tests.

| Metric | Result |
|---|---:|
| Total tests | 48 |
| Passed | 48 |
| Failed | 0 |
| Pass rate | 100% |
| Code coverage | 83% |
| Execution time | 6.53 seconds |
| Warnings | 4 |

### Code coverage

| Module | Coverage |
|---|---:|
| API | 98% |
| Authentication | 88% |
| Database | 100% |
| Dashboard API client | 83% |
| Dashboard components | 67% |
| Dataset loader | 87% |
| User creation script | 0% |

### Integration testing

The integration test verified that an Advisor could log in,
retrieve student records, search for a student, view the
student profile, retrieve dashboard statistics and log out.

The test also confirmed that the authentication token was
rejected after logout.

### Issues encountered

The first GitHub Actions run failed because requirements-dev.txt
was located inside the tests folder. Moving the file to the
project root resolved the issue.

Four deprecation warnings were reported during testing.
They did not affect the test results.

### Remaining improvements

- Add automated tests for the user creation script.
- Increase dashboard component coverage.
- Verify the full Streamlit interface against the running API.
- Review deprecated FastAPI and Starlette features.

### Testing evidence

- GitHub Actions workflow: Automated Tests
- Successful run: #2
- Commit: 67b9d4b
- Branch: test/integration-validation-v01
