# README | AI Student Success and Dropout-Risk Support System

## 1. Group Information

Group 02 (SE-GP02) | Software Engineering (CS13477), Fall 2026 | Dr. Samer El Kababji

Ahmed Sabri (20230018) and Zein Al-Majali (20230185)
Nicole Ansara (20230273) and Randa Taji (20230391)

## 2. Project Overview

Advisors use the dashboard to identify students who may need support, inspect the factors behind an estimate and record follow-up actions. The Advisor makes the final decision.

The prototype uses Python, Streamlit, FastAPI, SQLite, scikit-learn and SHAP.
See the [project guide](../PROJECT_GUIDE.md) for setup and testing and the [user guide](user_guide.md) for dashboard tasks.

## 3. Architecture and Diagrams

The [diagram index](../uml/README.md) links each diagram to its editable source and rendered image.

- C4 context and container diagrams show users, services and storage.
- Deployment and data flow diagrams trace requests, student records and model files.
- The ERD and class diagram describe database relationships and application components.
- Use case and sequence diagrams trace sign-in, predictions, reviews and reporting.
- Activity and state diagrams show how Advisors track follow-ups through closure.

## 4. Repository Structure

- src/ contains the API, dashboard, database, authentication, model code and import tools.
- data/ contains sample records and local data. models/ holds model artifacts and metrics.
- docs/ contains the report and verification evidence. uml/ contains diagrams and mock-ups.
- tests/ contains automated checks. prompts/ records AI-assisted development.

## 5. Incremental Development

- v0.1.0 introduced sign-in, data import, student profiles and the outcome dashboard.
- v0.2.0 added outcome prediction and saved prediction history.
- v0.3.0 added individual SHAP explanations and global feature importance.
- v0.4.0 added Advisor reviews, overrides, dismissals and follow-up tracking.
- v0.5.0 added account administration, audit logs, cohort reports and CSV export.
- v1.0.0 integrated the workflows and documented release testing.

## 6. Contributions

[Contribution counts](testing.md) include merges through commit 527d29d (218 commits).

- Ahmed Sabri (49) designed the architecture, API and database and worked on the report.
- Zein Al-Majali (66) set up the repository, prepared data and evaluated models and explanations.
- Nicole Ansara (16) planned increments, tracked requirements and built and tested the dashboard.
- Randa Taji (87) developed use cases, UML, integration tests, CI and release checks.

<div style="page-break-after: always"></div>

<!-- Member 2 contribution begins. Report editor: keep the README first, place this
chapter after architecture and before overall system testing. Cross-reference the
backend prediction history, dashboard model-information view and QA evidence.
The four ML pages can also be inserted from member2_ml_v1.0.0.pdf. Use one copy.
Other members can add their sections outside these markers. -->

## Machine learning for student outcome review

**Application v1.0.0 retains model `student-outcome-v0.2.0`.** At the end of the first semester, the model estimates whether a student will be recorded as Dropout, Enrolled or Graduate. An advisor sees the original estimate, three class probabilities and an explanation. The estimate supports human review. It does not make a decision about the student.

### Dataset and prediction timing

The project uses *Predict Students' Dropout and Academic Success*, UCI Machine Learning Repository dataset 697. The local CSV contains 4,424 historical records from one higher-education setting, 36 source features and one outcome label. Validation found no missing cells or duplicate source records. The importer assigns synthetic names and IDs for the demonstration.

| Recorded outcome | Records | Share |
|---|---:|---:|
| Dropout | 1,421 | 32.1% |
| Enrolled | 794 | 17.9% |
| Graduate | 2,209 | 49.9% |

Enrolled is the smallest class. A model can achieve high overall accuracy while missing many students in this group. For that reason, the team selected the model using macro-F1, which gives each class equal weight, and examined recall separately for each outcome.

### Preventing leakage and handling sensitive fields

The ordered allowlist in `src/ml/preprocessing.py` keeps 26 inputs. They cover enrollment, prior qualifications, first-semester academic results and economic context. All six second-semester variables fall after the prediction point. The model also excludes gender, nationality, marital status and age at enrollment. The target, stored outcomes, identifiers, synthetic names and advisor actions never enter the fitted feature matrix.

