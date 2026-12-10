# Rosters

## Instructors: upload a file

*Roster, Upload or update the roster.* Accepted: a CougarVIEW (Brightspace)
grades export with Org Defined ID, Username, First Name, Last Name and Email,
or any CSV with a student ID column. Column names are matched loosely
(`OrgDefinedId`, `Student ID`, `Campus ID`, `Banner ID`...). Rows whose Role
isn't Student are skipped. You see who will be added, who comes back, and who
will be marked dropped before anything is saved. An optional *Advisor Email*
column is kept for absence alert emails, if your campus turns those on. Untick "This file is the
whole class" to add students without dropping anyone. Past marks are never
deleted.

## Administrators: nightly files from the registrar

Set `ROSTER_CSV_DIR` (for example `/data/rosters`) and drop up to four files
there each night. `manage.py run_nightly` (the `jobs` container in the Docker
install) reads them. Any file may be missing.

| File | Columns |
|---|---|
| `terms.csv` | term_code, term_name, start_date, end_date |
| `sections.csv` | term_code, section_id, subject, course_number, section_number, title, meeting_days (MTWRFSU), start_time, end_time, start_date, end_date |
| `enrollments.csv` | term_code, section_id, student_id, first_name, last_name, preferred_name, email, lms_username, advisor_email (optional) |
| `staff.csv` | term_code, section_id, email (or username), role (instructor or ta) |

`enrollments.csv` is treated as the whole class for every section it lists:
students no longer listed are marked dropped with that day's date. Dates are
YYYY-MM-DD; times HH:MM or 9:30 AM. Staff are matched to accounts by email,
which campus sign-in also uses.

A read-only SIS database feed (Banner and others) is planned, as in Syllabrary.

These files are optional. Without them, Hicsum knows only the courses whose
instructors use it, and the administrators' report says that a student's other
courses aren't tracked. If a full enrollment file ever becomes available,
putting it here adds those courses to the report as "not using Hicsum".
