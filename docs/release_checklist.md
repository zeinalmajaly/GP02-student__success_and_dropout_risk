# Integrated release checklist

## Clean Windows demo

For a new database, download [UCI dataset 697](https://archive.ics.uci.edu/dataset/697/predict%2Bstudents%2Bdropout%2Band%2Bacademic%2Bsuccess) and extract `data.csv` to `data/raw/data.csv` before running the commands below. Keep the CSV local. If the dashboard already shows 4,424 records, skip the import. Use a fresh database when switching from the sample to avoid mixing synthetic IDs or saved estimates. Check the unfiltered dashboard for 4,424 students, including 1,421 Dropout, 794 Enrolled and 2,209 Graduate. Risk counts depend on saved estimates.

Use a fresh checkout and Python 3.13 x64. From the root in PowerShell, run the following once for a new local demo database. Keep both terminals in the same checkout. Use unique demo passwords when prompted. Use the repository's trusted model only.

```powershell
py -3.13 -m venv .venv-release
$python = ".\.venv-release\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt -c constraints-win-py313.txt
& $python -m pip check
& $python -m src.scripts.create_user --email advisor@example.com --name "Demo Advisor" --role Advisor
& $python -m src.scripts.create_user --email admin@example.com --name "Demo Admin" --role Administrator
& $python -m src.scripts.load_dataset --input data/raw/data.csv
& $python -m src.ml.publish --metadata models/student-outcome-v0.2.0/metadata.json
& $python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

In the second terminal run the dashboard. Open http://127.0.0.1:8501 and verify the API at http://127.0.0.1:8000/health. For later runs start only the two services. Do not republish an existing version.

```powershell
.\.venv-release\Scripts\python.exe -m streamlit run src/dashboard/app.py --server.address 127.0.0.1
```

## Evidence and gates

- [x] Record the two [regression runs](v1.0.0_integration_results.md) and 24 separate checks.
- [x] Confirm the Advisor flow through override and the original prediction in SQLite.
- [x] Match model and background SHA-256 digests and compare global SHAP results. See [artifact verification](testing.md#artifact-verification).
- [x] Run the clean setup on Windows and retain the output. The earlier sample-based demo imported 99 records and registered the model. Browser checks covered follow-up creation and the transition to In progress, cohort reporting, CSV download, audit filters, the user management page and model information.
- [x] Verify the [release fixes](release_review.md) for new prediction selection, the 122/200 grade display, latest prediction filtering and API address retention. See [browser checks](dashboard_verification.md). Advisor comprehension still requires human verification.
- [x] Rerun the [full suite](testing.md#release-audit-evidence) against 527d29d with both reproduction directories. All 272 tests passed with 8 warnings and 74% statement coverage.
- [x] Match all 47 primary traceability rows to their requirement titles and descriptions. FR-19 keeps acceptance as an additional implementation capability.
- [x] Pair all 33 editable diagram and mock-up sources with [PNG renders](../uml/README.md), including sequences 08 and 17.
- [x] Check 218 commits and associated GitHub logins at 527d29d. See [contributions](testing.md#contribution-counts).
- [ ] Confirm the approved submission SHA and the two Zein accounts with the team. Recount after any change to that revision.
- [x] Run [usability regressions](testing.md#release-audit-evidence) and document [browser checks](dashboard_verification.md). 285 tests passed with 79% coverage and zero warnings.
- [ ] Obtain independent Advisor feedback, clean-machine startup evidence and team accessibility review. See [verification limits](dashboard_verification.md).
- [ ] Disclose the missing v0.5.0-design checkpoint, late design milestones and incomplete pre-merge CI evidence. Retrospective mock-ups do not prove historical completion.
- [ ] Verify CI on the approved revision and agree how to handle the existing tag without rewriting history.
- [ ] Get team review of the README, author aliases, final report, contribution counts and AI disclosures. Review `docs/se_report_group_02.pdf`, `docs/report.md`, and the styled Member 2 PDF `docs/member2_ml_v1.0.0.pdf`.
- [x] Confirm [GitHub Actions](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52786694753) passed at f4317f1.
- [x] Locate the existing v1.0.0 tag at 441d334. It predates the [dashboard corrections](dashboard_verification.md).
- [ ] Confirm team approval and agree which report to submit. The current ten-page PDF differs from the tagged three-page copy. Both lack the mandatory README first page. Correct the report and check it against the approved README. Record the approved revision with the release owner.
