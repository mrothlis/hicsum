# Provisional choices

These defaults were chosen so the build could start. Each can change once
the project owner or the right campus office decides. They are written down
here so nobody mistakes a default for a decision.

| Question | Current default | Who decides | Where it lives |
|---|---|---|---|
| Project and repository name | Adsum (Latin, "I am present"), pending Legal Affairs clearance. Another open-source attendance tool, `adsumhq/adsum`, already uses the name | Project owner, Legal Affairs | README, package `adsum`, `ADSUM_SITE_NAME` |
| How students identify themselves to check in | Campus sign-in only (no typing a student ID) | Project owner, security office | `adsum/sso.py` |
| A department chair view | Not in version 1 | Project owner, Provost's office | Not built |
| Last-date-attended report for administrators | Built, **off** (`LAST_ATTENDED_REPORT=false`) | Registrar, Financial Aid | `docs/security.md` |
| How long records are kept | Forever until set (`RETENTION_DAYS_AFTER_TERM=0`) | Registrar or records officer, using the USG records retention schedule | `.env` |
| Notes on marks | On, 200 characters, with a warning not to enter health or accommodation details | Security office | `ADSUM_NOTES_ENABLED` |
| What an unmarked student counts as at a meeting where attendance was taken | Absent | Project owner | `adsum/reports.py` |
| Excused absences | Left out of the score (neither help nor hurt) | Project owner, faculty | `adsum/reports.py` |
| Late credit | Full credit by default; each instructor can set 0 to 1 | Instructor | Section settings |
| Absence alerts | Shown only to the instructor after 3 in a row; no email, nothing to students | Project owner | `ABSENCE_STREAK_ALERT` |
| Check-in code | 6 characters, changes every 30 seconds, the previous code also accepted | Project owner | `CHECKIN_CODE_SECONDS` |
| Public release | Repository stays private until the pilot and the copyright check with Legal Affairs are done | Project owner, Legal Affairs | — |
