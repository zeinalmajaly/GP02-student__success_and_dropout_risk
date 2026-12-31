# Traceability Matrix
 
Structure follows `docs/requirements.md` exactly: the same section grouping (5.1 to 5.5 and 6), the same requirement IDs in the same order, and the requirement title and description copied verbatim. The trace columns follow the course instructions (section 3.4): requirement, use case / design element, increment / version, implementation module(s), test(s), and status. Version and requirement links come from `docs/incremental_development_plan.md`.
 
**Status values.** *Implemented; tests pass*: implementation exists and the listed automated tests passed in the latest full run recorded in `docs/testing.md`. *Partially implemented*: only the explicitly stated subset is implemented and tested. *Planned*: implementation or verification has not yet been completed. Items marked "(planned)" in the design column do not exist yet. Test entries name real test files or functions where available. Historical v0.1.0 results are recorded separately in `docs/testing.md`.
 
## Member 2 release evidence

The ML rows below use the [v1.0.0 regression record](testing.md#v100-member-2-release-verification), [training reproduction](model_evaluation.md#verified-reproduction-on-2026-12-29), [SHAP reproduction](explainability_evaluation.md#release-reproduction) and [version checks](testing.md#model-version-consistency). Application v1.0.0 retains `student-outcome-v0.2.0`. The [report chapter](report.md) explains the scope of those results.

| Status | Meaning for ML rows |
|---|---|
| Implemented | Code or documentation exists for the described ML scope. |
| Automatically verified | A recorded automated test, artifact comparison or scripted measurement passed for that scope. |
| Manually verified | An explicit manual check is recorded, with its original scope and increment. The [v0.4.0 browser record](v0.4.0_integration_test_report.md#manual-browser-verification) covers the example prediction, probabilities, review, follow-up and history. |
| Pending | The named verification or approval has no recorded final result. Earlier browser checks do not substitute for the final demonstration. |

Rows may combine statuses where the evidence covers only part of a requirement. The increment-specific tables after the release mapping preserve earlier results, including the initial DEF-01 and DEF-02 failures. The current FR-13 and FR-20 rows reflect the later passing real-model checks.

## 5. Functional Requirements

The [v0.5.0 ML acceptance plan](v0.5.0_ml_reporting_design.md#6-acceptance-tests-and-integration-responsibilities) maps R1–R7 to the requirements below. R2 protects FR-18/19 and NFR-04/05 during reporting. R4 traces FR-11/12/16/30 and NFR-12 to published test results. R5 covers authorization and auditing. R6 covers FR-15–17, FR-20/21/30 and NFR-09/10. See [v0.5.0 reporting evidence](testing.md#v050-ml-reporting) for the automated portions of R1–R4. UI, demo and browser checks remain separate.
 
### 5.1 Access, Data, and Records
 
| Requirement ID | Requirement | Description | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| FR-01 | User sign-in | The system shall require a user to sign in with credentials before accessing student records, predictions, follow-up actions, or reports. | `uml/use_case.puml` (Sign in and sign out); `docs/use_cases.md` (Actors); `uml/class_diagram.drawio` (User.signIn); `uml/erd.drawio` (USER); `docs/architecture.md` §4.2 | v0.1.0-design → v0.1.0 | `src/api`, `src/db` | `tests/test_api.py::test_login_rejects_wrong_password_and_malformed_email`; `tests/test_api.py::test_student_list_requires_sign_in`; `tests/test_security.py::test_password_hash_verifies_only_the_original_password`; `test_auth.py`, `test_integration.py`, `test_students.py`; `tests/test_workflow_validation.py` (WFV-06) | Implemented; tests pass |
| FR-02 | Role-based access | The system shall provide the roles Advisor and Administrator and restrict functions as defined in the role permissions table. | `docs/requirements.md` §4 (role permissions); `uml/use_case.puml` (actor-to-use-case links); `uml/class_diagram.drawio` (UserRole enum); `uml/erd.drawio` (USER.role); `uml/sequences/01_sign_in_sign_out.drawio`; `uml/sequences/07_request_outcome_estimate.drawio` (role check); `docs/use_cases.md` | v0.1.0-design → v0.1.0 | `src/api`, `src/db` | `tests/test_api.py::test_advisor_and_administrator_role_permissions`; `test_permissions.py` | Implemented; tests pass |
| FR-03 | Sign-out | The system shall allow a signed-in user to sign out and end the session. | `uml/use_case.puml` (Sign in and sign out); `uml/class_diagram.drawio` (User.signOut); `docs/use_cases.md` (Actors) | v0.1.0-design → v0.1.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_logout_invalidates_the_session`; `test_integration.py` (test_complete_workflow) | Implemented; tests pass |
| FR-04 | Documented dataset and synthetic identities | The system shall provide a documented script that loads the UCI dataset into the database and assigns each record a synthetic student ID and name. | `uml/c4_container.drawio` (Data Loading Script, UCI Dataset); `uml/erd.drawio` (STUDENT_RECORD); `uml/class_diagram.drawio` (StudentRecord); `docs/architecture.md` §4.3, §4.5 | v0.1.0-design → v0.1.0 | `src/scripts/load_dataset.py`, `src/db`; script documentation (README / docs) | `tests/test_load_dataset.py::test_synthetic_identities_are_unique_deterministic_and_do_not_modify_source`; `tests/test_load_dataset.py::test_import_maps_all_features_and_repeat_import_is_idempotent` | Implemented. Automatically verified for CSV validation, synthetic identities and repeat import. |
| FR-05 | Student list | The system shall display a paginated list of student records. | `uml/use_case.puml` (Search and view student records); `docs/use_cases.md` (Review Student Records and Dashboard Analytics); `docs/architecture.md` §5.2 | v0.1.0-design → v0.1.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_student_pagination_and_invalid_parameters`; `test_students.py` (test_student_list, test_pagination) | Implemented; tests pass |
| FR-06 | Search students | The system shall allow a user to search students by student ID or name. | `uml/use_case.puml` (Search and view student records); `docs/use_cases.md` (Review Student Records, step 2) | v0.1.0-design → v0.1.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_student_search_matches_id_and_name`; `test_students.py` (test_search_student, test_search_no_results) | Implemented; tests pass |
| FR-07 | Filter students | The system shall allow a user to filter students by course, enrollment attributes, and outcome. The latest predicted outcome shall be added as a filter once predictions exist. | `uml/use_case.puml` (Search and view student records); `docs/use_cases.md` (step 2); `uml/erd.drawio` (PREDICTION.predicted_outcome, for the latest-outcome filter) | v0.1.0-design → v0.1.0 (course, enrollment, outcome filters); v0.2.0 (latest predicted outcome filter) | `src/api`, `src/dashboard` | `tests/test_api.py::test_student_filters_can_be_combined`; `tests/test_api.py::test_student_list_filters_by_latest_predicted_outcome`; dashboard filter tests · [test_enrollment_filters_and_course_choices, test_custom_address_survives_navigation_and_logout](dashboard_verification.md) | Attendance and scholarship combine with course, outcome and latest estimate. |
| FR-08 | Student profile | The system shall display a selected student's enrollment, academic, and demographic information. | `uml/class_diagram.drawio` (StudentRecord.getProfile); `uml/erd.drawio` (STUDENT_RECORD); `docs/use_cases.md` (step 3) | v0.1.0-design → v0.1.0 | `src/api`, `src/dashboard`, `src/db` | `tests/test_api.py::test_student_profile_and_outcome_summary`; `test_students.py` (test_student_profile, test_student_not_found) | Implemented; API tests pass; dashboard demo reviewed separately |
| FR-09 | Dashboard analytics | The system shall display summary statistics and charts of student outcomes (and risk levels once predictions exist). | `uml/use_case.puml` (View dashboard analytics); `docs/use_cases.md` (step 1); `docs/ml_documentation.md` §9.3; [ML reporting design](v0.5.0_ml_reporting_design.md) §§1–3 | v0.1.0-design → v0.1.0 (outcome charts); v0.2.0 (risk levels once predictions exist); v0.5.0-design | `src/dashboard`, `src/api`; `src/db/administration.py`, `src/ml/risk.py` | `tests/test_api.py::test_student_profile_and_outcome_summary`; `tests/test_dashboard_frontend.py::test_outcome_charts_use_real_counts_and_show_percentages`; `test_integration.py`, `test_dashboard_frontend.py`; [R1, R3 backend tests](testing.md#v050-ml-reporting), `tests/test_administration.py` · [test_dashboard_risk_counts_exclude_report_rows](dashboard_verification.md) | Both roles see aggregate risk. Report rows require Administrator access. |
| FR-10 | Input validation | The system shall validate user input and reject invalid or incomplete data with a clear message. | `uml/sequences/03_search_view_student_records.drawio`; `uml/sequences/07_request_outcome_estimate.drawio` (validation error); `docs/architecture.md` §8 (validate before prediction) | v0.1.0-design → v0.1.0 | `src/api` (validation), `src/ml/preprocessing.py`, `src/ml/predictor.py` | `tests/test_api.py::test_login_rejects_wrong_password_and_malformed_email`; `tests/test_api.py::test_student_pagination_and_invalid_parameters`; `test_students.py`, `test_integration.py` (test_invalid_page, test_invalid_outcome, test_invalid_email), `tests/test_preprocessing.py`, `tests/test_predictor.py` | Implemented. Automatically verified for required columns, partial imputation, all-missing inputs and invalid probabilities. |
 
### 5.2 Prediction Service
 
| Requirement ID | Requirement | Description | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| FR-11 | Train and evaluate model | The system shall provide a reproducible way for the project team to train and evaluate a model on the UCI dataset, reporting at least macro-F1, per-class recall, and a confusion matrix. | `uml/c4_container.drawio` (Model Training Pipeline); `uml/erd.drawio` (MODEL_VERSION metrics and provenance); `uml/class_diagram.drawio` (ModelVersion); `docs/ml_documentation.md` §§3–8; `docs/model_evaluation.md` | v0.2.0-design → v0.2.0-model | `src/ml/preprocessing.py`, `src/ml/train.py`, `src/ml/evaluate.py` | `tests/test_train.py::test_reproduction_matches_release` | Implemented. Automatically verified for selection, held-out isolation and exact score reproduction. Two isolated runs matched production. |
| FR-12 | Publish model version | The system shall allow the team to publish a versioned model file for use by the prediction service. | `uml/c4_container.drawio` (Model Artifact Store); `uml/erd.drawio` (MODEL_VERSION artifact, checksum, provenance); `docs/ml_documentation.md` §8; `docs/model_evaluation.md` | v0.2.0-design → v0.2.0-model | `src/ml/publish.py`, `src/ml/train.py`, `models/`, `src/db/predictions.py`, `src/ml/background.py` | `tests/test_publish.py::test_failed_preflight_preserves_active_model` | Implemented. Automatically verified for preflight, failed registration, checksum checks and immutable versions. |
| FR-13 | Request estimate | The system shall allow an Advisor to request an outcome estimate for an individual student using the published model. | `uml/use_case.puml` (Request outcome estimate); `uml/sequences/07_request_outcome_estimate.drawio`; `docs/use_cases.md`; `docs/ml_documentation.md` §9; `docs/requirements.md` §4 | v0.2.0-design → v0.2.0 | `src/api` (prediction endpoint), `src/dashboard`, prediction service, `src/ml/predictor.py` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result`; `tests/test_api.py::test_administrator_cannot_request_a_prediction`, [50 warmed HTTP requests](testing.md#nfr-03-warmed-prediction-api) | Implemented. Automatically verified with real inference and persistence. The earlier DEF-02 failure was resolved. |
| FR-14 | Display estimate | The system shall present the estimate as one of Dropout, Enrolled, or Graduate. | `uml/sequences/07_request_outcome_estimate.drawio`; `uml/class_diagram.drawio` (OutcomeClass); `uml/erd.drawio` (PREDICTION.predicted_outcome); `docs/ml_documentation.md` §9 | v0.2.0-design → v0.2.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result`, [Advisor browser check](v0.4.0_integration_test_report.md#manual-browser-verification) | Implemented. Automatically verified for class output. Manually verified for the Dropout example in v0.4.0. See [sampled browser checks](dashboard_verification.md). |
| FR-15 | Display probabilities | The system shall display the probability of each outcome class alongside the estimate. | `uml/sequences/07_request_outcome_estimate.drawio`; `uml/erd.drawio` (three class probability fields); `docs/ml_documentation.md` §9 | v0.2.0-design → v0.2.0 | `src/api`, `src/db`, `src/dashboard` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result`; `tests/test_predictor.py::test_registered_project_artifact_returns_real_model_probabilities`, `tests/test_predictor.py`, [browser check](v0.4.0_integration_test_report.md#manual-browser-verification) | Implemented. Automatically verified for labeled probabilities, class ordering and invalid vectors. Manually verified in the v0.4.0 example. See [sampled browser checks](dashboard_verification.md). |
| FR-16 | Display model version | The system shall display the model version and the time of generation with every estimate. | `uml/sequences/07_request_outcome_estimate.drawio`; `uml/erd.drawio` (PREDICTION.model_version_id, generated_at); `docs/architecture.md` §4.4 | v0.2.0-design → v0.2.0 | `src/api`, `src/db`, `src/dashboard` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result` [Version consistency tests](testing.md#model-version-consistency) | Implemented. Automatically verified for saved version, timestamp and historical model selection. See [sampled browser checks](dashboard_verification.md). |
| FR-17 | Decision-support disclaimer | The system shall label every displayed estimate as decision-support information and state that it is not an automatic decision about the student. | `uml/sequences/07_request_outcome_estimate.drawio`; `docs/architecture.md` §4.1, §8; `docs/use_cases.md`; `docs/ml_documentation.md` §§1, 4 | v0.2.0-design → v0.2.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_prediction_api_saves_model_response_and_returns_it_in_history` · [test_successful_prediction_is_added_to_review_selector_immediately](dashboard_verification.md) | Visible notice on result, review, history, dashboard and cohort views. |
| FR-18 | Prediction history | The system shall store each generated estimate and display the previous estimates for a student. | `uml/use_case.puml`; `uml/erd.drawio` (PREDICTION); `docs/use_cases.md`; `docs/ml_documentation.md` §9 | v0.2.0-design → v0.2.0 | `src/db`, `src/api`, `src/dashboard` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result`; `tests/test_dashboard_frontend.py::test_all_protected_api_calls_send_bearer_token`, `tests/test_api.py::test_model_switch_preserves_historical_reports_and_explanation` | Implemented. Automatically verified for real prediction history and preserved versions. Manually verified for review history in v0.4.0. |
| FR-19 | Override or dismiss estimate | The system shall allow an Advisor to override or dismiss an estimate by giving a reason, and shall keep the original estimate on record. | `uml/sequences/08_override_dismiss_estimate.drawio`; `docs/v0.4.0_prediction_integrity.md`; implemented `prediction_reviews` schema | v0.1.0-design; v0.4.0-design → v0.4.0 | `src/api/main.py`; `src/db/database.py`; `src/db/workflow.py`; `src/db/predictions.py`; `src/dashboard/app.py`; `src/dashboard/api_client.py` | `tests/test_workflow.py::test_prediction_override_and_dismiss_preserve_original`, `tests/test_workflow.py::test_advisor_acceptance_preserves_original_output_and_returns_separate_review`, `tests/test_workflow_validation.py::test_missing_reason_saves_nothing` | Original output preserved. Override and dismiss require a reason. Accept is an additional supported action. |
 
### 5.3 Explanations
 
| Requirement ID | Requirement | Description | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| FR-20 | Individual explanation | The system shall show the main factors contributing to an individual estimate, using the explanation method documented in the architecture. | `uml/sequences/07_request_outcome_estimate.drawio`; `uml/sequences/17_generate_prediction_explanation.drawio`; `docs/explainability_method_comparison.md`; `src/README.md` (explanation API) | v0.3.0-design → v0.3.0 | `src/ml/explain.py`, `src/ml/predictor.py`, `src/api`, `src/db` | `tests/test_explainability.py`; `tests/test_predictor.py::test_registered_project_artifact_returns_real_model_probabilities`; `tests/test_api.py`, [SHAP verification](explainability_evaluation.md#release-reproduction), `tests/test_background.py` | Implemented. Automatically verified for all three classes, 26 source factors, reconstruction and retrieval. DEF-01 resolved. See [sampled browser checks](dashboard_verification.md). |
| FR-21 | Global feature summary | The system shall provide a summary of the features that are most important to the model overall. | `uml/explainability_component.drawio`; `uml/sequences/17_generate_prediction_explanation.drawio`; `docs/ml_documentation.md` §9.2; `src/README.md` (feature importance API) | v0.3.0-design → v0.3.0 | `src/ml/global_importance.py`, `src/api` | `tests/test_explainability.py::test_global_importance_is_multiclass_ranked_and_reproducible`; global importance API test in `tests/test_api.py` [Version consistency tests](testing.md#model-version-consistency), `tests/test_background.py::test_global_export_matches_release` | Implemented. Automatically verified for 26 ranks, 104 scores and version-specific retrieval. See [sampled browser checks](dashboard_verification.md). |
 
### 5.4 Follow-up Workflow
 
| Requirement ID | Requirement | Description | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| FR-22 | Record follow-up action | The system shall allow an Advisor to record a follow-up action for a student with action type, note, assignee, date, and initial status Open, optionally linked to a prediction. | `uml/activity_diagram.puml`; `uml/sequences/09_create_update_follow_up.drawio`; `docs/use_cases.md` | v0.1.0-design (data model); v0.4.0-design → v0.4.0 | `src/api`, `src/db`, `src/dashboard` | `tests/test_workflow.py::test_follow_up_creation_update_and_history_are_persisted` | Backend/API and Advisor dashboard creation workflow implemented; focused tests and local browser creation pass. |
| FR-23 | Update follow-up | The system shall allow an Advisor to add notes and change the status of a follow-up through Open, In progress, Resolved, and Closed, and shall reject invalid transitions. | `uml/follow_up_state_diagram.puml`; `uml/activity_diagram.puml`; `uml/sequences/09_create_update_follow_up.drawio`; `docs/use_cases.md` | v0.1.0-design (data model); v0.4.0-design → v0.4.0 | `src/api`, `src/db`, `src/dashboard` | `tests/test_workflow.py::test_follow_up_status_sequence_and_closed_update_rules`, `tests/test_workflow_validation.py::test_every_invalid_transition_changes_nothing` | Backend/API and dashboard history/update workflow implemented; valid/invalid transitions and local browser Open-to-In progress update pass. |
| FR-24 | View follow-up history | The system shall allow authorized users to view a student's follow-up actions and their current status and history. | `uml/use_case.puml`; `uml/sequences/09_create_update_follow_up.drawio`; `docs/use_cases.md` | v0.1.0-design (data model); v0.4.0-design → v0.4.0 | `src/api`, `src/db`, `src/dashboard` | `tests/test_workflow.py::test_follow_up_creation_update_and_history_are_persisted` | Advisor/Administrator API reads and dashboard follow-up history are implemented and verified. |
 
### 5.5 Administration, Reporting, and Responsible AI
 
| Requirement ID | Requirement | Description | Use Case / Design Element | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| FR-25 | Audit recording | The system shall record an audit entry (action, actor, time) for prediction requests, estimate overrides, follow-up changes, report exports, and user-management changes. | `uml/class_diagram.drawio` (AuditEvent); `uml/erd.drawio` (AUDIT_EVENT); `uml/sequences/07_request_outcome_estimate.drawio`; `uml/sequences/08_override_dismiss_estimate.drawio`; `uml/sequences/09_create_update_follow_up.drawio`; `uml/sequences/11_export_report_csv.drawio`; `uml/sequences/12_manage_user_accounts_roles.drawio`; `uml/activity_diagram.puml`; `docs/use_cases.md`; [DFD](../uml/data_flow_diagram.puml) | v0.1.0-design (data model); v0.2.0 (prediction requests); v0.4.0 (overrides, follow-up changes); v0.5.0 (report exports, user management) | `src/api`, `src/db` (audit table and writer) | `tests/test_workflow_validation.py::test_follow_up_changes_are_audited`, `tests/test_administration.py::test_role_change_audit_log_accuracy`, `tests/test_administration.py::test_csv_export_is_content_complete_and_audited` | Workflow, CSV export and role-change audit tests pass. |
| FR-26 | View audit log | The system shall allow an Administrator to view the audit log. | `uml/use_case.puml` (View audit log); `docs/use_cases.md` (Manage Accounts and Review the Audit Log, step 3); [audit log mock-up](../uml/mockups/audit_log.drawio) | v0.5.0-design → v0.5.0 | `src/api`, `src/dashboard` | `tests/test_administration.py::test_audit_log_is_paginated_and_filters_by_target_type` | Implemented. API tests cover access and filtering. Local browser verification covered the audit filter. |
| FR-27 | Cohort reports | The system shall allow an Administrator to view cohort-level summaries of predicted outcomes, filterable by course and risk level. | `uml/use_case.puml` (Review cohort reports); `docs/use_cases.md` (Review and Export Cohort Reports, steps 1-2); [cohort reporting mock-up](../uml/mockups/cohort_reporting.drawio) and [DFD](../uml/data_flow_diagram.puml); [ML reporting design](v0.5.0_ml_reporting_design.md) §§1–3 | v0.5.0-design → v0.5.0 | `src/api`, `src/dashboard`; `src/db/administration.py::summarize_cohort()`, `src/ml/risk.py` | `tests/test_administration.py::test_latest_model_risk_ignores_reviews_and_excludes_unassessed` | Implemented. Automatically verified for latest original predictions, risk mapping, unassessed records and filters. Administrator browser workflow sampled. |
| FR-28 | Export reports | The system shall allow an Administrator to export permitted report data as CSV. | `uml/use_case.puml` (Export report data as CSV); `docs/use_cases.md` (step 3); [csv export mock-up](../uml/mockups/csv_export.drawio) and [DFD](../uml/data_flow_diagram.puml); [ML reporting design](v0.5.0_ml_reporting_design.md) §3 | v0.5.0-design → v0.5.0 | `src/api`; `src/db/administration.py` | `tests/test_administration.py::test_filtered_csv_matches_cohort_report` | Implemented. Automatically verified for matching filtered CSV, original version and audit. Administrator browser workflow sampled. |
| FR-29 | Manage user accounts | The system shall allow an Administrator to create, deactivate, and assign roles to user accounts. | `uml/use_case.puml` (Manage user accounts and roles); `uml/erd.drawio` (USER.is_active, role); `docs/use_cases.md` (Manage Accounts, steps 1-2); [user management mock-up](../uml/mockups/user_management.drawio) | v0.5.0-design → v0.5.0 | `src/api`, `src/dashboard`, `src/db` | `tests/test_administration.py::test_administrator_can_create_update_and_deactivate_users` | Implemented. API tests cover account creation, role changes and deactivation. The local browser check covered page rendering. |
| FR-30 | Model limitations page | The system shall provide a page describing intended use, model performance, known limitations, and the decision-support disclaimer. | `uml/use_case.puml` (View model information); `uml/class_diagram.drawio` and `uml/erd.drawio` (ModelVersion intended_use, limitations); `docs/use_cases.md` (Review Model Information, step 1); [model information contract](../src/README.md#model-information-contract-for-the-api-and-dashboard); [ML reporting design](v0.5.0_ml_reporting_design.md) §§4–5 and [model limitations mock-up](../uml/mockups/model_limitations.drawio) | v0.5.0-design → v0.5.0 | `src/dashboard`; `src/ml/performance.py`, `src/ml/publish.py`, `src/db/predictions.py`, `src/api` | [R4 summary checks](testing.md#v050-ml-reporting), [version consistency tests](testing.md#model-version-consistency), `tests/test_dashboard_frontend.py::test_model_information_pins_the_selected_version` | Implemented. Automatically verified for API reports and Streamlit version selection. Model page opened during browser verification. |
 
## 6. Non-Functional Requirements
 
| Requirement ID | Category | Requirement | Design Element / Evidence | Increment / Version | Implementation Module(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|
| NFR-01 | Usability | The dashboard shall use consistent labels and navigation. From the home page, each role shall reach its authorized records, predictions, explanations, follow-ups, reports and model limitations within three clicks. Only Administrators may access cohort reports and exports, as defined in section 4. | Navigation structure in `docs/architecture.md` §4.1; final usability check | v1.0.0 | `src/dashboard` | `tests/test_dashboard_frontend.py::test_custom_address_survives_navigation_and_logout` · [Browser verification](dashboard_verification.md) | Role-specific navigation, with cohort access reserved for Administrators. |
| NFR-02 | Performance | Under the documented demonstration setup, student search, record view, and dashboard pages shall load within 3 seconds. | `docs/architecture.md` §4.1 (demo setup) | v0.1.0 (search, record view, dashboard); re-checked at v1.0.0 | `src/api`, `src/dashboard` | Demo timing (under 3 seconds) · [Browser timings](dashboard_verification.md) | All sampled dashboard, search and profile times below three seconds. |
| NFR-03 | Prediction response time | Under the documented demonstration setup, a valid prediction request shall complete within 5 seconds, excluding initial startup and model loading. | `uml/sequences/07_request_outcome_estimate.drawio`, `docs/ml_documentation.md` §9 | v0.2.0 → v1.0.0 | `src/api`, prediction service | [Warmed HTTP benchmark](testing.md#nfr-03-warmed-prediction-api), `src/scripts/benchmark_prediction.py` · [Audit evidence](testing.md#release-audit-evidence) | 50 warmed HTTP requests met the five-second limit. Pinned environment maximum 0.3641 s. |
| NFR-04 | Reliability | If a prediction cannot be generated because of invalid input or an unavailable model, the system shall show an understandable error and shall not present a fabricated or stale estimate as a new result. The system shall not crash on invalid input. | `uml/sequences/07_request_outcome_estimate.drawio`; `uml/c4_container.drawio`; `docs/architecture.md` §4.4, §8; `docs/ml_documentation.md` §9 | v0.2.0-design → v0.2.0 | `src/api`, `src/dashboard` | `tests/test_api.py::test_prediction_api_maps_model_errors_and_saves_no_history`; `tests/test_predictor.py::test_no_registered_model_raises_clear_error` | Implemented. Automatically verified for 422/503 responses and no new history. Pending browser verification of error presentation. |
| NFR-05 | Data integrity | Data stored by the system (predictions, follow-ups, users, audit entries) shall persist across application restarts. | `uml/c4_container.drawio` (Application Database); `docs/architecture.md` §4.3 | v0.1.0 (users, students); v0.2.0 (predictions, audit); v0.4.0 (follow-ups); verified at v1.0.0 | `src/db` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result`, `tests/test_workflow.py::test_follow_up_creation_update_and_history_are_persisted` · [Audit evidence](testing.md#release-audit-evidence) | Six table snapshots matched across an API process restart. No crash or host reboot test. |
| NFR-06 | Privacy | The dashboard, exports, and repository shall contain only synthetic identities and shall not require real student personal data. | `uml/c4_container.drawio` (Data Loading Script); `docs/architecture.md` §7, §8 | v0.1.0 (loader); v0.5.0 (CSV export); verified at v1.0.0 | `src/scripts`, `src/api`, `src/dashboard` | `tests/test_load_dataset.py::test_synthetic_identities_are_unique_deterministic_and_do_not_modify_source` | Implemented. Automatically verified for synthetic loader identities and filtered exports. Pending repository-wide privacy review. |
| NFR-07 | Security | Protected functions shall be available only to signed-in users, role-based authorization shall be enforced on the server side, and passwords shall be stored hashed. | `uml/class_diagram.drawio` (User.passwordHash); `uml/erd.drawio` (USER.password_hash); `uml/sequences/01_sign_in_sign_out.drawio`; `uml/sequences/07_request_outcome_estimate.drawio` (server-side role check); `docs/architecture.md` §4.2 | v0.1.0-design → v0.1.0 | `src/api`, `src/db` | `tests/test_api.py::test_student_list_requires_sign_in`; `tests/test_api.py::test_advisor_and_administrator_role_permissions`; `tests/test_security.py::test_password_hash_verifies_only_the_original_password`; `test_auth.py`, `test_permissions.py`, `test_integration.py` | Implemented; tests pass |
| NFR-08 | Auditability | Audit entries shall be timestamped and attributable to a user, and shall not be modifiable or deletable through the application. | `uml/erd.drawio` (AUDIT_EVENT.occurred_at, actor_user_id); `uml/class_diagram.drawio` (AuditEvent); [audit log mock-up](../uml/mockups/audit_log.drawio) | v0.2.0 (foundation); v0.5.0 | `src/api`, `src/db` | `tests/test_administration.py::test_role_change_audit_log_accuracy`, `tests/test_workflow_validation.py::test_follow_up_changes_are_audited` · [Audit evidence](testing.md#release-audit-evidence) | Actor and time present on all 16 sampled events. The application exposes only a read route for the audit log. |
| NFR-09 | Explainability | Explanations shall use language understandable to an Advisor and shall not imply that contributing factors establish causation. | `docs/explainability_method_comparison.md`; `docs/explainability_design.md`; `docs/architecture.md` | v0.3.0-design → v0.3.0 | `src/ml/explain.py`, API response | `tests/test_explainability.py::test_individual_contributions_are_ranked_and_directions_match_sign`, `tests/test_dashboard_frontend.py::test_prediction_explanation_uses_plain_language_groups_and_sorted_factors` · [Explanation review protocol](dashboard_verification.md) | Automated wording checks only. Advisor comprehension requires a human session. |
| NFR-10 | Responsible use | The system shall not automate student decisions, interventions, or notifications. Sensitive attributes (gender, nationality, marital status, age at enrollment) shall be identified in the ML documentation together with how the team handles them. | `docs/architecture.md` §1; `docs/ml_documentation.md` §§1, 4, 10; prediction sequence contains no automatic action | v0.2.0-design; v0.2.0-model; v0.5.0-design | `src/ml`, `src/api` | `tests/test_preprocessing.py::test_feature_selection_excludes_target_sensitive_and_post_landmark_data` | Implemented. Automatically verified for sensitive feature exclusion and separate human review. Pending system-wide responsible-use sign-off. |
| NFR-11 | Maintainability | Data access, model training and evaluation, prediction logic, and the user interface shall be organized as separable modules documented in `docs/architecture.md`. | `docs/architecture.md` §3, §4; `uml/c4_container.drawio` | v0.1.0-design; verified at v1.0.0 | `src/db`, `src/ml`, `src/api`, `src/dashboard`, `src/scripts` | `tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result` | Implemented. ML modules separate training, inference, reporting and explanation. Pending team architecture review. |
| NFR-12 | Reproducibility | Dataset source, preprocessing, evaluation process, and random seed shall be documented, and the model version used for every estimate shall be recorded, so that results can be repeated. | `docs/ml_documentation.md` §§2, 5–8; `docs/model_evaluation.md`; `uml/erd.drawio` (MODEL_VERSION provenance and PREDICTION.model_version_id) | v0.2.0-design → v0.2.0-model; v0.2.0 (version recorded per estimate) | `src/ml`, `models/`, `src/db` | `tests/test_train.py::test_reproduction_matches_release`, `tests/test_background.py::test_release_companion_publication_and_all_predicted_classes`, `tests/test_background.py::test_global_export_matches_release` · [Audit evidence](testing.md#release-audit-evidence) | Implemented. Automatically verified for seeded splits, two reproduced models, matched SHAP outputs and historical version linkage. |
| NFR-13 | Compatibility | The dashboard shall work on current desktop versions of Chrome, Edge, and Firefox. | Final checks | v1.0.0 | `src/dashboard` | Browser compatibility check (current Chrome, Edge, Firefox) · [Browser checks](dashboard_verification.md) | Core workflows exercised in Firefox, Chrome and Edge. |
| NFR-14 | Accessibility | The primary workflows shall use readable text, meaningful labels, and keyboard-operable controls. | Final checks | v1.0.0 | `src/dashboard` | Accessibility check (readable text, labels, keyboard operation) · [Keyboard and axe checks](dashboard_verification.md) | Desktop and 360 px layouts checked in both themes. [Form tests](../tests/test_dashboard_usability.py) and [browser checks](browser_checks.csv) supplement the human review still required. |
| NFR-15 | Scalability | The design shall allow more student records and users to be added without major architectural change. | `docs/architecture.md` §3 (SQLite with PostgreSQL option), §4.3 | v1.0.0 | `src/db`, `src/api` | `tests/test_api.py::test_student_pagination_and_invalid_parameters`, `tests/test_administration.py::test_administrator_can_create_update_and_deactivate_users`, `tests/test_load_dataset.py::test_import_maps_all_features_and_repeat_import_is_idempotent` · [Audit evidence](testing.md#release-audit-evidence) | Pagination, repeat imports, 4,424 rows and account creation verified. No concurrency or capacity guarantee. |
| NFR-16 | Testability | Every working increment shall include automated tests that pass before the pull request is merged. | Test plan and commands in `docs/testing.md` | Every working increment (v0.1.0 onward) | `tests/` | [232 tests passed](testing.md#v100-member-2-release-verification) · [PR head and workflow comparison](dashboard_verification.md) | Partial historical evidence. PRs 6–8 passed before merge. Missing evidence for 1–4 and failed runs on 5. |
| NFR-17 | Portability | The system shall run from documented, reproducible instructions on a clean machine. | [Release setup](../PROJECT_GUIDE.md#ml-release-setup) | v1.0.0 | `requirements-dev.txt`, `constraints-win-py313.txt` | [Clean environment](testing.md#nfr-17-clean-environment) · [Portability evidence](dashboard_verification.md) | Pinned Windows setup and browser startup verified locally. No independent clean-host retest. |
 
## Release roll-up
 
Taken from the Plan table in `docs/incremental_development_plan.md`.
 
| Release | Requirements covered |
|---|---|
| v0.1.0-design | FR-01..FR-10, FR-25 |
| v0.1.0 | FR-01..FR-10; NFR-02, NFR-07 |
| v0.2.0-design | FR-11..FR-18; NFR-10, NFR-12 |
| v0.2.0-model | FR-11, FR-12; NFR-10, NFR-12 |
| v0.2.0 | FR-13..FR-18, FR-25 (start); NFR-03, NFR-04 |
| v0.3.0-design | FR-20, FR-21; NFR-09 |
| v0.3.0 | FR-20, FR-21; NFR-09 |
| v0.4.0-design | FR-19, FR-22..FR-24 |
| v0.4.0 | FR-19, FR-22..FR-25 |
| v0.5.0-design | FR-25..FR-30 |
| v0.5.0 | FR-25..FR-30; NFR-06, NFR-08 (acceptance criteria) |
| v1.0.0 | All FR and NFR; NFR-01, NFR-13, NFR-14, NFR-17 |

## v0.2.0 Integration Testing and Verification

**Responsible member:** Randa Taji – Member 4

**Testing framework:** Pytest and GitHub Actions

### Requirements Verification

| Requirement ID | Requirement | Test Reference | Verification Status |
|---|---|---|---|
| FR-01 | User authentication | TC-09 | Passed |
| FR-13 | Request student outcome estimate | TC-03, TC-08 | Partially verified |
| FR-14 | Display predicted outcome | TC-04 | UI verification pending |
| FR-15 | Display prediction probabilities | TC-05, TC-06 | Partially verified |
| FR-16 | Display model version and timestamp | TC-14, TC-15 | Partially verified |
| FR-17 | Decision-support disclaimer | test_prediction_api_saves_model_response_and_returns_it_in_history | API notice verified with simulated model. UI verification pending. |
| FR-18 | Prediction history and persistence | TC-12, TC-13, TC-16, TC-17 | API tests passed with simulated model |
| FR-20 | Individual prediction explanation | Real-model integration tests | Passed after regression (DEF-01) |
| NFR-16 | Automated testing | GitHub Actions workflow | Implemented and verified |

### Additional Test Coverage

| Test ID | Test Function | Status |
|---|---|---|
| TC-08 | test_prediction_for_nonexistent_student | Passed |
| TC-09 | test_prediction_without_authentication | Passed |
| TC-16 | test_failed_prediction_preserves_existing_history | Passed |
| TC-17 | test_repeated_predictions_preserve_history | Passed |

### Defect Traceability

| Defect ID | Related Requirement | Description | Status |
|---|---|---|---|
| DEF-01 | FR-20 | SHAP probability reconstruction failure | Resolved and verified |
| DEF-02 | FR-13 | Real-model prediction returns HTTP 503 | Resolved and verified |

### Verification Evidence

- [Prediction Test Plan](v0.2.0_prediction_test_plan.md)
- [Integration Test Report](v0.2.0_integration_test_report.md)
- [API Tests](../tests/test_api.py)
- [Predictor Tests](../tests/test_predictor.py)
- [Preprocessing Tests](../tests/test_preprocessing.py)
- [Updated Sequence Diagram](../uml/sequences/07_request_outcome_estimate.drawio)
- [GitHub Actions Test Run](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51650236758)

### Initial verification results

32 automated tests were executed, with 30 passing and 2 failing.
The recorded pass rate was 93.75%.

The [regression run](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51799308286) verified the fixes for DEF-01 and DEF-02.

## v0.3.0 – Explainability Validation Evidence

**Responsible member:** Randa Taji – Member 4

### Additional Integration Test Coverage

| Test ID | Requirement | Validation Scenario | Status |
|---------|-------------|---------------------|--------|
| EXP-01 | FR-20 | Verify explanation isolation between students | Passed |
| EXP-02 | FR-18, FR-20 | Verify historical explanation preservation | Passed |
| EXP-03 | FR-20 | Verify latest prediction explanation retrieval | Passed |
| EXP-04 | FR-20 | Verify complete non-causation disclaimer | Passed |

### Regression Testing

The initial execution recorded 49 passed tests and one failure.
The failure was caused by missing explanation method metadata
in the EXP-03 test fixture.

Following correction, the automated validation workflow
completed successfully.

### Verification Evidence

- [Explainability Validation Report](v0.3.0_explainability_validation_report.md)
- [API Integration Tests](../tests/test_api.py)
- [Dashboard Tests](../tests/test_dashboard_frontend.py)
- [Explainability Tests](../tests/test_explainability.py)
- [Updated Class Diagram](../uml/class_diagram.drawio)
- [Updated Sequence Diagram](../uml/sequences/17_generate_prediction_explanation.drawio)
- [Automated Testing Workflow](../.github/workflows/explainability-tests.yml)
- [Successful Regression Test](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51818312248)

## v0.5.0 – Administration and Reporting Validation

**Responsible member:** Randa Taji – Member 4

### Requirements Verification

| Requirement | Description | Test References | Status |
|-------------|-------------|-----------------|--------|
| FR-01 | User authentication | ADM-01, ADM-03 | Passed |
| FR-02 | Role-based access | ADM-02, ADM-03 | Passed |
| FR-25 | Audit recording | ADM-05 | Role-change scenario passed |
| FR-26 | View audit log | ADM-02, ADM-05 | Passed |
| FR-27 | Cohort reports | ADM-04, ADM-06 | Passed |
| FR-28 | CSV report export | ADM-03, ADM-06 | Passed |
| FR-29 | User account management | ADM-01, ADM-02, ADM-05 | Passed |
| NFR-16 | Automated testing | GitHub Actions | Passed |

### Additional Integration Test Cases

| Test ID | Validation Scenario | Result |
|---------|---------------------|--------|
| ADM-01 | Existing sessions rejected after deactivation | Passed |
| ADM-02 | Immediate role permission updates | Passed |
| ADM-03 | Unauthorized CSV export prevention | Passed |
| ADM-04 | Empty cohort report handling | Passed |
| ADM-05 | Audit log accuracy and traceability | Passed |
| ADM-06 | Filtered CSV and report consistency | Passed |

### Automated Testing Results

| Metric | Result |
|--------|--------|
| Total tests | 186 |
| Passed | 186 |
| Failed | 0 |
| Pass rate | 100% |
| Overall statement coverage | 74% |
| Administration module coverage | 93% |
| Warnings | 307 |

### Supporting Evidence

- [Administration Tests](../tests/test_administration.py)
- [Deployment Diagram](../uml/deployment_diagram.puml)
- [Data Flow Diagram](../uml/data_flow_diagram.puml)
- [Automated Testing Workflow](../.github/workflows/tests.yml)
- [Successful GitHub Actions Run](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52549263450)
- [Administration Test Report](https://github.com/zeinalmajaly/SE-GP02/blob/main/docs/v0.5.0_administration_test_report.md)

### Verification Summary

All six additional administration integration tests passed.
The complete automated test suite completed successfully.

Database resource warnings and remaining coverage gaps
are recorded for final release preparation.
