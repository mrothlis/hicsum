# Design decisions and provisional choices

This page separates what the project owner has decided from defaults that
were chosen so the build could start. Each provisional default can change once
the project owner or the right campus office decides.

## Decided by the project owner (December 10, 2026)

| Question | Decision | Status |
|---|---|---|
| Mark statuses | Present, Absent, Late and Excused, as built | Built |
| Extra checks against proxy check-in | Optional add-ons, each off by default: a location check, one check-in per device, and instructor confirmation. The rotating code stays the baseline | Built |
| Students seeing their own record | Yes, as an option a campus or instructor can turn off | Built: a site setting and a per-section setting |
| Absence alerts (early alert) | Optional email to the student, with an option to include the advisor, after a set number of absences, off by default. The instructor-only alert stays. Details to be worked out later | Built, with provisional details below |
| Attendance and grades | Report only; no automatic grade penalty. Linking an attendance policy to the grade is a possible LMS-integration feature later | Built (report only) |
| Who sees records | Faculty (instructors and the TAs they add) and site administrators. Administrators seeing records is fine (revised later the same day). No separate chair, advisor or registrar roles | Built: administrators see every section and the term-wide last-date-attended report |
| Look and feel | A single-purpose app with its own look, not Syllabrary's | Built: its own colours and mark |
| When a course counts as "using Hicsum" | Once attendance has been taken (or check-in opened) at least once that term. Admin reports never show a course that isn't using Hicsum as missed or "never attended" (faculty use is voluntary) | Built |
| Devices | Phone and desktop are both first-class for instructors; the projector view stays | Built: one card per student on phones |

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
| Absence alert details | Counts total absences (not in a row), excused ones left out; one email per student per section, sent overnight; the instructor sets the number; the email states only the course and the count | Project owner, Registrar, advising office | `hicsum/alerts.py`, section settings |
| Check-in code | 6 characters, changes every 30 seconds, the previous code also accepted | Project owner | `CHECKIN_CODE_SECONDS` |
| Location check | Allowed only when the site sets `CHECKIN_LOCATION_ALLOWED=true`; 150 metres by default; a failed check waits for the instructor instead of being refused | Project owner, security office | `CHECKIN_LOCATION_ALLOWED`, section settings |
| Public release | The project owner made the repository public on December 14, 2026, before the pilot. The copyright and name check with Legal Affairs is still to be done | Project owner, Legal Affairs | — |

Absence alerts to advisors send a student's attendance outside the class. The
Registrar should confirm this fits CSU's FERPA practice before the feature is
turned on, and campus Advising or Student Success should say whether alerts
should feed an existing early-alert process instead of email.
