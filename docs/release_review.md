# Release review

## Defect register

| ID | Evidence and effect | Retest before closure |
|---|---|---|
| INT-01 | After a new prediction the selector could omit the newly saved prediction while the backend history contained it. | Resolved: the dashboard now merges the successful saved response into the session history before rendering the review selector. Regression coverage verifies the new prediction ID is immediately selectable. |
| INT-02 | The dashboard showed 122/20. [UCI](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) specifies 0–200 for previous qualification grade. | Resolved: the Student Profile and Student Prediction displays use `122 / 200`-style grading, while stored feature and model input remain unchanged. |
| INT-03 | FR-07 includes enrollment attributes and latest predicted outcome. The student list exposed course and actual outcome only. | Partially resolved: latest predicted outcome is now an API/UI filter. Arbitrary enrollment attribute filters are not implemented because no approved attribute/value contract is specified; course and actual outcome filters remain supported. |
| INT-04 | NFR-01 calls for consistent navigation and the release review considered report access. Cohort reports are Administrator-only. | Proposed clarification pending requirements review: the three-click/usability requirement applies to each role's authorized pages. Advisors are denied Administrator-only reports, while Administrators retain reports in the sidebar. |

These IDs are separate from the resolved v0.2.0 defects. The earlier Colab preview stopped after login. Later [Windows checks](v1.0.0_integration_results.md#final-local-browser-verification) confirmed the grade and review selector fixes.

## Preview environment

INT-05: After successful login, preview requests can target the wrong temporary port if the API address field was not changed to the actual preview port. The address is retained across sign-out and login to avoid losing a valid custom configuration. The 8000 default is used unless the user changes the API base URL before login. The clean local demo verified sign-out, re-login, API base 127.0.0.1:8000 and successful dashboard/API calls.
