# Design decisions and provisional choices

This page separates what the project owner has decided from defaults that
were chosen so the build could start. Each provisional default can change once
the project owner or the right campus office decides.

## Decided by the project owner (December 10, 2026)

Items marked *planned* are decided but not built yet.

| Question | Decision | Status |
|---|---|---|
| Mark statuses | Present, Absent, Late and Excused, as built | Built |
| Extra checks against proxy check-in | Optional add-ons, each off by default: a location check, one check-in per device, and instructor confirmation. The rotating code stays the baseline | Planned |
| Students seeing their own record | Yes, as an option a campus or instructor can turn off | Built (always on); the on/off setting is planned |
| Absence alerts (early alert) | Optional email to the student, with an option to include the advisor, after a set number of absences, off by default. The instructor-only alert stays. Details to be worked out later | Planned |
| Attendance and grades | Report only; no automatic grade penalty. Linking an attendance policy to the grade is a possible LMS-integration feature later | Built (report only) |
| Who sees records | Faculty (instructors and the TAs they add) and site administrators only. No chair, advisor or registrar views | Chair view not built; the term-wide last-date-attended report will be removed |
| Look and feel | A single-purpose app with its own look, not Syllabrary's | Built; visual design to refine |
| Devices | Phone and desktop are both first-class for instructors; the projector view stays | Built; phone grid to refine |

## Still provisional

| Question | Current default | Who decides | Where it lives |
|---|---|---|---|
| Project and repository name | Hicsum (Latin *hic sum*, "here I am"), pending Legal Affairs clearance and a USPTO trademark search. "Adsum" was dropped because another open-source attendance tool already uses it | Project owner, Legal Affairs | README, package `hicsum`, `HICSUM_SITE_NAME` |
| How students identify themselves to check in | Campus sign-in only (no typing a student ID) | Project owner, security office | `hicsum/sso.py` |
| How long records are kept | Forever until set (`RETENTION_DAYS_AFTER_TERM=0`) | Registrar or records officer, using the USG records retention schedule | `.env` |
| Notes on marks | On, 200 characters, with a warning not to enter health or accommodation details | Security office | `HICSUM_NOTES_ENABLED` |
| What an unmarked student counts as at a meeting where attendance was taken | Absent | Project owner | `hicsum/reports.py` |
| Excused absences | Left out of the score (neither help nor hurt) | Project owner, faculty | `hicsum/reports.py` |
| Late credit | Full credit by default; each instructor can set 0 to 1 | Instructor | Section settings |
| Check-in code | 6 characters, changes every 30 seconds, the previous code also accepted | Project owner | `CHECKIN_CODE_SECONDS` |
| Public release | Repository stays private until the pilot and the copyright check with Legal Affairs are done | Project owner, Legal Affairs | — |

Absence alerts to advisors send a student's attendance outside the class. The
Registrar should confirm this fits CSU's FERPA practice before the feature is
turned on, and campus Advising or Student Success should say whether alerts
should feed an existing early-alert process instead of email.
