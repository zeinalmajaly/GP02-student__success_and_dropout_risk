# Release review

## Defect register

| ID | Evidence and effect | Retest before closure |
|---|---|---|
| INT-01 | The selector could retain the older review after generation. | The working tree explicitly selects the saved ID, distinguishes same-time labels and warns when reviewing another estimate. Two consecutive results are tested. |
| INT-02 | The prediction page on d3ad9bd still showed 122 / 20. | The profile and prediction page now use one formatter for the [UCI 0–200 scale](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success). Raw grades are unchanged. |
| INT-03 | FR-07 lacked enrollment filtering. | Attendance schedule and scholarship status combine with search, course, actual outcome and latest predicted outcome. |
| INT-04 | NFR-01 conflicted with the permissions table. | The three-click rule applies to authorized features. Both roles see aggregate risk. Only Administrators may read or export cohort reports. |
| INT-05 | Streamlit removed the address widget state after navigation. | A separate session value preserves the configured address across pages and sign-out within the same session. |

See [working-tree verification](dashboard_verification.md). These corrections supersede earlier closure claims. They are not in the existing v1.0.0 tag.
