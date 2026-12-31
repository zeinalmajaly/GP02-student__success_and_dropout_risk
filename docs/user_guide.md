# Student Success dashboard user guide

Use this guide with the SE-GP02 demonstration. The data uses synthetic student names. Keep credentials, notes and exported files private. Use the estimates to start a conversation with a student. A person must decide whether any intervention is appropriate.

## Sign in and find your way

1. Open the dashboard address supplied by your team, usually http://localhost:8501. On a narrow screen, expand the sidebar to reach navigation and connection settings.
2. Check **API base URL** before entering credentials. The local default is http://127.0.0.1:8000. Use only the trusted API address supplied by the operator. Press Enter after editing it.
3. Enter your account email and password and choose **Login**. If the page reports a connection problem, confirm that the API and dashboard are running. For an expired session, sign in again.
4. Use Tab and Shift+Tab to move between controls. Enter activates a focused button. In a selection field type to narrow choices, use the arrow keys and Enter to choose, and Escape to close. Use Space for checkboxes. Scroll within wide data grids to reach additional columns.
5. Choose **Sign out** when finished. Check that the login page returns before leaving a shared machine.

| Task | Advisor | Administrator |
| --- | --- | --- |
| View dashboard, students, model information and saved history | Yes | Yes |
| Generate and review estimates, create and update follow-ups | Yes | No |
| Manage accounts, inspect audit events, run and export cohort reports | No | Yes |

## Find a student

**Dashboard** shows recorded outcomes and aggregate risk counts. A recorded outcome describes the dataset. Risk comes from model estimates and some records have no usable estimate. Check counts alongside the chart colors.

Open **Student Records**. Enter a name or student ID, for example STU0001 in the full demo. Combine course, recorded outcome, predicted outcome, attendance and scholarship filters. Choose **Apply filters**. If the count is zero, clear the search, restore the All options and apply again. Use **Next** and **Previous** for additional pages.

Select the student and choose **Open selected profile**. Check the ID when names match. The profile groups demographics, enrollment and academic performance. Previous qualification grades use a 200-point scale. Course names retain the original code in parentheses. A code without a name has no matching display label. The source is the [UCI data dictionary](https://archive.ics.uci.edu/dataset/697/predict%2Bstudents%2Bdropout%2Band%2Bacademic%2Bsuccess).

## Interpret and review an estimate

1. From the profile choose **Open predictions and follow-ups**. Alternatively open **Predictions & Follow-Ups**, use **Search students** and select the correct ID.
2. Advisors can choose **Generate Prediction**. Wait for the saved confirmation. Check the student, generation time and model version before reviewing. If the request times out, check saved history before retrying.
3. Compare the probabilities for Dropout, Enrolled and Graduate. The most likely class is an estimate. The original predicted class determines the reporting label. Dropout maps to High, Enrolled to Medium and Graduate to Low. A positive contribution increases the explained class score relative to the baseline and a negative one reduces it. Neither establishes cause. Check the underlying record and seek context from the student.
4. Use **Model Information** to inspect the version, limitations and evaluation. Global importance summarizes model behavior across records. It cannot explain one particular student on its own.
5. Under **Prediction to review**, check the selected estimate. A different selection can show an earlier review. Accept the original estimate, override it by choosing a human-reviewed outcome and giving a reason, or dismiss it with a reason. Treat the decision as final. The saved estimate stays intact. If another reviewer acted first, reload the history.
6. **Clear session history** clears the temporary list when no student is selected. Reopen the student's history to see saved records.

## Track support work

Expand **Create a follow-up**. Enter an action type, a note and a due date. Search active staff by name or ID, checking the number when names match. Link a prediction if relevant. Select **Create follow-up** and check the confirmation and history before creating another.

Expand an existing action to inspect its notes. Add a note, choose the next status, or do both and select **Save follow-up update**. The progression is Open → In progress → Resolved → Closed. Closed actions have no further transition. A historical ID can remain visible when a name is unavailable.

## Administrator tasks

- **Cohort Reports** updates when you change course or risk level. Assessment counts describe the course before the risk filter. The rows and outcome charts use both filters. Check the filters, choose **Prepare filtered CSV**, then **Download CSV**. Changing filters requires a fresh export. The file contains course codes and prediction timestamps, and omits follow-up status. Store it in an approved location.
- **User Management** creates accounts with a full name, unique email, temporary password of at least eight characters and a role. Share credentials through an approved private channel. For existing accounts, search by email, name or ID. Check role and status, leave unrelated fields at **No change**, confirm and save. You cannot deactivate your own administrator account. This screen does not reset passwords.
- **Audit Log** accepts exact action and target-type filters. Apply the filters and page through the results. Check the actor, target and timestamp. Remove filters if an expected event is missing.

## Recovery and accessibility

Wait for loading indicators to clear before submitting again. An unavailable chart or failed request does not establish a zero count. If access is denied, ask the administrator to check your role. If an error persists, report the page, browser, theme, screen width, action and message. Omit passwords, tokens and personal details. If a chart is hard to read, use the accompanying counts and values. Report any control you cannot reach by keyboard.
