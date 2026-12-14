# Changelog

## 0.1.0a0 (unreleased)

### Documentation and install options, as complete as Syllabrary's

- Install guides for every setup: Linux with Docker (with the `hicsum.sh`
  helper: configure, HTTPS, backups with encryption, restore, update,
  uninstall), Linux without Docker (systemd and nginx, with
  `deploy/linux/hicsum-service.sh`), Windows Server with IIS
  (`deploy/windows/install.ps1`), Azure, AWS and Google Cloud, plus a
  databases guide and an install chooser (`docs/INSTALL.md`).
- New guides: set up for your campus with a go-live checklist, a complete
  administration reference, a standalone single sign-on guide, a feature
  guide with screenshots, LMS and LTI, a glossary, a draft accessibility
  conformance report (WCAG 2.1 AA), a HECVAT-style security summary, and a
  one-page faculty quick-start PDF. GOVERNANCE.md, CITATION.cff and issue
  forms. The docs build as a website (`mkdocs.yml`), checked strictly in CI.
- CI now runs the install guides on fresh Linux and Windows machines, the
  full test suite on SQL Server 2022 and MySQL 8.4, and container start-up
  checks for Cloud Run, Azure, ECS, read-only and random-user containers.
- Fixes found while writing them: OpenID Connect sign-ins with
  `email_verified=false` are refused (and `SSO_OIDC_REQUIRE_EMAIL_VERIFIED`
  works); `LOCAL_LOGIN=admins-only` now refuses passwords for everyone but
  superusers instead of only hiding the form; the Admin sign-in page is
  throttled like the main one; gunicorn no longer fails in read-only
  containers; `setup_site` refuses the example password; the LMS name in help
  text is a setting (`HICSUM_LMS_NAME`, default Brightspace).

First working version: milestones 1 and 2 of the build plan.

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
