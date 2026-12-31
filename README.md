# README | AI Student Success and Dropout-Risk Support System

## 1. Group Information

Group 02 (SE-GP02) | Software Engineering (CS13477), Fall 2026 | Dr. Samer El Kababji

Ahmed Sabri (20230018) and Zein Al-Majali (20230185)
Nicole Ansara (20230273) and Randa Taji (20230391)

## 2. Project Overview

Advisors use the dashboard to identify students who may need support, inspect the factors behind an estimate and record follow-up actions. The Advisor makes the final decision.

The prototype uses Python, Streamlit, FastAPI, SQLite, scikit-learn and SHAP.
See the [project guide](PROJECT_GUIDE.md) for setup and testing and the [user guide](docs/user_guide.md) for dashboard tasks.

## 3. Architecture and Diagrams

The [diagram index](uml/README.md) links each diagram to its editable source and rendered image.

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

[Contribution counts](docs/testing.md) include merges through commit 527d29d (218 commits).

- Ahmed Sabri (49) designed the architecture, API and database and worked on the report.
- Zein Al-Majali (66) set up the repository, prepared data and evaluated models and explanations.
- Nicole Ansara (16) planned increments, tracked requirements and built and tested the dashboard.
- Randa Taji (87) developed use cases, UML, integration tests, CI and release checks.
