# Dashboard verification, 31 December 2026

## Usability and accessibility follow-up

The working tree based on `ea0aff2` was exercised with a copy of the local demonstration database. See the [user guide](user_guide.md), [per-screen observations](browser_checks.csv), [repeatable browser test](../tests/browser_dashboard.py) and [form regressions](../tests/test_dashboard_usability.py). Earlier checks below remain historical evidence.

### Browser coverage

The initial matrix contains 120 observations. Each browser used light and dark themes at 1366 and 360 CSS pixels wide. Chrome 159.0.8154.113, Edge 159.0.4402.78 and Firefox 162.0.1 exercised Administrator login, dashboard, student list, profile, cohort reports, audit log, user management and model information. Firefox additionally exercised Advisor login, dashboard, list, profile, generated prediction and expanded forms. Twelve targeted Firefox observations cover profile, prediction and forms after corrections. Resize checks started on desktop. They do not establish a complete mobile-only journey.

- **Page checks.** axe ran WCAG 2.0 and 2.1 A and AA rules. No JavaScript page exceptions or browser console errors or warnings were logged in the 120 observations. The server separately logged a Windows connection reset during browser testing. No main content area exceeded its viewport width. The script compared visible SVG text bounds to chart bounds and checked button text and metric widths. These checks cannot detect every possible overlap.
- **Corrections.** A preliminary narrow-screen pass found a clipped importance value, feature and axis title. Feature ticks now wrap and use additional vertical space. Firefox then detected a truncated long course name on desktop and a dark-theme contrast violation in the saved prediction message. The course uses wrapping text and the confirmation now has explicit colors and a status role. All 12 targeted retests had zero axe violations, incomplete rules, clipped metrics and chart label overflows.
- **Contrast and collisions.** Edge checked 99 dashboard and 21 report SVG text elements per theme and size against the page background or pie segment, including ticks and legends. Minimum measured contrast was 8.85 to 1 rounded. Firefox measured 28 prediction text elements per view, with minimum contrast of 13.72 to 1 in light and 15.20 to 1 in dark. No measured text boxes overlapped by more than two pixels on both axes. Counts vary with the data. The check does not assess hovered chart tooltips.
- **Manual checks.** axe marked some chart labels, grid headers and one mobile selection control inconclusive. The chart checks above supplement axe. The selection issue did not recur on retest. Edge reported zero-size accessibility headers for the canvas grid. Verify the visible canvas text and screen-reader experience separately. A clean automated result does not certify WCAG conformance.
- **Interaction checks.** Edge used Tab and Enter through sign-in, student navigation, paging, empty search and report preparation. It checked the login focus outline, Next hover change, disabled Previous and selected navigation style. The CSV download was activated directly by the browser driver. AppTest also exercised account creation and deactivation, role restrictions, duplicate assignee names, follow-up submission and update, audit paging, filter errors, empty reports and export invalidation. The existing frontend suite covers review actions and failed predictions. These are sampled workflows, with API doubles for form tests.

### Repeat the Edge check

Start the API and dashboard against an isolated demo database with multiple student pages and at least one report row. Set the dashboard's STUDENT_SUCCESS_API_URL to that API. Use an environment with Playwright for Python and installed Edge. Set QA_DASHBOARD_URL, QA_ADMIN_EMAIL and QA_ADMIN_PASSWORD privately for the process. Run `python tests/browser_dashboard.py`. The script signs in, changes filters, and downloads a temporary CSV. Keep test secrets out of version control. The browser test is separate from pytest.

### Representative review still required

Recruit an Advisor and an Administrator who perform comparable work. Give them synthetic records, no answer key and a keyboard. Have each sign in, locate a specified student and describe what is shown. Ask the Advisor to interpret an explanation, distinguish saved and new predictions, review one and assign a follow-up. Ask the Administrator to find a duplicate-name account by ID, filter a cohort, download the CSV and locate an audit event. Ask both to recover from an empty search and report any obscured focus, small text or unclear feedback.

Record date, role, browser, viewport, theme, assistive technology, task completion without help, errors, exact feedback, severity, correction and retest outcome. Remove identifying details. Include the explanation questions under NFR-09 below. No human review or approval has been recorded for this pass.

## Earlier dashboard verification

Working tree based on `d3ad9bd`. These changes have no release tag. The [review register](release_review.md) describes the earlier defects. Browser checks used an isolated copy of the audit database with 4,424 synthetic student identities, the retained student-outcome-v0.2.0 model, a local Uvicorn API on port 19402 and Streamlit on 19501. No production records or model artifacts were changed.

## Regression suite

Windows 11, CPython 3.13.0, pinned dependencies, isolated SQLite database and both reproduction directories enabled. The command was `python -m pytest tests -v --tb=short -p no:cacheprovider --basetemp <private-directory>`. Result — 272 passed, 8 warnings in 166.78s (0:02:46). No skips, errors or failures.

## Functional checks

