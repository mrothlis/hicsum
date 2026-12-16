# Changelog

## 0.1.0a0 (unreleased)

### Looking after itself

- Two-factor sign-in for password accounts: an authenticator-app code (TOTP)
  with ten single-use recovery codes. `TWO_FACTOR_REQUIRED=admins` (the
  default) walks administrators through setup at their next password
  sign-in; `everyone` and `off` are available; anyone may turn it on for
  themselves. Single sign-ons are covered by the identity provider's MFA and
  are never asked twice. Five wrong codes pause code attempts, a fresh
  sign-in gives no fresh guesses, and `manage.py reset_two_factor` (or
  deleting the device row in the Admin) resets someone who lost their phone.
- A Site check page for administrators (`/manage/site-check/`): every
  setting and job that matters, graded green, yellow or red, each with how
  to fix it.
- Hourly health alerts: `manage.py check_health` (scheduled by all three
  installers) emails `ALERT_EMAILS` when backups, their offsite copies or
  restore tests, the nightly job, updates, migrations or the SSO secret go
  wrong; once when a problem appears, daily while it lasts, and once when
  fixed. The backup commands now report in (`manage.py record_backup`), so
  the page and the alerts see them.
- Updates that undo themselves (Docker install): `update` now backs up,
  switches, restarts, and runs a real smoke test (`manage.py smoke_test`);
  when the new version fails its checks, the old version and the
  just-made backup are put back by themselves, and `hicsum.sh rollback`
  undoes the last update by hand. Proven in CI: a deliberately broken
  release must roll itself back with no data lost.
- Automatic weekly updates (Docker install): `schedule-jobs` adds a Sunday
  `update --auto` run that installs what `AUTO_UPDATES` allows (fix
  releases by default, never a new major version or a release with
  "Upgrading" steps) and emails administrators what it did. The
  Linux-service update now smoke-tests too and both report to the Site
  check page.

### Surviving the bad days

- Offsite backup copies: set `BACKUP_OFFSITE_DEST` (a mounted folder or an
  rclone remote) and every backup is copied there as it is made, on both the
  Docker and Linux-service installs; a failed copy is remembered and
  `hicsum.sh check` warns about it.
- A restore test, `verify-backup` (both installs): loads the newest backup
  into a scratch database and checks what came back; scheduled monthly by
  `schedule-jobs` and the service installer; `check` warns when a test
  failed or stopped happening.
- An `sso` command (both installs) that sets up single sign-on question by
  question, with the exact Microsoft Entra ID steps on screen, and records
  when the client secret expires (`SSO_SECRET_EXPIRES`) so `check` warns 30
  days before sign-in would break.
- A `support-bundle` command (both installs, and
  `deploy/windows/support-bundle.ps1` on Windows) that collects logs,
  versions and health results with every secret replaced by `[hidden]`.
- A server-move runbook (`docs/install/server-move.md`), proven end to end
  in CI (`.github/workflows/server-move.yml`), and a Linux-service CI
  workflow that installs, proves the backup restores (and that a corrupted
  one is rejected), checks the bundle's redaction and takes an update.

### Documentation and install options

- Install guides for every setup: Linux with Docker (with the `hicsum.sh`
  helper: configure, HTTPS, backups with encryption, restore, update,
  uninstall), Linux without Docker (systemd and nginx, with
  `deploy/linux/hicsum-service.sh`), Windows Server with IIS
  (`deploy/windows/install.ps1`), Azure, AWS and Google Cloud, plus a
  databases guide and an install chooser (`docs/INSTALL.md`).
- New guides: set up for your institution with a go-live checklist, a complete
  administration reference, a standalone single sign-on guide, a feature
  guide with screenshots, LMS and LTI, a glossary, a draft accessibility
  conformance report (WCAG 2.1 AA), a security review summary, and a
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

First working version.

- Design decisions (docs/decisions.md):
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
  `hicsum`, settings `HICSUM_*`).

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
- Single sign-on (SAML 2.0, OpenID Connect) adapted from Syllabrary,
  with students matched to rosters.
- Audit trail, retention purge, security headers, sign-in throttling.
- Docker image and Compose file with Caddy for HTTPS and a nightly-jobs
  container; CI with tests, accessibility checks, dependency audit and SBOM.
