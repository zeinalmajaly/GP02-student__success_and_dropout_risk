# Release review at 7e3c46f

## Defect register

| ID | Evidence and effect | Retest before closure |
|---|---|---|
| INT-01 | After a new prediction at 12:27 the selector offered only 12:22. SQLite contained both. Navigation restored both choices. The dashboard fetched history before the create request. An Advisor could review the older estimate. | Add the saved response to the displayed history and select its ID. Create two estimates, check the new option immediately and verify the older review is unchanged. |
| INT-02 | The dashboard showed 122/20. [UCI](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) specifies 0–200 for previous qualification grade. | Show 122/200 for STU0001. Keep the stored feature and model input unchanged. |
| INT-03 | FR-07 includes enrollment attributes and latest predicted outcome. The student list exposes course and actual outcome. | Confirm scope with the team. Implement and test missing filters if retained. |
| INT-04 | NFR-01 calls for Advisor access to reports within three clicks. Cohort reports are Administrator-only. | Clarify the intended report and role with the team. Preserve access controls. |

These IDs are separate from the resolved v0.2.0 defects. The dashboard patch is a proposal with a passing candidate regression run and incomplete browser verification.

## Preview environment

INT-05: After successful login, requests went to port 8000 while the test API used a temporary port. The API address field uses the same session key as application state and is only rendered before login. Check whether Streamlit clears it on navigation. Verify the default and custom port paths before assigning the cause.