The first-semester cutoff is a design assumption. A historical row cannot establish when every field became available. Before using the model in another setting, verify the availability of each input at prediction time.

### Preprocessing

A single scikit-learn pipeline saves the fitted transformations with the classifier. Numeric inputs use median imputation and standardization. Categorical codes use most-frequent imputation and one-hot encoding with unseen categories ignored. Binary indicators use most-frequent imputation and retain their zero or one values. The service requires all 26 columns and at least one observed value. It rejects invalid numeric and binary values. Partial missingness uses the saved imputers.

**Source and attribution.** Valentim Realinho, Mónica Vieira Martins, Jorge Machado and Luís Baptista (2021). *Predict Students' Dropout and Academic Success*. UCI Machine Learning Repository, [doi.org/10.24432/C5MC89](https://doi.org/10.24432/C5MC89). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Project adaptations include feature selection, encoding and synthetic demonstration identities.

<!-- ML page -->

### Training and model selection

Two stratified splits with seed 42 allocated 3,096 records to training, 664 to validation and **664 separate records to held-out testing**. Each candidate fitted its own preprocessing and classifier on the training partition. Selection used only validation predictions and labels. The test set played no part in fitting, choosing parameters or selecting the winner.

The Logistic Regression baseline used the lbfgs solver, C of 1.0 and a 2,000-iteration limit. The Random Forest used 300 trees, square-root feature sampling, at least two observations per leaf and balanced class weights within each bootstrap sample.

| Validation measure | Logistic Regression | Random Forest |
|---|---:|---:|
| Accuracy | 0.7410 | 0.7349 |
| Macro-F1 | 0.6575 | 0.6666 |
| Weighted F1 | 0.7270 | 0.7282 |
| Dropout recall | 0.7277 | 0.7089 |
| Enrolled recall | 0.3277 | 0.4034 |
| Graduate recall | 0.8976 | 0.8705 |

Random Forest won on macro-F1. It improved Enrolled recall by 7.6 percentage points, at the cost of lower Dropout and Graduate recall and slightly lower accuracy. The tie-breakers were higher Dropout recall, then Logistic Regression if both measures tied. Neither was needed.

### Held-out evaluation

The team refitted the selected pipeline on all 3,760 training and validation records. On the untouched test partition, it correctly classified 502 of 664 records. Accuracy was **75.60%**, macro-F1 **0.6807** and weighted F1 **0.7486**. Only the selected model received a final test evaluation.

| Actual outcome | Predicted Dropout | Predicted Enrolled | Predicted Graduate | Recall |
|---|---:|---:|---:|---:|
| Dropout | 164 | 29 | 21 | 76.64% |
| Enrolled | 31 | 45 | 43 | 37.82% |
| Graduate | 15 | 23 | 293 | 88.52% |

The model identified only **45 of 119 Enrolled cases**. It also predicted Graduate for 21 students whose recorded outcome was Dropout. These errors show why a Low risk label cannot rule out a need for support.

**Evaluation boundary.** The demonstration database can contain all 4,424 records, including records used during model development. Dashboard cohort distributions describe saved estimates and cannot establish independent model performance. Repeating the same split checks reproducibility. Performance at other institutions and on future cohorts remains unverified.

<!-- ML page -->

### Publishing, versioning and explanations

The v0.1.0 importer established synthetic records. In v0.2.0 the Advisor's `POST /students/{student_id}/predictions` request connected stored features to the fitted pipeline. Version 0.3.0 added SHAP, 0.4.0 separated human review from the estimate, and 0.5.0 added reporting. In v1.0.0 the API and dashboard resolve the same registered model.

Training creates a new immutable directory containing the fitted pipeline and metadata. Evaluation adds reports for that experiment. Publication is a separate SQLite registry operation. The publisher checks the model digest, evaluation, input and outcome schemas and SHAP companion. It runs a prediction and explanation before inserting a registry row. Failure leaves the previous selection intact.

