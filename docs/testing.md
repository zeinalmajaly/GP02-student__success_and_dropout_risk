# Verification status

## Automated tests

Install the development and test dependencies in the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Run the tracked test suite (the local `models/` directory may be unavailable in a checkout):

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

**Latest full-suite run:** 97 passed, 2 failed on 2026-12-25. Both failures are the real-model integration tests `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result` and `tests/test_predictor.py::test_registered_project_artifact_returns_real_model_probabilities`; both are blocked because the pre-existing `models/student-outcome-v0.2.0/metadata.json` is inaccessible in this checkout. No integrity-related failures occurred. Three dependency/framework deprecation warnings were reported.

**Focused explainability run:** 8 passed on 2026-12-25 (`tests/test_explainability.py`). Synthetic fixtures cover individual and global contribution behavior, exact tree-path additivity with `5e-5` absolute tolerance, multiclass outputs, schema mapping, model consistency, errors and deterministic repetition. The real published model and matching background are also exercised by the predictor/API integration tests.

**Focused API/dashboard run:** 25 passed on 2026-12-25 (`tests/test_api.py tests/test_dashboard_frontend.py`), including a real-model prediction through the API, persisted history retrieval, role denial, model error handling, and the dashboard's authenticated history request.

**Focused v0.4.0 workflow run:** 19 passed on 2026-12-25 (`tests/test_workflow.py`). Coverage includes follow-up creation and updates leaving original prediction fields unchanged; optional prediction linkage; append-only follow-up history; valid/invalid transitions; closed-action protection; Advisor/Administrator permissions; Accept/Override/Dismiss outcomes; original prediction snapshot preservation; invalid actions and outcomes; required override/dismissal reasons; duplicate-review rejection preserving the first review; review-to-prediction linkage; database immutability triggers; audit events; and a synthetic dashboard-client-to-backend flow.

**Focused backend/dashboard run:** 37 passed on 2026-12-25 (`tests/test_workflow.py tests/test_dashboard_frontend.py`). A synthetic cross-layer test drives the dashboard API client against the FastAPI test backend through accept, override, dismissal, follow-up create/update/history and verifies every original prediction snapshot. Other client tests cover authenticated route payloads; component tests confirm original and human-reviewed outcomes render under separate labels.

**Member 4 v0.4.0 integration report:** [v0.4.0 integration test report](v0.4.0_integration_test_report.md) records the acceptance areas, test command, exact evidence, and current limitations. The focused backend/dashboard run was rerun on 2026-12-28 with 38 passed.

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
