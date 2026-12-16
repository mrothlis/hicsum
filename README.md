# Hicsum

*Hicsum* comes from the Latin *hic sum*, "here I am."

**Take attendance in under a minute, or let students check themselves in with a code on the screen.**
Free, open-source class attendance tracking for colleges and universities, run on your own server.

> **Status: early alpha (version 0.1).** The standalone app is complete: rosters, the
> attendance grid, student check-in, reports and gradebook export, plus the optional check-in
> safeguards and absence alert emails. It has been tested only with fictional data, not yet in
> a real class or with a live sign-in service or LMS. See
> [What has been tested](#what-has-been-tested).

![The attendance grid: one row per student, with Present, Absent, Late and Excused buttons, and a Save button.](docs/screenshots/attendance-grid.png)

<p>
  <img src="docs/screenshots/projector.png" width="49%" alt="The projector view: a large six-character check-in code, a QR code, a countdown until the code changes, and how many students have checked in.">
  <img src="docs/screenshots/student-checkin.png" width="20%" alt="The student check-in page on a phone: one field for the code and a Check in button.">
  <img src="docs/screenshots/attendance-grid-phone.png" width="20%" alt="The attendance grid on a phone: one card per student, with four large buttons for Present, Absent, Late and Excused.">
</p>

*All screenshots use fictional people.*

## What it does

- **One-tap attendance grid.** Everyone starts as Present; tap anyone who is Absent, Late or
  Excused. Changes save as you make them. Works on a phone or a computer, with a keyboard and
  with a screen reader.
- **Student check-in (optional, per section).** The projector shows a six-character code and a
  QR code that change every 30 seconds. Students sign in on their phone and type or scan the
  code. Late check-ins can count as Late. Students who need more time can get it, and the
  reason is never stored here.
- **Optional check-in safeguards.** Each instructor can turn on any of three, all off by
  default: confirm each check-in by hand, allow one check-in per phone, or check that the
  phone is near the classroom (only pass or fail is kept, never where the student was).
- **Optional absence alert emails ("early alert").** After a number of absences the
  instructor sets, an email goes to the student, and optionally to their advisor. Off by
  default, sent overnight, once per student.
- **Rosters without retyping.** Upload a Brightspace (D2L) grades export or any CSV with
  a student ID, see every change before saving, and keep dropped students' past attendance.
  Or have the registrar's files read every night.
- **Reports and exports.** Per-student totals, percentage and last date attended; a full CSV;
  and a file in Brightspace's grade import format for the gradebook. Attendance is reported,
  never turned into a grade penalty automatically.
- **Students can see their own record**, unless the institution or the instructor turns that off.
- **Looks after itself.** A Site check page grades the settings and jobs that
  matter; an hourly health check emails administrators when backups, jobs or
  single sign-on break; Docker installs back up nightly, prove a backup
  restores monthly, and install fix releases weekly, undoing any update that
  fails its checks. Password sign-ins get authenticator-app two-factor.
- **Built for student privacy.** Only the people who teach a section, and site
  administrators, see it. Administrators also get a term-wide last-date-attended report. Every view of a
  report, every export and every change is in the audit trail. Records are purged on a
  schedule you set. No location tracking, photos, or reasons for absences.

## Who it's for

| You are… | Start with |
|---|---|
| **Deciding whether to adopt it** (academic leadership, registrar, IT leadership) | [For decision makers](docs/adopting.md) |
| **Just looking** | [Feature guide with screenshots](docs/feature-guide.md), or [try it on your own computer](docs/try-it-docker.md) in about 20 minutes, with fictional data |
| **IT staff, installing it** | [Install: choose your setup](docs/INSTALL.md), then [Set up for your institution](docs/install/set-up.md) |
| **An instructor** | [Instructor quick start](docs/instructor-guide.md) (or the [one-page PDF](docs/faculty-quick-start.pdf)) |
| **A student** | [Checking in](docs/student-guide.md) |
| **Security or privacy office** | [Security and privacy](docs/security.md), with a [security review summary](docs/security.md#security-review-summary) |
| **Accessibility office** | [Accessibility (draft report)](docs/accessibility.md) |

## Works with your systems

| Area | Works with | Tested |
|---|---|---|
| Rosters | CSV upload by instructors (a Brightspace grades export or any CSV with a student ID); nightly CSV files from the registrar. A read-only SIS database feed is planned. | Automated tests with fictional files |
| LMS | A CSV file for Brightspace's *Grades, Import* ([LMS and LTI](docs/lms-lti.md)). LTI 1.3 (launch, roster sync, grade sync) is planned as an optional add-on. | Automated tests of the file format; **not yet imported into a live Brightspace** |
| Sign-in | Usernames and passwords; single sign-on (SSO) with SAML 2.0 or OpenID Connect (Shibboleth, ADFS, Entra ID, Okta, Google): [Single sign-on](docs/single-sign-on.md) | Automated tests; not yet with a live identity provider |
| Hosting | [Linux with Docker](docs/install/linux-docker.md) (recommended), [Linux without Docker](docs/install/linux-service.md), [Windows Server with IIS](docs/install/windows-iis.md), [Azure](docs/install/azure.md), [AWS](docs/install/aws.md), [Google Cloud](docs/install/google-cloud.md), or any container platform ([choose your setup](docs/INSTALL.md)) | The Linux guides (with and without Docker) run automatically on fresh machines on every change, and the Windows Server guide when its files change and weekly; the cloud container settings are simulated; not yet deployed to real cloud accounts |
| Database | PostgreSQL (recommended); SQL Server, Azure SQL, MySQL or MariaDB ([Databases](docs/install/databases.md)); SQLite for trials | Full test suite on PostgreSQL, SQL Server 2022, MySQL 8.4 and SQLite on every change; MariaDB not separately |

## Try it on your own computer (fictional data)

With Docker Desktop, follow [Try Hicsum with Docker](docs/try-it-docker.md). With Python:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py load_demo --password try-it-out-123
python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in as `demo.instructor`, `demo.ta`, `demo.student` or
`demo.admin` with the password you chose. Use one browser for the instructor and a private
window for the student to try check-in.

## What has been tested

- 93 automated tests (permissions, rosters, the grid, check-in and its safeguards, absence
  alert emails, reports, exports, retention, single sign-on, sign-in limits, security
  headers) on SQLite, PostgreSQL, SQL Server 2022 and MySQL 8.4.
- The install guides, run automatically on fresh machines on every change: Linux with Docker
  (`hicsum.sh`, including HTTPS, backup and restore), Linux without Docker (including the
  nightly job, backup, restore and removal), and Windows Server 2022 and 2025 with IIS
  (install, sign-in, nightly task, update and removal). The container is also started the way
  Cloud Run, Azure Container Apps, ECS and OpenShift start it.
- Every main page in a real browser (Chromium) with axe-core's WCAG 2.1 A and AA rules and the
  Content Security Policy, with every optional feature turned on, plus the full flow: take
  attendance on a computer and a phone-sized screen, start check-in, check in as a student on a
  phone, and confirm the check-in. All pass. Manual checks with a screen reader are still to do.
- **Not yet tested:** a real class, a live sign-in service, a real mail server, the
  location check on real phones in a real building, importing the gradebook file into a live
  Brightspace, deploying to real Azure, AWS or Google Cloud accounts, and Let's Encrypt
  certificates on a real address.

## Documentation

All guides are listed in [docs/README.md](docs/README.md), by role. They are written for
people with little systems experience, with a [glossary](docs/glossary.md), and can be built
as a website with `mkdocs build` ([CONTRIBUTING](CONTRIBUTING.md#documentation)).

## Design decisions and defaults

The main design choices, and the defaults each institution may want to review, are listed in
[docs/decisions.md](docs/decisions.md).

## License and support

MIT License ([LICENSE](LICENSE)). Community support only: no vendor support or SLA. See
[SUPPORT.md](SUPPORT.md), [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md)
and, for security problems, [SECURITY.md](SECURITY.md). To cite Hicsum, see
[CITATION.cff](CITATION.cff).
