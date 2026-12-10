# Changelog

## 0.1.0a0 (unreleased)

First working version: milestones 1 and 2 of the build plan.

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
