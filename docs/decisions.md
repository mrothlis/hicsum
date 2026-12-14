# Design decisions and defaults

This page records the main design choices behind Hicsum and the defaults that
each institution should review before go-live. Design choices shape the
software itself; changing one means changing the code. Defaults are settings,
and each institution can change them.

## Design choices

| Question | Choice | Where it shows |
|---|---|---|
| Mark statuses | Present, Absent, Late and Excused | Grid, reports and exports |
| Checks against proxy check-in | The rotating code is the baseline. Three optional add-ons, each off by default: instructor confirmation, one check-in per device, and a location check | Section settings |
| Students seeing their own record | Allowed, as an option the institution or the instructor can turn off | A site setting and a per-section setting |
| Absence alerts (early alert) | Optional email to the student, and optionally the advisor, after a number of absences the instructor sets. Off by default | Section settings, `ABSENCE_EMAILS` |
| Attendance and grades | Reported only. Hicsum never applies a grade penalty automatically; instructors can export an attendance score to the LMS gradebook | Report and export |
| Who sees records | Instructors, the teaching assistants they add, and site administrators. There are no separate chair, advisor or registrar roles; staff who need to see records are given administrator accounts | Every page; administrators also see a term-wide last-date-attended report |
| When a course counts as "using Hicsum" | Once attendance has been taken, or check-in opened, at least once that term. Use is voluntary, so administrator reports never show a course that isn't using Hicsum as missed or "never attended" | Last-attended report |
| Devices | Phone and desktop are both fully supported for instructors; a projector view shows the check-in code | Every instructor page |
| How students identify themselves to check in | Single sign-on only; students never type a student ID | `hicsum/sso.py` |

## Defaults to review

| Question | Default | Who usually decides | Where it lives |
|---|---|---|---|
| How long records are kept | Kept until a period is set (`RETENTION_DAYS_AFTER_TERM=0`) | Registrar or records officer, from the institution's retention schedule | `.env` |
| Notes on marks | On, up to 200 characters, with a warning not to enter health or accommodation details | Security or privacy office | `HICSUM_NOTES_ENABLED` |
| An unmarked student at a meeting where attendance was taken | Counts as Absent | Institution or instructors | `hicsum/reports.py` |
| Excused absences | Left out of the score (they neither help nor hurt) | Institution or instructors | `hicsum/reports.py` |
| Late credit | Full credit; each instructor can set a value from 0 to 1 | Instructor | Section settings |
| Absence alert details | Counts total absences (not consecutive ones), excluding excused absences; one email per student per section, sent overnight; the email states only the course and the count | Registrar or privacy office, advising office | `hicsum/alerts.py`, section settings |
| Check-in code | 6 characters, changes every 30 seconds; the previous code is also accepted | IT or security office | `CHECKIN_CODE_SECONDS` |
| Location check | Available only when the site sets `CHECKIN_LOCATION_ALLOWED=true`; 150 metres by default; a failed check waits for the instructor instead of being refused | Security or privacy office | `CHECKIN_LOCATION_ALLOWED`, section settings |

## Before turning on advisor emails

Absence alerts to advisors share a student's attendance outside the class.
Before turning them on, the registrar or privacy office should confirm that
this is permitted under the law and policies that apply to the institution,
and the advising or student success office should say whether alerts should
feed an existing early-alert process instead of email.
