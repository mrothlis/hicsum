# Glossary

Plain-language explanations of the words used in Hicsum's documentation, in
alphabetical order. If a word you met in these guides is missing, please
[open an issue](https://github.com/mrothlis/hicsum/issues) so it can be added.

## Admin pages

The part of Hicsum at `/admin/` where administrators manage terms, sections,
section staff, students and accounts, and read the [audit trail](#audit-trail),
in the browser. Instructors never need it.

## Audit trail

A record of who did what and when: marks saved or changed, rosters imported,
check-ins opened and confirmed, section settings changed, report views and
downloads, and accounts and roles changed by single sign-on. Hicsum keeps
one in its database (**Admin, Audit events**), where nobody can edit or
delete entries, and also writes it to its log. See [security.md](security.md).

## Backup passphrase

A long secret phrase used to encrypt Hicsum's backups, kept in a file on the
server. Keep a copy somewhere safe off the server: without it, nobody can
restore an encrypted backup.

## Break-glass account

A local administrator account with a strong password, kept for emergencies:
it still works if [single sign-on](#sso) is down or misconfigured. Store its
password in a password manager your institution approves. In Hicsum it is a
[superuser](#superuser).

## Check-in code

The short code on the projector page during student check-in. It changes
every 30 seconds by default, so a photo of the code sent to a friend soon
stops working. Students enter it, or scan the [QR code](#qr-code) beside it.

## CI (continuous integration)

Automatic checks that run on every proposed change to Hicsum's code: the
tests on several databases, code style, a security scan of the packages it
uses, accessibility checks in a real browser, and the install guides run on
fresh Linux and Windows machines. A change isn't merged until they pass.

## Container

A packaged copy of an application with everything it needs to run, started
by [Docker](#docker) or a cloud container service. Hicsum's container holds
the app; another holds its database.

## CSP

Content Security Policy: a rule the website sends to browsers saying which
scripts and styles they may run. It stops many kinds of attack. Hicsum sends
a strict one on every page.

## CSV file

A plain-text table, one row per line with commas between the columns. Every
spreadsheet program and LMS can open and save them. Rosters come in as CSV
files, and reports go out as CSV files.

## DNS name

A web address such as `attendance.example.edu`. Your IT department creates it
and points it at the server.

## Docker

Free software that runs [containers](#container). The recommended install
uses Docker so that Hicsum, its database and its HTTPS server start, stop and
update together with one command.

## Education record

Under [FERPA](#ferpa), a record directly related to a student and kept by the
institution. In the United States, attendance marks, notes on marks, and
reports and downloads from Hicsum are education records. Other countries use
other terms, such as personal data under the [GDPR](#gdpr).

## Environment file

The settings file `.env`, one `SETTING=value` per line. It holds passwords and
the secret key, so only administrators and the app can read it. Every
setting is listed in the [Administration reference](admin-reference.md#settings).

## Excused

An attendance status for an absence the instructor accepts. Excused absences
don't count against the student or trigger alert emails. Don't record the
reason (for example a medical one) in Hicsum.

## FERPA

The Family Educational Rights and Privacy Act, the United States law that
protects students' [education records](#education-record). See
[Privacy law](security.md#privacy-law) and ask your registrar or privacy
office how it applies at your institution.

## GDPR

The General Data Protection Regulation, the European Union law (with a UK
version, the UK GDPR) that governs personal data, including student records.
See [Privacy law](security.md#privacy-law) and ask your data protection
officer how it applies at your institution.

## HECVAT

The Higher Education Community Vendor Assessment Toolkit, a security
questionnaire used by many institutions, mainly in the United States. Hicsum's
[security review summary](security.md#security-review-summary) answers the
common questions for a self-hosted install.

## HSTS

HTTP Strict Transport Security: a rule that tells browsers to use only HTTPS
for the site from now on, so nobody can trick them into an insecure
connection.

## HTTPS and TLS certificate

HTTPS is the secure version of a web connection, shown by the padlock in the
browser. It needs a TLS certificate, a small file that proves the server
really is `attendance.example.edu`. The Docker install can get one for free
from Let's Encrypt, or use one your institution provides.

## IdP (identity provider)

Your sign-in service, such as Shibboleth, Microsoft Entra ID, ADFS,
Okta or Google. It checks people's passwords, so Hicsum never sees them.

## Last date attended

The last class meeting a student was marked present or late. Financial aid and
registrar offices often need it when a student withdraws or stops coming.
Hicsum's term-wide report shows it only for courses that use Hicsum, and says
so.

## LMS

Learning management system: the course website software, such as D2L
Brightspace, Canvas, Moodle or Blackboard. Hicsum works without one; see
[LMS and LTI](lms-lti.md).

## LTI 1.3

Learning Tools Interoperability, the standard way for a tool to plug into an
[LMS](#lms): a course link that opens the tool already signed in, rosters,
and grades. Hicsum plans an optional LTI 1.3 add-on; it isn't built yet.

## LTS (long-term support)

A software version that gets security fixes for several years. Hicsum is
built on Django 5.2 LTS.

## Migration

An update to the database's structure that comes with a new version of
Hicsum. Migrations run automatically when Hicsum starts.

## OIDC (OpenID Connect)

One of the two common ways an application connects to single sign-on. The
other is [SAML](#saml). See [Single sign-on](single-sign-on.md).

## Org Defined ID

The student ID Brightspace stores for each user, usually copied from the
[SIS](#sis). Hicsum reads it from Brightspace exports and writes it into
gradebook files.

## QR code

The square barcode on the projector page. Scanning it with a phone camera
opens Hicsum's check-in page with the [code](#check-in-code) already filled in.

## Registrar

The office that keeps official student records, including enrollments and
class rosters. Its name varies (registry, student records office, academic
administration); these guides say "registrar" for whichever office holds
that responsibility at your institution.

## Reverse proxy

A web server in front of an application that handles HTTPS and passes visits
on to it. In the Docker install this is Caddy; other installs use nginx, IIS,
Apache or a cloud load balancer.

## Roster

The list of students in a section. It comes from an instructor's upload or
the registrar's nightly files. Students who leave are marked dropped; their
past marks are kept.

## SAML

Security Assertion Markup Language: the older and very common way an
application connects to single sign-on (Shibboleth, InCommon, ADFS and
others). See [Single sign-on](single-sign-on.md).

## Section

One class: a course in a term with its own meeting times, instructors and
roster, such as BIOL 1107 section 01.

## SIS

Student information system: the registrar's system of record for terms,
courses, sections and enrollments, such as Ellucian Banner, Colleague,
PeopleSoft or Workday Student. Hicsum never connects to it directly; the
registrar can export nightly [CSV files](#csv-file) for it.

## SMTP relay

Your institution mail server's door for applications that send email. Hicsum uses
one only for the optional absence alert emails.

## SSO

Single sign-on: signing in with the same institutional account used for email and
the LMS. Students need it to check in themselves. See
[Single sign-on](single-sign-on.md).

## Superuser

An administrator account with every permission, made with
`createsuperuser`. Use one as the [break-glass account](#break-glass-account).

## Term code

The short code your [SIS](#sis) uses for a term, such as `202702` or
`2027SP`. Roster files use it to say which term a section belongs to.

## Virtual machine (VM)

A server that runs as software on shared hardware, in your own data center or in a cloud.
For most institutions, "ask IT for an Ubuntu Server 24.04 virtual machine" is
the first step of installing Hicsum.

## VPAT and ACR

A Voluntary Product Accessibility Template is a standard form for describing
how software meets accessibility standards; once filled in it is called an
Accessibility Conformance Report (ACR). Hicsum's draft is in
[accessibility.md](accessibility.md).

## WCAG 2.1 AA

The Web Content Accessibility Guidelines, version 2.1, level AA: the
accessibility standard most accessibility laws and procurement rules build
on. For example, the European standard EN 301 549 includes the WCAG 2.1
level A and AA criteria for web content.
Hicsum is built to meet it; see the
[accessibility conformance report (draft)](accessibility.md).
