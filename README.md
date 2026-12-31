# SE-GP02: AI Student Success and Dropout-Risk Support System

[Dashboard user guide for Advisors and Administrators](docs/user_guide.md)

For a new dashboard database, follow the [full UCI import instructions](docs/release_checklist.md#clean-windows-demo). The unfiltered dashboard should show 4,424 students.

## ML release setup

**Application v1.0.0 uses model `student-outcome-v0.2.0`.** Read the [Member 2 report chapter](docs/report.md) or [four-page PDF contribution](docs/member2_ml_v1.0.0.pdf), [model limitations](docs/v0.5.0_model_limitations.md) and [final ML test evidence](docs/testing.md#v100-member-2-release-verification). The 664-row held-out evaluation is separate from dashboard cohort counts. The demonstration can include training records.

Use a fresh Windows x64 PowerShell environment from the repository root. The [tested constraints](constraints-win-py313.txt) record the runtime and test packages resolved for CPython 3.13.0. The development requirements include the runtime requirements.

```powershell
py -3.13 -m venv .venv-release
$python = ".\.venv-release\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt -c constraints-win-py313.txt
& $python -m pip check
& $python -m pytest tests -q
```

For a **new application database**, set the same `APP_DB_PATH` used by the API and register the trusted, retained Random Forest once. Skip this step if already registered. This command writes to SQLite after checking inference and SHAP. It does not fit a model or change model files.

```powershell
& $python -m src.ml.publish --metadata models/student-outcome-v0.2.0/metadata.json
```

Keep the complete version directory together, including both files in `explainability/` and the saved evaluation and global results. See [optional training in a separate output directory](docs/model_evaluation.md#optional-independent-training-and-evaluation) and [publication and prediction checks](docs/ml_documentation.md#8-reproducibility-and-versioned-publishing).

## 1. Group Information

| Item | Details |
|---|---|
| Group number | 02 |
| Case-study title | AI Student Success and Dropout-Risk Support System |
| Course | Software Engineering (CS13477), Fall 2026 (Academic Year 2026/2027) |
| Instructor | Dr. Samer El Kababji |
| Repository | [SE-GP02 on GitHub](https://github.com/zeinalmajaly/SE-GP02) |

| Student name | Student ID |
|---|---|
| Zein Al-Majali | 20230185 |
| Randa Taji | 20230391 |
| Ahmed Sabri | 20230018 |
| Nicole Ansara | 20230273 |

## 2. Project Overview

**Full project report:** [SE-GP02 v1.0.0 project report](docs/se_report_group_02.pdf)

**System purpose.** A decision-support system that estimates a student's academic outcome (Dropout / Enrolled / Graduate) from enrollment and academic variables. Estimates are decision-support information only; they are not automatic decisions about students.

**Expected outcome.** A web dashboard for authorized users to:

- inspect synthetic/demo student records;
- obtain model-based outcome estimates and see a clear disclaimer;
- view explanatory factors and feature summaries;
- record and track support follow-up actions with an audit trail; and
- review cohort reports and model limitations.

**Data.** The project uses the UCI *Predict Students' Dropout and Academic Success* dataset for model development. The raw dataset is not committed to this repository. See [requirements](docs/requirements.md) for project data details.

**Main technology and tools**
- **Aplllication:** Python, Streamlit, Plotly, FastAPI and SQLite
- **Machine learning:** pandas, scikit-learn (Random Forest) and SHAP, using the UCI Predict Students’ Dropout and Academic Success dataset.
- **Engineering:** pytest, GitHub Actions, draw.io and PlantUML.
- **Coding agents:** Codex, Claude and GitHub Copilot (AI development log).
- **How to run:** setup and run notes.
## 3. Architecture and Diagrams

The proposed system components and their communication are described in [docs/architecture.md](docs/architecture.md). The editable C4 diagrams are draw.io files; open them with [diagrams.net](https://app.diagrams.net/).  Rendered images are in `uml/rendered/`([uml/rendered/](https://vscode.dev/github/zeinmajali/SE-GP02/blob/main/uml/rendered))

| Diagram | Description |
|---|---|
| [C4 Level 1: System Context](uml/c4_context.drawio) | System boundary, user roles, and the external public dataset source. |
| [C4 Level 2: Containers](uml/c4_container.drawio) | Dashboard, API, prediction service, database, model artifact store, and communication paths. |
| [Use case diagram](uml/rendered/use_case_diagram.png) | User-facing functions for Advisors and Administrators. [Editable source](uml/use_case.puml). |
| [Sequence diagrams](docs/sequence_diagrams.md) | 17 separate editable draw.io files, including the v0.3.0 prediction and explanation workflow. |
| [Explainability components](uml/explainability_component.drawio) | Editable v0.3.0 component diagram for SHAP, model/background versioning, API and persistence. |
| [Class diagram](uml/class_diagram.drawio) | Main domain classes and their relationships. |
| [Entity Relationship Diagram (ERD)](uml/erd.drawio) | SQLite tables, keys, optional relationships and artifact metadata boundaries. |
| [Follow-up state diagram](uml/rendered/follow_up_state_diagram.png) | Allowed status changes and when an Advisor can add notes. [Editable source](uml/follow_up_state_diagram.puml). |
| [Activity diagram](uml/rendered/activity_diagram.png) | Advisor follow-up creation, notes, transitions and history. [Editable source](uml/activity_diagram.puml). |

Other UML diagrams are maintained separately from the C4 draw.io diagrams.

## 4. Repository Structure

```text
README.md
docs/        Requirements, project description, architecture, plans, testing, and reports
uml/      Editable diagram sources; rendered/ holds exported images
src/ Application source, generated and maintained through Agentic AI
tests/ Unit, component, integration, and system tests
data/ README, small samples and configuration
prompts/ Markdown records of each agent task
config/ Configuration files
instructions/ Course project instructions
```

## 5. Incremental Development

The project is planned in five increments: student-data dashboard, prediction service, and explanations/follow-up/reporting. See [docs/incremental_development_plan.md](docs/incremental_development_plan.md) for details.


### Tagged versions

| Tag | Type | Capability introduced |
|---|---|---|
| [v0.1.0-design](../../tree/v0.1.0-design) | Design | System context, containers, roles, data model and use cases |
| [v0.1.0](../../tree/v0.1.0) | Working | Dataset loading, synthetic identities, sign-in and roles, student list, search, profiles and dashboard charts |
| [v0.2.0-design](../../tree/v0.2.0-design) | Design | Machine learning pipeline and prediction service design |
| [v0.2.0-model](../../tree/v0.2.0-model) | Working | Model training, evaluation, publishing and versioned metadata |
| [v0.2.0](../../tree/v0.2.0) | Working | Prediction API, probabilities, model version, disclaimer and prediction history |
| [v0.3.0-design](../../tree/v0.3.0-design) | Design | Explanation module design and method choice |
| [v0.3.0](../../tree/v0.3.0) | Working | Contributing factors for each student and global feature importance |
| [v0.4.0-design](../../tree/v0.4.0-design) | Design | Follow-up workflow and estimate review design |
| [v0.4.0](../../tree/v0.4.0) | Working | Follow-up actions, status workflow, override or dismiss with a reason, and audit of changes |
| [v0.5.0-design](../../tree/v0.5.0-design) | Design | Reporting and administration design (tag added on 31 December 2026) |
| [v0.5.0](../../tree/v0.5.0) | Working | Cohort reports, CSV export, user accounts, audit log view and model limitations page |
| [v1.0.0](../../tree/v1.0.0) | Final | Integrated and documented release |
### v0.1.0 backend preview

The v0.1.0 backend setup, database schema, account creation, and API instructions are in [src/README.md](src/README.md). The backend provides authenticated sign-in/sign-out, student list/search/filter/profile, and outcome-summary endpoints. Dataset loading and the dashboard are also part of this increment.

### v0.3.0 explainability

The selected method is exact tree-path-dependent SHAP TreeExplainer for the registered v0.2.0 Random Forest pipeline. Individual factors explain the predicted-class probability and are stored with the matching prediction and model version. Offline global importance equally averages each class's mean absolute source-feature SHAP value. Both are decision-support information; they do not describe causal effects or make student decisions. See the [method comparison](docs/explainability_method_comparison.md), [architecture and workflows](docs/explainability_design.md), [API and run instructions](src/README.md#v030-explanation-api-endpoints), and [executed evaluation](docs/explainability_evaluation.md). The trained model and matching checksum-bound SHAP background must be available locally to run real artifact inference or generate global exports.
### v0.3.0 Explainability Testing and Validation

Additional automated integration tests were introduced to
verify the reliability and consistency of prediction explanations.

#### Validation Coverage

- EXP-01: Student explanation isolation.
- EXP-02: Historical explanation preservation.
- EXP-03: Latest prediction explanation retrieval.
- EXP-04: Non-causation disclaimer verification.

#### Running the Tests

Install the required dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Execute the automated validation suite:

```bash
python -m pytest tests/test_explainability.py tests/test_api.py tests/test_dashboard_frontend.py tests/test_predictor.py -v
```

#### Testing Results

The initial execution recorded 49 passed tests and one failure.
Missing explanation metadata in a test fixture was corrected,
and the subsequent regression testing workflow passed.

#### Supporting Documentation

- [Explainability Validation Report](docs/v0.3.0_explainability_validation_report.md)
- [Traceability Matrix](docs/traceability_matrix.md)
- [AI Development Log](docs/ai_development_log.md)
- [Updated Class Diagram](uml/class_diagram.drawio)
- [Updated Sequence Diagram](uml/sequences/17_generate_prediction_explanation.drawio)
- [Automated Testing Workflow](.github/workflows/explainability-tests.yml)
- [Successful Test Execution](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51818312248)

See the [editable diagrams, PNG exports and five interface mock-ups](uml/README.md).

## 6. Contributions


| Member | Main responsibility | Commits |
|---|---|---:|
| Zein Al-Majali | Repository setup, data, model evaluation and explanations | 69 |
| Randa Taji | Use cases, UML, integration tests, GitHub Actions, traceability, defect reports and release checks | 87 |
| Ahmed Sabri | Architecture, API, database, integration fixes and final report | 49 |
| Nicole Ansara | Increment planning, traceability, dashboard and frontend tests | 16 |

Totals include merges through `91aae7b` (221 commits). [Account mapping and confirmation limits](docs/testing.md#contribution-counts). Recount if the submission revision changes.

Commit count alone does not determine contribution quality. Members also review AI-generated output on a rotating basis; see [docs/ai_development_log.md](docs/ai_development_log.md).

## 7. Automated Testing

The project uses pytest to test authentication, role-based
permissions, student records, dataset loading and API integration.

### Running the tests

From the project root, install the required dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run all tests:

```bash
python -m pytest tests/ -v
```

Run tests with code coverage:

```bash
python -m pytest tests/ -v --cov=src --cov-report=term-missing
```

### Testing results (v0.1.0)

| Metric | Result |
|---|---:|
| Tests passed | 48 |
| Tests failed | 0 |
| Code coverage | 83% |

Automated tests are also executed through GitHub Actions on
configured branch pushes and pull requests targeting main or dev.

Detailed results are available in [Testing Report](docs/testing.md).

## v0.2.0 – Integration and Automated Testing

### Testing Overview

The v0.2.0 increment includes automated integration testing
for the machine learning prediction service, FastAPI endpoints,
authentication and SQLite database persistence.

### Test Coverage

- Data preprocessing and feature validation.
- Machine learning model loading.
- Prediction API responses.
- Probability range and sum validation.
- Authentication and role-based authorization.
- Invalid and nonexistent student handling.
- Unavailable model handling.
- Prediction history and database persistence.
- Preservation of existing predictions after failed requests.

### Running Tests Locally

Install the required dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the integration tests:

```bash
python -m pytest tests/test_api.py tests/test_predictor.py tests/test_preprocessing.py -v
```

### Continuous Integration

GitHub Actions automatically executes the integration tests
when changes are pushed to the integration testing branch
or when pull requests target main or dev.

Workflow: [Integration Tests](.github/workflows/integration-tests.yml)

### Initial test results (v0.2.0)

| Metric | Result |
|--------|--------|
| Total tests | 32 |
| Passed | 30 |
| Failed | 2 |
| Warnings | 4 |
| Pass rate | 93.75% |

Both failures were resolved in the [regression run](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51799308286).

### Testing Documentation

- [Prediction Test Plan](docs/v0.2.0_prediction_test_plan.md)
- [Integration Test Report](docs/v0.2.0_integration_test_report.md)
- [Traceability Matrix](docs/traceability_matrix.md)
- [AI Development Log](docs/ai_development_log.md)
- [Prediction Sequence Diagram](uml/sequences/07_request_outcome_estimate.drawio)
- [GitHub Actions Test Results](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51650236758)
## v0.4.0 – Student Support Workflow Validation

### Testing Overview

Integration testing was performed to verify the student
support workflow, prediction reviews and follow-up management.

### Validation Coverage

- Valid and invalid follow-up status transitions.
- Follow-up creation, updates and history.
- Advisor and Administrator permissions.
- Prediction acceptance, override and dismissal.
- Mandatory override and dismissal reasons.
- Original prediction preservation.
- Audit event recording.
- Dashboard API-client and backend integration.

### Running the Tests

```bash
python -m pytest tests/test_workflow.py tests/test_dashboard_frontend.py -q
```

### Testing Results

The focused workflow and dashboard test execution recorded
40 passing tests on December 28, 2026.

### Supporting Documentation

- [Workflow Integration Test Report](docs/v0.4.0_integration_test_report.md)
- [Workflow Tests](tests/test_workflow.py)
- [Dashboard Tests](tests/test_dashboard_frontend.py)
- [Traceability Matrix](docs/traceability_matrix.md)

## v0.5.0 – Administration and Reporting Validation

### Testing Overview

Additional integration tests were implemented to verify
user management, access restrictions, reporting accuracy,
CSV exports and audit logging.

### Additional Test Coverage

| Test ID | Validation Scenario | Result |
|---------|---------------------|--------|
| ADM-01 | Deactivated user session rejection | Passed |
| ADM-02 | Role change permission enforcement | Passed |
| ADM-03 | Unauthorized CSV export prevention | Passed |
| ADM-04 | Empty cohort report handling | Passed |
| ADM-05 | Audit log accuracy | Passed |
| ADM-06 | Filtered CSV consistency | Passed |

### Running the Tests

Install the development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run administration tests:

```bash
python -m pytest tests/test_administration.py -v
```

Run the complete test suite with coverage:

```bash
python -m pytest tests/ -v --cov=src --cov-report=term-missing
```

### Automated Testing Results

The [usability verification run](docs/testing.md#release-audit-evidence) passed 285 tests with 79% overall statement coverage and 87.2% dashboard coverage.

#### Historical administration increment

| Metric | Result |
|--------|--------|
| Total tests | 186 |
| Passed | 186 |
| Failed | 0 |
| Pass rate | 100% |
| Overall statement coverage | 74% |
| Administration module coverage | 93% |
| Warnings | 307 |

All six additional administration tests passed.
Resource warnings and remaining coverage gaps are documented
for future maintenance.

### Supporting Documentation

- [Administration Test Report](https://github.com/zeinalmajaly/SE-GP02/blob/main/docs/v0.5.0_administration_test_report.md)
- [Administration Tests](tests/test_administration.py)
- [Deployment Diagram](uml/deployment_diagram.puml)
- [Data Flow Diagram](uml/data_flow_diagram.puml)
- [Traceability Matrix](docs/traceability_matrix.md)
- [AI Development Log](docs/ai_development_log.md)
- [Automated Testing Workflow](.github/workflows/tests.yml)
- [Successful GitHub Actions Run](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52549263450)
