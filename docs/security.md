# Security, privacy and FERPA

## What is stored

| Data | Where it comes from | Who can see it |
|---|---|---|
| Student name, roster ID, campus email, LMS username | Roster files | The section's instructors and teaching assistants; administrators |
| Advisor's email (optional) | Roster files | Administrators. Used only to send absence alerts, if turned on |
| Enrollment status and drop date | Roster files | Same |
| One mark per class meeting (Present, Absent, Late, Excused), when a student checked in, who last changed it, whether it is confirmed, and (if the location check is on) pass or fail | The tracker | Same; each student sees their own, unless that view is turned off |
| A hash of a random browser cookie, per class meeting (only with "one check-in per phone") | The tracker | Nobody; deleted when check-in closes and by the nightly job |
| Which absence alerts were sent, when, and to whom (student, advisor) | The tracker | The section's staff; administrators |
| A short note on a mark (optional, can be turned off) | The instructor | Same |
| "Extra check-in time" flag | The instructor | Same. The reason is never stored |
| Staff and student sign-in accounts | Campus sign-in or the administrator | Administrators |
| The audit trail | The tracker | Administrators |

## What is never stored

Social Security numbers, grades other than the attendance score, absence
reasons or medical notes, accommodation details, photos, GPS coordinates or
any other position, device fingerprints, and students' network (IP) addresses. The web server in
front of the tracker (Caddy, IIS or a load balancer) keeps its own access log
with IP addresses under its own retention; that log is outside the tracker.

## Who can do what

| Role | Can |
|---|---|
| Instructor of the section | Everything for that section, including settings and downloads |
| Teaching assistant | Take and change attendance, see reports. No downloads or settings by default |
| Student | Check in to their own classes, see their own record (unless the campus or instructor turns that off) |
| Administrator (staff account) | Every section. Each time they open a section that isn't theirs, it is logged |

There is deliberately no separate role for department chairs, advisors or the
registrar; campus staff who need to see records are given administrator
accounts. Advisors only receive absence alert emails, and only when the
campus and the instructor turn that on.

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
should confirm they fit your FERPA practice (advisors normally have a
legitimate educational interest, but that is your institution's call), and
your advising office should say whether alerts belong in an existing
early-alert process instead.

## Retention

`RETENTION_DAYS_AFTER_TERM` keeps each term's records that many days after
the term ends; the nightly job then deletes its marks, meetings and
enrollments, and students with nothing left. The default, 0, keeps everything,
because the right period comes from your records retention schedule (for USG
institutions, the USG records retention schedules); ask your registrar or
records officer. Deletions are recorded in the audit trail.

## Downloads

Every download is named with "FERPA" and the pages tell instructors to keep
files only where their institution allows student records.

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

## Open records

At a public institution, records in this system may be subject to open
records law, with FERPA's protections for education records. Your legal
office decides open records questions.

## Web security

HTTPS only in production; a strict Content Security Policy (scripts only from
this site's own files); secure, HTTP-only cookies; CSRF protection; password
sign-in throttling; campus sign-in with SAML 2.0 or OpenID Connect so
multi-factor authentication comes from your identity provider; a container
that runs as a non-root user with no added privileges; locked dependency
versions with checksums, checked weekly for known vulnerabilities, and a
software bill of materials (SBOM) built in CI.

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