Inference and the dashboard resolve the latest publication, breaking timestamp ties by model version ID. A prediction retains its version, time, class, probabilities and original explanation. Historical views request that specific version's performance, limitations and global importance. If matching evidence is missing, the view reports it as unavailable.

### Individual SHAP explanations

TreeExplainer uses the fitted forest's tree paths and raw class outputs. The service selects the predicted class by label and sums signed contributions from 209 transformed columns into 26 original features. It ranks these factors by absolute contribution. Positive and negative signs indicate movement above or below the class baseline. A factor describes how the model calculated an estimate and cannot establish a cause.

The baseline plus the contributions must reconstruct the predicted probability within an absolute error of 0.00001. The largest observed error across the 664 held-out rows was 5.84 × 10⁻¹¹. The versioned 100-row background confirms provenance and supplies a publication check. Tree-path-dependent SHAP uses the fitted tree distributions for computation.

### Global importance

For each test record and class, the calculation sums transformed contributions by source feature before taking absolute values. It then averages across records and weights the three classes equally. The highest mean absolute contributions were as follows.

| Source feature | Mean absolute contribution |
|---|---:|
| First-semester curricular units approved | 0.07117 |
| First-semester grade | 0.04454 |
| Tuition fees up to date | 0.03553 |

These ranks summarize the forest across the test cohort. An individual student's leading factors may differ. The rankings provide no evidence that changing a feature would change an outcome.

### Risk and prediction integrity

The latest original prediction determines the reporting group. **Dropout maps to High, Enrolled to Medium and Graduate to Low.** No prediction means Not assessed. Invalid probabilities are tracked separately. These groups use the predicted class without probability cutoffs. Advisor acceptance, override, dismissal and follow-up activity are recorded separately. They preserve the original prediction, explanation, version and model-based risk.

<!-- ML page -->

### Responsible use and release evidence

The application is a decision-support prototype for synthetic student profiles. Advisors should check the prediction date, available information, uncertainty and circumstances absent from the record. No estimate or risk group should automatically trigger an intervention, notification, sanction or eligibility decision.

Removing sensitive attributes cannot establish fairness. Financial and educational variables may still act as proxies. The evaluation did not establish subgroup fairness, probability calibration, prospective performance or the effectiveness of any intervention. A score of 0.8 therefore does not establish an 80% observed event rate among comparable students.

### Reproducing the results

1. From the repository root, create a fresh Python 3.13 environment. Install `requirements-dev.txt` with `constraints-win-py313.txt` and run `python -m pip check`. Use the original semicolon-delimited UCI CSV at `data/raw/data.csv` and compare its SHA-256 with the saved metadata.
2. Follow `docs/model_evaluation.md` to run `src.ml.train` and `src.ml.evaluate` with a fresh temporary root and separate version. Compare both validation reports and the winner's test report with the saved JSON. Keep the release directory unchanged.
3. Follow `docs/explainability_design.md` to run `src.ml.background`. Draw 100 rows without replacement from the ordered training and validation cohort using seed 42. Register the experiment only in a temporary database. Run `src.ml.global_importance` into a separate export directory.
4. Supply both reproduction directories as described in `docs/testing.md`. Run the full pytest suite, then run `python -m src.scripts.benchmark_prediction` separately from coverage collection.

Two isolated training runs reproduced the published scores, all three confusion matrices and the model checksum. Background regeneration reproduced the saved checksum. All 26 global ranks and 104 importance scores matched.

### Final regression and response time

On 29 December 2026, the fresh Windows 11 environment passed **232 tests** with zero failures, errors or skips and eight dependency warnings. Statement coverage was 77.1% for the ML package and 63% across the application source. A separate clean operating-system installation remains untested.

The warmed API benchmark used an Intel Core i5-10210U with 8 GB RAM. After three warm-ups, all 50 authenticated requests succeeded. Minimum, median, 95th percentile and maximum times were **0.384, 0.411, 0.485 and 0.527 seconds**. Each request included database lookup, validation, inference, SHAP reconstruction, persistence and response serialization. The slowest met NFR-03's five-second limit for the local single-client demonstration. Concurrent and remote performance remain unverified.

<!-- Member 2 contribution ends. -->
