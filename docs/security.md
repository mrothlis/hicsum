# Security and privacy

Attendance records are confidential student records. This page describes
what Hicsum stores, who can see it, how it is protected, and what the
institution running it is responsible for. It ends with a
[security review summary](#security-review-summary) for information security
and privacy reviews.

## Privacy law

Hicsum does not assume any one legal framework. Which law applies depends on
where the institution is and whom it serves. For example:

- In the United States, attendance is part of a student's education record
  under the Family Educational Rights and Privacy Act (FERPA).
- In the European Union and the United Kingdom, attendance is personal data
  under the General Data Protection Regulation (GDPR, and the UK GDPR).
- Many other countries, states and provinces have their own data protection
  or student-records laws.

This page describes what the software does. Your institution's privacy,
records or legal office decides how its own law applies, including the legal
basis for processing, notices to students, and how to answer requests from
students to see or correct their records. Hicsum is designed to make those
decisions easier: it collects little, shows each student their own record
(if turned on), logs every access, and deletes records on a schedule you set.

**Contents:** [Privacy law](#privacy-law) · [What is stored](#what-is-stored) ·
[What is never stored](#what-is-never-stored) ·
[Who can do what](#who-can-do-what) · [The audit trail](#the-audit-trail) ·
[Check-in codes](#check-in-codes) ·
[Check-in safeguards](#check-in-safeguards-optional) ·
[Absence alert emails](#absence-alert-emails-optional) ·
[Retention](#retention) · [Downloads](#downloads) ·
[Last date attended](#last-date-attended) · [Public records requests](#public-records-requests) ·
[Sign-in and sessions](#sign-in-and-sessions) ·
[Web security](#web-security) · [Secrets](#secrets) · [Backups](#backups) ·
[Logs](#logs) · [What the institution is responsible for](#what-the-institution-is-responsible-for) ·
[Security review summary](#security-review-summary)

## What is stored

| Data | Where it comes from | Who can see it |
|---|---|---|
| Student name, roster ID, institutional email, LMS username | Roster files | The section's instructors and teaching assistants; administrators |
| Advisor's email (optional) | Roster files | Administrators. Used only to send absence alerts, if turned on |
| Enrollment status and drop date | Roster files | Same |
| One mark per class meeting (Present, Absent, Late, Excused), when a student checked in, who last changed it, whether it is confirmed, and (if the location check is on) pass or fail | The tracker | Same; each student sees their own, unless that view is turned off |
| A hash of a random browser cookie, per class meeting (only with "one check-in per phone") | The tracker | Nobody; deleted when check-in closes and by the nightly job |
| Which absence alerts were sent, when, and to whom (student, advisor) | The tracker | The section's staff; administrators |
| A short note on a mark (optional, can be turned off) | The instructor | Same |
| "Extra check-in time" flag | The instructor | Same. The reason is never stored |
| Staff and student sign-in accounts | Single sign-on or the administrator | Administrators |
| The audit trail | The tracker | Administrators |

## What is never stored

National identification numbers (such as Social Security numbers), grades other than the attendance score, absence
reasons or medical notes, accommodation details, photos, GPS coordinates or
any other position, device fingerprints, and students' network (IP) addresses. The web server in
front of the tracker (Caddy, IIS or a load balancer) keeps its own access log
with IP addresses under its own retention; that log is outside the tracker.

## Who can do what

| Role | Can |
|---|---|
| Instructor of the section | Everything for that section, including settings and downloads |
| Teaching assistant | Take and change attendance, see reports. No downloads or settings by default |
| Student | Check in to their own classes, see their own record (unless the institution or instructor turns that off) |
| Administrator (staff account) | Every section. Each time they open a section that isn't theirs, it is logged |

There is deliberately no separate role for department chairs, advisors or the
registrar; staff who need to see records are given administrator
accounts. Advisors only receive absence alert emails, and only when the
institution and the instructor turn that on.

## The audit trail

Kept in the database (*Admin, Audit events*, read-only) and written to the
`hicsum.audit` log. It records who did it, when, and for which section:
sign-in account changes, roster imports, every saved or changed mark, check-in
opened and closed, student check-ins, every report view and every download,
and administrators opening other people's sections.

## Check-in codes

Codes are computed, not stored: an HMAC of a random secret made fresh each
time check-in opens, the site's secret key, and the current 30-second window.
A code is accepted for its own window and the one before. A student must be
signed in, on the section's roster and enrolled; one check-in per meeting;
and only 10 wrong codes per meeting. Rotating codes make it much harder, not
impossible, for a student to check in a friend who isn't there; instructors
can spot-check.

## Check-in safeguards (optional)

Each is off by default and turned on per section by its instructor.

- **Confirm each check-in.** Check-ins wait on the grid until the instructor
  confirms them, and count as Absent until then.
- **One check-in per phone or computer.** The check-in page sets a random,
  HTTP-only cookie. The server keeps a SHA-256 hash of it with the class
  meeting, refuses a second student from the same browser, and deletes those
  rows when check-in closes (and nightly). It is not a fingerprint: a
  private window gets a new cookie, so it slows proxy check-in down rather
  than preventing it.
- **Location check.** Needs `CHECKIN_LOCATION_ALLOWED=true` for the whole
  site; ask your security office first. The student's browser asks permission
  and sends its position with the code. The server compares it with the
  classroom spot the instructor set and keeps only pass or fail on the mark;
  the position is never stored or logged. A missing or failed location sends
  the check-in to the instructor to confirm, rather than refusing it, because
  phone locations indoors are often off by 50 metres or more. Only the check-in
  and settings pages may ask for location (Permissions-Policy).

## Absence alert emails (optional)

Off unless the site sets `ABSENCE_EMAILS=true` and the instructor sets a
number of absences. Advisor emails also need `ABSENCE_EMAILS_TO_ADVISORS=true`,
the instructor's tick, and an advisor's email on the roster. Each student gets
at most one alert per section, sent by the nightly job, and each one is in the
audit trail. The email says how many classes were missed and nothing else
about the student's record. Before turning on advisor emails, your registrar
or privacy office should confirm that sharing attendance with advisors is
permitted under the law and policies that apply to you, and your advising
office should say whether alerts belong in an existing early-alert process
instead.

## Retention

`RETENTION_DAYS_AFTER_TERM` keeps each term's records that many days after
the term ends; the nightly job then deletes its marks, meetings and
enrollments, and students with nothing left. The default, 0, keeps everything,
because the right period comes from your institution's records retention
schedule; ask your registrar or records officer. Deletions are recorded in the audit trail.

## Downloads

Every downloaded file name ends in "CONFIDENTIAL", and the pages tell
instructors to keep files only where their institution allows student
records.

## Last date attended

Each instructor's report shows every student's last date attended.
Administrators also have a term-wide *Last attended* report (every student in
every section, with a CSV download); each view and download is in the audit
trail. Faculty use is voluntary, so the report lists only courses in Hicsum, marks
which of them are using it (attendance taken at least once that term), and
states that the student's other courses aren't tracked. A course that isn't
using Hicsum is never shown as missed or "never attended". Before the
registrar or financial aid rely on it, agree with them
whether this tool's records are official and what counts as attending.

## Public records requests

At a public institution, records in this system may be subject to public
records or freedom of information law, alongside the privacy protections that
apply to student records. Your legal office decides how to answer such
requests.

## Sign-in and sessions

- **Single sign-on** (SAML 2.0 or OpenID Connect) is the normal way in, so
  passwords, password rules and multi-factor authentication stay with your
  identity provider. Hicsum never sees institutional passwords. See
  [Single sign-on](single-sign-on.md).
- Only email domains you list may sign in (`SSO_ALLOWED_EMAIL_DOMAINS`), and
  Hicsum refuses to start with single sign-on on and that list empty.
- A first single sign-on never takes over an administrator or superuser
  account that happens to share its email address; an administrator connects
  those by hand.
- With `LOCAL_LOGIN=admins-only`, only superuser (break-glass) accounts can use
  a password, on both the sign-in page and the Admin sign-in page.
- After `LOGIN_MAX_FAILURES` wrong passwords (10) for one username, password
  sign-in pauses for `LOGIN_LOCKOUT_MINUTES` (15), on both pages. Counts are
  kept in the database, so every copy of the app shares them.
- Sessions end after `DJANGO_SESSION_HOURS` (24) without activity. Cookies are
  Secure (HTTPS only) and HTTP-only.
- Password sign-ins have a **built-in second factor**: an authenticator-app
  code (and ten single-use recovery codes). `TWO_FACTOR_REQUIRED=admins` (the
  default) makes administrators set it up at their next password sign-in;
  `everyone` extends it to all password accounts; anyone may turn it on for
  themselves at `/accounts/two-factor/manage/`. People signing in through
  single sign-on are covered by the identity provider's MFA instead. Reset
  someone who lost their phone with `manage.py reset_two_factor USERNAME` (or
  delete their device row in the Admin); five wrong codes pause code attempts
  for `LOGIN_LOCKOUT_MINUTES`, and a fresh sign-in gives no fresh guesses.

## Web security

HTTPS only in production; a strict Content Security Policy (scripts only from
this site's own files); secure, HTTP-only cookies; CSRF protection; password
sign-in throttling on the sign-in and Admin pages; single sign-on with SAML 2.0 or OpenID Connect so
multi-factor authentication comes from your identity provider; a container
that runs as a non-root user with no added privileges; locked dependency
versions with checksums, checked weekly for known vulnerabilities, and a
software bill of materials (SBOM) built in CI.

## Secrets

The settings file (`.env`) holds the secret key (which also signs check-in
codes), the database password, and any SSO client secret or mail password. The
installers make it readable only by administrators and the app. On cloud
platforms the guides put these in the platform's secret store (Azure Key
Vault, AWS Secrets Manager, Google Secret Manager). Every SSO setting that
holds a secret, certificate or key also has a `_FILE` form, for mounted
secrets. Changing `DJANGO_SECRET_KEY` signs everyone out; do it if it may have
leaked.

## Backups

Backups hold every student's attendance, so protect them like the database:

- `hicsum.sh backup` (Docker) and the Linux service's nightly backup write to
  a folder only administrators can read, and with `BACKUP_PASSPHRASE_FILE`
  set they encrypt each backup with AES-256 (OpenSSL, PBKDF2 key derivation).
  On a new install, `hicsum.sh configure` (and the Linux service installer)
  create a random passphrase file and set it for you. Keep a copy of the
  passphrase off the server; without it a backup cannot be restored. A backup
  made without encryption prints a warning.
- Windows and cloud installs use the database's own backups: keep them on
  encrypted, access-controlled storage. Cloud databases encrypt backups by
  default.
- Keep a copy away from the server: set `BACKUP_OFFSITE_DEST` in `.env` to a
  mounted folder or an rclone remote and every backup is copied there as it
  is made; `hicsum.sh check` warns when the copies stop working. The
  destination must be storage your institution allows for student records.
- Test restores. `hicsum.sh verify-backup` (also the Linux service script,
  on installs with the local database) loads the newest backup into a
  scratch database and checks what came back; `schedule-jobs` runs it
  monthly, and `check` warns when a test failed or stopped happening. Do a
  full restore onto a scratch server before go-live and about once a year
  ([the server-move runbook](install/server-move.md)).
- Backups keep records the retention purge has since deleted from the live
  database. Set how long backups are kept (`BACKUP_KEEP`, 14 by default, or
  your backup tool's setting) to fit your records retention schedule.

## Logs

The app writes its log, including the audit trail, to standard output
(Docker, systemd and cloud logs) or to `LOG_FILE`. `LOG_FORMAT=json` suits a
log system such as Splunk or Elastic. The log has usernames, section names
and actions, not marks or notes. Refused single sign-on attempts are logged as
`Single sign-on refused` with the reason. The web server or load balancer in
front keeps its own access log with visitors' IP addresses. Your security
office decides how long logs are kept and whether they go to the central log
system.

## What the institution is responsible for

Hicsum is software each institution runs itself. It can't do these; the
institution running it must:

- HTTPS certificates, firewall rules, and operating-system patching.
- Keeping the database off the internet, with a strong password.
- Encrypting and testing backups, and keeping them (and the backup
  passphrase) off the server.
- Keeping logs, and deciding for how long.
- Reviewing and installing updates.
- Deciding who is an administrator, and removing access when people leave
  (single sign-on with `SSO_ADMIN_GROUPS` does this automatically).
- Requiring multi-factor authentication in the identity provider.
- Setting `RETENTION_DAYS_AFTER_TERM` from the records retention schedule.
- The institution's own reviews: security and data classification, privacy
  practice under the law that applies (registrar or privacy office), accessibility, and contract or software
  review. See [Offices to involve](adopting.md#offices-to-involve).

## Security review summary

Institutions often review software with a standard security questionnaire,
such as the Higher Education Community Vendor Assessment Toolkit (HECVAT) or
the Cloud Security Alliance's CAIQ. These questionnaires are written for
vendors that host a service. Hicsum is open-source software each institution
runs itself, so many questions concern the institution's own hosting. The
table below covers the areas reviews ask about most and says where each
answer is. "Institution's responsibility" means the institution running
Hicsum answers it for its own installation. This is not a completed
questionnaire.

| Area | Status | Where to find it |
|---|---|---|
| Data stored and classification | Answered | [What is stored](#what-is-stored) and [What is never stored](#what-is-never-stored). Attendance is a confidential student record |
| Student privacy | Answered (software); institution's responsibility (practice) | [Privacy law](#privacy-law); your registrar or privacy office decides practice, such as advisor emails and student self-view |
| Authentication and multi-factor | Answered | [Sign-in and sessions](#sign-in-and-sessions): single sign-on (SSO), so MFA comes from your identity provider; no built-in second factor for the break-glass account |
| Authorization | Answered | [Who can do what](#who-can-do-what). Checked on every page; automated tests cover each role |
| Encryption in transit | Answered | HTTPS only, HSTS available, Secure cookies ([Web security](#web-security)) |
| Encryption at rest | Institution's responsibility | Data is in your database; use your database's or disk's encryption. Backups are encrypted with AES-256 ([Backups](#backups)) |
| Logging and audit | Answered | [The audit trail](#the-audit-trail) (read-only in Admin) and [Logs](#logs) |
| Data retention and disposal | Answered (tool); institution's responsibility (period) | [Retention](#retention): `RETENTION_DAYS_AFTER_TERM` and the nightly purge, recorded in the audit trail |
| Software bill of materials (SBOM) | Answered | CI builds a CycloneDX SBOM of every locked package on each run (artifact `sbom`) |
| Vulnerability management | Answered (software) | Locked dependencies with checksums; `pip-audit` on every change and weekly; Dependabot updates. Report problems through [SECURITY.md](../SECURITY.md) |
| Penetration test | Not available | No independent penetration test of Hicsum has been done. Test your own installation, or ask your information security office |
| Accessibility | Draft | [Accessibility conformance report (draft)](accessibility.md) |
| Change management | Answered (software); institution's responsibility (installation) | Every change goes through a pull request with CI checks ([CONTRIBUTING.md](../CONTRIBUTING.md)) and is listed in [CHANGELOG.md](../CHANGELOG.md) |
| Release signing | Not yet available | Releases are git tags; they are not signed. The lock file pins every dependency with checksums |
| Business continuity and disaster recovery | Institution's responsibility | Nightly backups by default (about one day of possible loss); restore steps in each install guide. Recovery time depends on your hosting |
| Incident response | Answered (software); institution's responsibility (installation) | Software vulnerabilities: [SECURITY.md](../SECURITY.md). Incidents on your installation: your incident response plan, using the audit trail |
| Hosting location, vendor access, subcontractors | Not applicable (self-hosted) | No vendor hosts or can reach your data; you choose where it runs |
| Insurance, financial stability, contracts | Not applicable (self-hosted) | Open source under the MIT License, with no vendor contract. Your institution may still require its own software review before use |

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