- **FR-07**. Daytime attendance with a scholarship matched 1,035 students in all three browsers. The API test also combines an evening student with a course and scholarship, verifies exclusions and missing fields and rejects unknown options. Course choices come from one protected query instead of fetching every student page.
- **FR-09**. Both roles see summary counts and a chart for High, Medium and Low, with a separate Not assessed count. Invalid predictions are flagged. Counts reuse the cohort logic and the original latest outcome. The Advisor cannot retrieve individual report rows through the dashboard summary or use the Administrator report endpoint.
- **FR-17**. Results and review cards call the shared decision-support notice even when the stored response lacks a notice. History uses the same notice above the table. The dashboard and cohort views already include it. The CSV contract is unchanged.
- **Regression checks**. STU0001 displays 122 / 200 on the profile and prediction pages. The login URL overrode a different environment default and survived navigation and sign-out in the same session. The UI test generates two estimates with identical times, asserts distinct display choices and checks that the second ID becomes the review target.
- **NFR-01**. The sidebar links directly to role-authorized areas. Predictions & Follow-Ups opens the student selector. Opening it and choosing a student exposes stored explanations and follow-ups. Report access remains Administrator-only under section 4. The click limit concerns reaching a feature, not submitting a form.

## Browser results

Each time below is one observed navigation in seconds, including the browser action, waiting for page-specific content and two animation frames. Dashboard means returning to the dashboard until Outcome counts appeared. Records means opening the list until the 4,424 count appeared. Search means applying STU0001 until one match appeared. Profile means opening the selected record until the workflow link appeared. Startup and login are separate. These are demonstration samples, not latency guarantees.

| Desktop browser | Role | Dashboard | Records | Search | Profile |
|---|---|---:|---:|---:|---:|
| Firefox 162.0.1 | Advisor | 1.165 | 0.458 | 0.262 | 0.357 |
| Firefox 162.0.1 | Administrator | 0.675 | 0.499 | 0.254 | 0.398 |
| Chrome 159.0.8154.113 | Advisor | 0.861 | 0.270 | 0.244 | 0.242 |
| Chrome 159.0.8154.113 | Administrator | 0.881 | 0.199 | 0.183 | 0.257 |
| Edge 159.0.4402.78 | Advisor | 0.836 | 0.259 | 0.248 | 0.173 |
| Edge 159.0.4402.78 | Administrator | 0.875 | 0.256 | 0.180 | 0.245 |

All samples met NFR-02's three-second limit. NFR-13 checks covered both roles in all three browsers, including Advisor prediction generation and Administrator page navigation. Playwright used real headless desktop engines with a 1366 × 900 viewport. The Advisor runs used light mode and the Administrator runs used dark mode.

For NFR-14, Firefox axe scans with WCAG 2.0 and 2.1 A/AA tags reported zero violations on the sampled Advisor login, home, records, profile and prediction views and Administrator login, home, records, profile, cohort, audit, user and model pages. Keyboard checks included Tab between credential fields, typing, opening and selecting a student by arrow keys, and Enter for navigation, filtering and generation. Some steps used programmatic focus or clicks. An additional dark-mode Advisor run observed successive selections #7 and #8 with different IDs, then one warning upon selecting an earlier estimate. The expanded forms, review, and 390 × 844 prediction view also returned zero axe violations. No full keyboard-only, assistive technology or WCAG conformance claim is made.

## Historical CI evidence for NFR-16

Compared all 113 public Actions runs returned on 31 December with the exact final head commits of the eight merged PRs. Times below are UTC, using the run's updated time and the PR's merged time. A passing run on an integration branch does not establish that every implementation change passed before merge.

| PR | Head | Merged | Evidence |
|---|---|---|---|
| [1](https://github.com/zeinalmajaly/SE-GP02/pull/1), [2](https://github.com/zeinalmajaly/SE-GP02/pull/2), [3](https://github.com/zeinalmajaly/SE-GP02/pull/3), [4](https://github.com/zeinalmajaly/SE-GP02/pull/4) | 2fd2b3a, 12a8303, c87c09c, 7a16f9d | Nov 21 through Dec 18 | No matching run in returned history. |
| [5](https://github.com/zeinalmajaly/SE-GP02/pull/5) | a1d127b | Dec 28 07:58:06 | [Run 1](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52252197735) and [run 2](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52252188577) failed, updated at 07:58:27 and 07:58:31. |
| [6](https://github.com/zeinalmajaly/SE-GP02/pull/6) | 1fe784a | Dec 28 08:14:22 | [Prediction integration passed](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51799611979) Dec 25 14:28:21. |
| [7](https://github.com/zeinalmajaly/SE-GP02/pull/7) | c161cb7 | Dec 28 08:14:22 | [Explanation validation passed](https://github.com/zeinalmajaly/SE-GP02/actions/runs/51820252867) Dec 25 17:15:29. |
| [8](https://github.com/zeinalmajaly/SE-GP02/pull/8) | 681c637 | Dec 29 15:43:50 | [Automated tests passed](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52554911138) Dec 29 15:41:57. |

Successful runs also exist for the commits tagged [v0.4.0](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52315372144), [v0.5.0](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52554495549) and [v1.0.0](https://github.com/zeinalmajaly/SE-GP02/actions/runs/52781615780). The historical pre-merge requirement remains only partially evidenced.

## Checks requiring independent evidence

- **NFR-09**. A representative Advisor should examine a saved example and explain the predicted class, what a positive or negative contribution means, why it does not imply causation, and who decides whether to act. Record the role, date, misunderstood wording, changes and retest. No Advisor feedback was available for this run.
- **NFR-17**. On a separate clean Windows host, follow the [clean demo procedure](release_checklist.md), use a new database and record the revision, OS, Python version, pip check, test output and both role sign-ins. The existing pinned Windows environment and hosted CI do not independently establish a clean demonstration of this uncommitted revision.
