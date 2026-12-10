# Security, privacy and FERPA

## What is stored

| Data | Where it comes from | Who can see it |
|---|---|---|
| Student name, roster ID, campus email, LMS username | Roster files | The section's instructors and teaching assistants; administrators |
| Enrollment status and drop date | Roster files | Same |
| One mark per class meeting (Present, Absent, Late, Excused), when a student checked in, who last changed it | The tracker | Same; each student sees their own |
| A short note on a mark (optional, can be turned off) | The instructor | Same |
| "Extra check-in time" flag | The instructor | Same. The reason is never stored |
| Staff and student sign-in accounts | Campus sign-in or the administrator | Administrators |
| The audit trail | The tracker | Administrators |

## What is never stored

Social Security numbers, grades other than the attendance score, absence
reasons or medical notes, accommodation details, photos, GPS or location,
device fingerprints, and students' network (IP) addresses. The web server in
front of the tracker (Caddy, IIS or a load balancer) keeps its own access log
with IP addresses under its own retention; that log is outside the tracker.

## Who can do what

| Role | Can |
|---|---|
| Instructor of the section | Everything for that section, including settings and downloads |
| Teaching assistant | Take and change attendance, see reports. No downloads or settings by default |
| Student | Check in to their own classes, see their own record |
| Administrator (staff account) | Every section. Each time they open a section that isn't theirs, it is logged |

## The audit trail

Kept in the database (*Admin, Audit events*, read-only) and written to the
`attendance.audit` log. It records who did it, when, and for which section:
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

## The last-date-attended report

Off by default. Before turning it on, agree with the registrar and financial
aid whether these records are official, and what counts as attending.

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
