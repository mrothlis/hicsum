# Changelog

## 0.1.0a0 (unreleased)

First working version: milestones 1 and 2 of the build plan.

- A full single sign-on setup guide (docs/single-sign-on.md): which of SAML
  or OpenID Connect to choose by the campus's sign-in service, what Hicsum
  needs to receive, registration details and a checklist for campus IT,
  settings, testing and troubleshooting. States what isn't supported (CAS
  protocol, LDAP, header-based sign-in, several sign-in services at once).
- `LOCAL_LOGIN=admins-only` now refuses password sign-in from non-administrators
  on the server, not just by hiding the form. The administration site's
  sign-in now has the same failed-attempt limits as the main sign-in page.
- Design decisions from December 10, 2026 (docs/decisions.md):
  - Optional check-in safeguards, each off by default: confirm each check-in,
    one check-in per phone or computer, and a location check that keeps only
    pass or fail (needs `CHECKIN_LOCATION_ALLOWED=true`).
  - Optional absence alert emails to students, with an option to include
    their advisor (`ABSENCE_EMAILS`, `ABSENCE_EMAILS_TO_ADVISORS`, `EMAIL_*`),
    sent nightly, once per student per section. Rosters may carry an
    advisor email column.
  - Students' own view can be turned off site-wide (`STUDENT_SELF_VIEW`) or
    per section.
  - Who sees records: faculty and site administrators. The administrators'
    term-wide last-date-attended report is always available to them (the
    `LAST_ATTENDED_REPORT` switch is gone).
  - Its own look, and an attendance grid made for phones.
  - Faculty use is voluntary: the administrators' last-date-attended report
    says which of each student's courses use Hicsum and which don't, by
    student or by course, and never shows a course not using it as missed.
- Renamed from the working name "attendance tracker" to Hicsum (package
  `hicsum`, settings `HICSUM_*`). The name is pending Legal Affairs clearance
  and a USPTO trademark search.

- Terms, sections, rosters from instructor CSV uploads (Brightspace exports
  or any CSV with a student ID) with a preview, and nightly registrar files.
- Class meetings from the meeting pattern; cancel or add meetings.
- One-tap attendance grid that saves as you go; Present, Absent, Late,
  Excused; short notes.
- Student check-in with a rotating six-character code and QR code, a
  projector view, a Late cutoff, extra time for individual students, and
  limits on wrong codes.
- Reports with totals, percentage and last date attended; full CSV;
  Brightspace grade import file; absence-streak alerts for instructors;
  optional term-wide last-date-attended report.
- Campus single sign-on (SAML 2.0, OpenID Connect) adapted from Syllabrary,
  with students matched to rosters.
- Audit trail, retention purge, security headers, sign-in throttling.
- Docker image and Compose file with Caddy for HTTPS and a nightly-jobs
  container; CI with tests, accessibility checks, dependency audit and SBOM.
