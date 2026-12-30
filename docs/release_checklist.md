# Integrated release checklist

## Clean Windows demo

Use a fresh checkout and Python 3.13 x64. From the root in PowerShell, run the following once for a new local demo database. Keep both terminals in the same checkout. Use unique demo passwords when prompted. Use the repository's trusted model only.

```powershell
py -3.13 -m venv .venv-release
$python = ".\.venv-release\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt -c constraints-win-py313.txt
& $python -m pip check
& $python -m src.scripts.create_user --email advisor@example.com --name "Demo Advisor" --role Advisor
& $python -m src.scripts.create_user --email admin@example.com --name "Demo Admin" --role Administrator
& $python -m src.scripts.load_dataset --input data/sample/sample_students.csv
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
- [ ] Candidate reproduction SHA/SHAP comparison completed; 3.13 exact artifact and artifact-plus-global comparison remain pending on the available 3.14 host.
- [x] Run the clean setup on Windows and retain the output. The fresh demo imported 99 records, registered the model, and browser follow-up lifecycle, Administrator report, CSV prepare/download, audit filter, user creation and model-information review were exercised.
- [x] Resolve the code [open findings](release_review.md): immediate review selector insertion, 122/200 grade display, latest-predicted-outcome filtering and retained API base behavior are implemented and tested. Team scope confirmation and genuine human reviews remain the remaining approval item.
- [ ] After changes, rerun `python -m pytest tests -q -rs --cov=src --cov-report=term-missing` in the environment. Save results with the commit ID.
- [ ] Get team review of the README, author aliases, final report, contribution counts and AI disclosures. Review `docs/se_report_group_02.pdf`, `docs/report.md`, and the styled Member 2 PDF `docs/member2_ml_v1.0.0.pdf`.
- [x] Verify the final commit in GitHub Actions. Automated Tests run 55 completed successfully for commit `af646c0`.
- [ ] Record genuine human team approval and release-owner agreement before tagging the exact final commit v1.0.0.
