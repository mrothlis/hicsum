# The LMS gradebook, and LTI 1.3 (planned)

Hicsum runs on its own: it doesn't need your learning management system
(LMS) to work. Instructors who want attendance in the LMS gradebook download
a file from Hicsum and import it. A deeper link through
[LTI 1.3](glossary.md#lti-13) is planned as an optional add-on and **is not
built yet**.

**Contents**

- [What works today](#what-works-today)
  - [Brightspace (D2L): a file for Grades, Import](#brightspace-d2l-a-file-for-grades-import)
  - [Check the gradebook file in a test course](#check-the-gradebook-file-in-a-test-course)
  - [Canvas, Moodle, Blackboard and others](#canvas-moodle-blackboard-and-others)
  - [Rosters from the LMS](#rosters-from-the-lms)
- [Why not the LMS's own attendance tool?](#why-not-the-lmss-own-attendance-tool)
- [Planned: LTI 1.3](#planned-lti-13)
  - [What it would add](#what-it-would-add)
  - [What your LMS administrator would be asked for](#what-your-lms-administrator-would-be-asked-for)
  - [Notes by LMS](#notes-by-lms)
- [What has been tested](#what-has-been-tested)

---

## What works today

### Brightspace (D2L): a file for Grades, Import

1. In Brightspace, create a numeric grade item, for example **Attendance**,
   out of 100 (for a percentage) or out of the number of class meetings (for
   points).
2. In Hicsum, make the section's **Grade item name** match it exactly
   (section **Settings**, under **Gradebook**).
3. Open **Report and export**, then the gradebook download: choose percentage
   or points, and Org Defined ID or Username, and download.
4. In Brightspace, open **Grades**, **Import**, and choose the file.

The file has an identifier column, one column named "*item* Points Grade",
and a last column named "End-of-Line Indicator" with `#` on every row, as
[D2L's grade import instructions](https://community.d2l.com/brightspace/kb/articles/3538-importing-grades)
describe. Dropped students are left out. Late marks count as the section's
**Late credit** (for example half a point); excused absences don't count
against the student.

Hicsum never changes a grade by itself. Whether attendance affects grades is
the instructor's decision under your campus's policies.

### Check the gradebook file in a test course

This format has been checked against D2L's documentation but **not yet
imported into a live Brightspace**. Identifiers are written as `#900123456`,
the way Brightspace's own exports write them so spreadsheets keep leading
zeros. Before a pilot, import one file into a test course and confirm it
works. If the import rejects the `#`, please
[open an issue](https://github.com/mrothlis/hicsum/issues).

### Canvas, Moodle, Blackboard and others

There is no ready-made gradebook file for these yet. Instructors can use the
section's full download (**Report and export**, CSV), which has each
student's ID, totals and percentage, and copy the column they need into the
LMS's own grade import template. A file for each of these LMSs is a good
first contribution: see [CONTRIBUTING](../CONTRIBUTING.md).

### Rosters from the LMS

Instructors can load their class from an LMS export: in Brightspace, a grades
export with Org Defined ID, Username, names and email. Any CSV with a student
ID column works, so exports from other LMSs usually do too. See
[Rosters](rosters.md).

---

## Why not the LMS's own attendance tool?

Several LMSs have an attendance tool of their own. Hicsum is for institutions
that want something those tools don't offer, such as rotating check-in codes
on a projector, optional safeguards against checking in for a friend, and
term-wide last-date-attended reports for administrators.

Hicsum can't fill in Brightspace's built-in Attendance tool for you: D2L
offers no API for writing to its attendance registers. So Hicsum replaces
that tool for the instructors who choose it, rather than feeding it.

---

## Planned: LTI 1.3

LTI 1.3 is the standard way for a tool to plug into an LMS. It is planned as
an **optional** add-on after version 1.0. Nothing in this section works yet;
it's here so your LMS team can see what would be asked of them and plan.

### What it would add

- **Launch from a course link.** A "Take attendance" link in each course that
  opens the right Hicsum section, already signed in.
- **Rosters from the LMS** (LTI Names and Role Provisioning Services), so
  instructors don't upload a file.
- **Scores to the gradebook** (LTI Assignment and Grade Services), so
  instructors don't import a file. Still only when the instructor chooses to.

### What your LMS administrator would be asked for

Registering an LTI 1.3 tool is done once by an LMS administrator, and usually
needs your campus's software review first. They would:

1. Register Hicsum as an LTI 1.3 tool, using a few addresses Hicsum shows
   (login, launch and key addresses). These don't exist yet; they'll be
   listed here when LTI is built.
2. Turn on the services Hicsum would use: names and roles (roster) and
   grades, with the student email and the SIS or org-defined ID, so students
   are matched the same way as single sign-on matches them.
3. Make the tool available to a test course first, then to the courses that
   want it.
4. Send back the LMS's own registration details (issuer, client ID,
   deployment ID and key set address), which an administrator enters in
   Hicsum.

Because roster and grade services pass student records to Hicsum, check
with your registrar and security office as for the rest of Hicsum.

### Notes by LMS

These are general notes from each LMS's published LTI 1.3 support, not tested
with Hicsum.

| LMS | Where LTI 1.3 tools are registered | Notes |
|---|---|---|
| D2L Brightspace | **Admin Tools, Manage Extensibility, LTI Advantage**, then a deployment under **External Learning Tools** | The deployment's security settings decide which student details are sent. |
| Canvas | **Admin, Developer Keys, + LTI Key**, then the key's client ID added under **Apps** | Canvas sends its own user IDs; ask for the SIS ID to be included. |
| Moodle | **Site administration, Plugins, Activity modules, External tool, Manage tools** | Can be limited to some categories or courses. |
| Blackboard Learn Ultra | Registered through Anthology's developer portal, then **LTI Tool Providers** in the admin panel | Needs an application ID from the developer portal. |
| Sakai | **Administration Workspace, External Tools** | |

---

## What has been tested

- **Automated tests, on every change:** the Brightspace gradebook file's
  columns, identifiers, percentage and points scores, and that dropped
  students are left out; reading Brightspace grade exports as rosters.
- **Not yet tested:** importing the gradebook file into a live Brightspace
  course (see [above](#check-the-gradebook-file-in-a-test-course)), or any
  other LMS. LTI 1.3 is not built.
