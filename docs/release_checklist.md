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
- [ ] Candidate base 7e3c46f confirmed. Review the three reproduction skips with the ML owner.
- [ ] Run the clean setup on Windows and retain the output. Verify the browser follow-up lifecycle, Administrator report, downloaded CSV and audit event.
- [ ] Resolve the [open findings](release_review.md), confirm the requirements scope, check remaining diagrams and record genuine human reviews.
- [ ] After changes, rerun `python -m pytest tests -q -rs --cov=src --cov-report=term-missing` in the environment. Save results with the commit ID.
- [ ] Get team review of the README, author aliases, final report, contribution counts and AI disclosures. Rename the approved report se_report_group_02.pdf.
- [ ] Verify the final commit in GitHub Actions. Agree on the release owner before tagging that exact commit v1.0.0.
