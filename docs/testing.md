# Verification status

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

On `main` with changes based on `1c25522`, a new Windows x64 CPython 3.13.0 virtual environment installed `requirements-dev.txt` including the runtime requirements. `python -m pip check` found no broken dependencies. The [60 resolved packages](../constraints-win-py313.txt) include pandas 3.1.2, NumPy 2.6.0, SciPy 1.18.1, scikit-learn 1.10.0, joblib 1.6.0, SHAP 0.54.1 and pytest 9.2.0. A local pip dry run verified the constraints against both requirement files. See [release setup](../README.md#ml-release-setup).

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
