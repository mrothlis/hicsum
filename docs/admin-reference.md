# Administration reference

For IT staff and the people who run Hicsum. Step-by-step instructions are in
the [install guides](INSTALL.md) and [Set up Hicsum for your
institution](install/set-up.md); this page explains how the pieces fit and lists
every setting and command.

## Contents

- [How the pieces fit](#how-the-pieces-fit)
- [Plan an institution install](#plan-an-institution-install)
- [Install options for IT staff](#install-options-for-it-staff)
  - [Your own container platform](#your-own-container-platform)
  - [Your own HTTPS proxy](#your-own-https-proxy)
- [Settings](#settings)
- [Commands](#commands)
- [The nightly job](#the-nightly-job)
- [Accounts and roles](#accounts-and-roles)
- [Your own look](#your-own-look)
- [Backups, updates and monitoring](#backups-updates-and-monitoring)
- [Security and privacy checklist](#security-and-privacy-checklist)

---

## How the pieces fit

Hicsum is one web application (Python 3.10 or newer, Django 5.2 LTS) and one
database. It ships as a [Docker](glossary.md#docker) image, and can also run
as an ordinary Linux service or under Windows IIS.

| Piece | What it does | What you provide |
|---|---|---|
| Web app | Instructor pages, student check-in, the projector page, reports, Admin | A Linux or Windows server, or a container platform |
| Database | Everything: terms, sections, rosters, attendance marks, notes, the audit trail | PostgreSQL (included with Docker), Microsoft SQL Server or MySQL/MariaDB; SQLite for trials only. See [Databases](install/databases.md). |
| HTTPS proxy | TLS in front of the app | Caddy (included), nginx, IIS, Apache, or a cloud load balancer |
| Nightly job | Roster files, absence alert emails, clean-up, the retention purge | `run_nightly`, run by the Docker `jobs` container or your scheduler |
| Single sign-on (optional, needed for student check-in) | Signs everyone in with their institutional account | A SAML 2.0 or OpenID Connect registration from your identity team ([Single sign-on](single-sign-on.md)) |
| Roster files (optional) | Terms, sections, enrollments and staff, each night | CSV exports from your registrar or SIS ([Rosters](rosters.md)) |
| Mail server (optional) | Absence alert emails | An SMTP relay from your mail team |

Hicsum never writes to your SIS or LMS. It stores attendance, which is part of
each student's confidential record: see [Security](security.md).
There is no file storage to manage apart from the optional roster folder:
everything else is in the database.

## Plan an institution install

Bring this table to your IT department. Each row is a setting, not a code
change.

| Topic | Decide or ask | Where it goes |
|---|---|---|
| Hosting | A Linux VM, a Windows Server with IIS, or a container platform | [Choose your setup](INSTALL.md) |
| Database | PostgreSQL (included with the Docker setup), or a database and login from IT | `DATABASE_URL` |
| Web address | A hostname such as `attendance.example.edu`, reachable from students' phones, and a TLS certificate | `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `HICSUM_SITE_URL`, `DJANGO_BEHIND_HTTPS_PROXY` |
| Sign-in | Single sign-on (SAML 2.0 or OpenID Connect) for students and instructors; a local break-glass administrator | `SSO_*`, `LOCAL_LOGIN` ([Single sign-on](single-sign-on.md)) |
| Rosters | Nightly CSV files from the registrar, or instructors upload their own | `ROSTER_CSV_DIR` ([Rosters](rosters.md)) |
| Records | How long to keep a term's records; whether students see their own; notes | `RETENTION_DAYS_AFTER_TERM`, `STUDENT_SELF_VIEW`, `HICSUM_NOTES_ENABLED` |
| Optional features | Location check; absence alert emails to students and advisors | `CHECKIN_LOCATION_ALLOWED`, `ABSENCE_EMAILS`, `ABSENCE_EMAILS_TO_ADVISORS` |
| Mail | An SMTP relay and a From address, if alert emails are allowed | `EMAIL_*`, `DEFAULT_FROM_EMAIL` |
| Backups | Schedule, encryption, where copies go, who can restore | `hicsum.sh backup`, or your usual database backups ([below](#backups-updates-and-monitoring)) |
| Reviews | Security, privacy, accessibility, records and contract reviews | Before go-live; see [For decision makers](adopting.md) |

**Sizing.** Hicsum is light: server-rendered pages and a small database. The
busiest moment is the minute after an instructor opens check-in, when a whole
class signs in and checks in at once. As a rough starting point (not a
benchmark), a VM with 2 vCPU and 4 GB of memory should run the app and
PostgreSQL for a pilot. If many large lecture sections open check-in at
the same time, add workers (`WEB_CONCURRENCY`) or copies of the app; the
project hasn't load-tested it yet.

## Install options for IT staff

Each way of installing has its own step-by-step guide:
[choose your setup](INSTALL.md). The
[Linux server with Docker](install/linux-docker.md) guide is the
recommended and most tested path. This section adds notes for IT staff who
already run their own platforms.

Do **not** run `load_demo` (or `hicsum.sh demo`) on a production install; it
creates fictional students and accounts.

### Your own container platform

Build the image from the `Dockerfile` (or in your CI) and run it on
Kubernetes, OpenShift, Azure Container Apps, AWS ECS or similar, pointing
`DATABASE_URL` at a managed database such as Amazon RDS, Azure Database for
PostgreSQL or Cloud SQL.

- The container listens on port 8000 (or `PORT`, if the platform sets it) and
  runs gunicorn with 3 workers (`WEB_CONCURRENCY`).
- It runs as a non-root user (uid 1000), and also works with a read-only root
  file system and an arbitrary user ID (OpenShift). The project's tests start
  it both ways.
- Migrations run at start-up. With more than one copy, set
  `RUN_MIGRATIONS=false` and run `python manage.py migrate` as a one-off job
  before each rollout, so copies don't start migrating at the same moment.
- Several copies are fine: check-in codes come from a shared secret
  (`DJANGO_SECRET_KEY`), and sign-in throttling and check-in limits are kept
  in the database. Keep at least one copy always running (no scale to zero),
  or the first check-in after a quiet period waits for a cold start.
- Static files are served by the app itself (WhiteNoise); no separate static
  file server is needed.
- Health check: `GET /healthz` answers `ok` when the database is reachable.
- Pass settings as environment variables or secrets, not a `.env` file. Every
  secret-holding SSO setting also has a `_FILE` form for mounted secrets.
- Run the [nightly job](#the-nightly-job) as a scheduled job with the same
  image and `python manage.py run_nightly`.
- SQL Server or MySQL need their drivers in the image: build with
  `--build-arg DATABASE_DRIVERS="sqlserver"` (or `mysql`).

### Your own HTTPS proxy

Terminate TLS at a [reverse proxy](glossary.md#reverse-proxy) and forward to
the app with the `X-Forwarded-Proto` header. An nginx example:

```nginx
server {
    listen 443 ssl;
    server_name attendance.example.edu;
    ssl_certificate     /etc/ssl/certs/attendance.pem;
    ssl_certificate_key /etc/ssl/private/attendance.key;
    client_max_body_size 6m;   # room for roster uploads (5 MB limit)

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

With `DJANGO_BEHIND_HTTPS_PROXY=true`, Hicsum trusts that header, marks its
cookies secure and produces `https://` links. Only set it when a proxy you
control is the only way in, since anyone who can reach the app directly could
send the header. Phones and single sign-on need HTTPS; don't run a real
install on plain `http://`.

---

## Settings

Every setting is an environment variable, set in `.env` (Docker and the Linux
and Windows installs) or in your platform's configuration. `.env.example`
lists the common ones with comments. A change takes effect after a restart.

### Required

| Setting | Default | What it does |
|---|---|---|
| `DJANGO_SECRET_KEY` | none | A long random value (50+ characters). Signs sessions and check-in codes. Hicsum refuses to start with the example value. Changing it signs everyone out. |
| `DJANGO_ALLOWED_HOSTS` | none | The web address without `https://`, such as `attendance.example.edu`. Several, separated by commas. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | none | The same address with `https://`. |
| `HICSUM_SITE_URL` | none | The full address students use, such as `https://attendance.example.edu`. The check-in QR code points here. |
| `DATABASE_URL` | SQLite file (trials only) | Where the database is, such as `postgres://hicsum:password@db.example.edu:5432/hicsum`. See [Databases](install/databases.md). |
| `TIME_ZONE` | `America/New_York` | Your institution's time zone. Class times, check-in windows and `NIGHTLY_AT` use it. |

### HTTPS and browser security

| Setting | Default | What it does |
|---|---|---|
| `DJANGO_BEHIND_HTTPS_PROXY` | `false` | `true` when a proxy in front handles HTTPS ([above](#your-own-https-proxy)). |
| `DJANGO_SSL_REDIRECT` | `false` | Hicsum itself sends `http://` visitors to `https://`. Usually the proxy does this instead. |
| `DJANGO_HSTS_SECONDS` | `0` | Tells browsers to use HTTPS only, for this many seconds. Start small (`3600`), then `31536000` once HTTPS is stable. |
| `DJANGO_HSTS_INCLUDE_SUBDOMAINS`, `DJANGO_HSTS_PRELOAD` | `false` | HSTS options. Only with your web team's agreement. |
| `CSP_POLICY` | built in | Replaces the Content Security Policy. Leave empty unless your security office asks. |
| `CSP_REPORT_ONLY` | `false` | Sends the policy as report-only, for testing a change. |
| `DJANGO_DEBUG` | `false` | **Never `true` on a real server**: it shows internal details on error pages. |

### Sessions and sign-in limits

| Setting | Default | What it does |
|---|---|---|
| `DJANGO_SESSION_HOURS` | `24` | How long someone stays signed in without using Hicsum. Each visit restarts the clock. |
| `DJANGO_SESSION_BROWSER_CLOSE` | `false` | Sign out when the browser closes. |
| `LOGIN_MAX_FAILURES` | `10` | Wrong passwords for one username before a pause. `0` turns the pause off. Applies to the sign-in page and the Admin sign-in page. |
| `LOGIN_LOCKOUT_MINUTES` | `15` | How long the pause lasts (wrong passwords, and wrong two-factor codes). |
| `TWO_FACTOR_REQUIRED` | `admins` | Who must give an authenticator-app code on top of their password: `admins`, `everyone` or `off`. Only for password sign-ins; SSO sign-ins use your identity provider's MFA. |

### Single sign-on

`SSO_PROTOCOL`, `SSO_ALLOWED_EMAIL_DOMAINS`, `SSO_ATTR_STUDENT_ID`,
`SSO_ADMIN_GROUPS`, `LOCAL_LOGIN` and about 25 others: all are explained in
[Single sign-on: every SSO setting](single-sign-on.md#every-sso-setting).

### Look and feel

| Setting | Default | What it does |
|---|---|---|
| `HICSUM_SITE_NAME` | `Hicsum` | Name in the page header and browser tab, such as `Attendance`. |
| `HICSUM_INSTITUTION_NAME` | empty | Shown on printed reports. |
| `HICSUM_LMS_NAME` | `Brightspace` | What instructors call your LMS (for example a local name for Brightspace), used in roster and gradebook help text. |
| `THEME_DIR` | none | A folder of template overrides ([Your own look](#your-own-look)). |

### Check-in

| Setting | Default | What it does |
|---|---|---|
| `CHECKIN_CODE_SECONDS` | `30` | How often the code on the projector changes. A photo of an old code stops working after this. |
| `CHECKIN_MAX_MINUTES` | `20` | Check-in closes by itself after this many minutes. |
| `CHECKIN_EXTENDED_MINUTES` | `10` | Extra minutes for students marked **Extra check-in time** on the roster. |
| `CHECKIN_MAX_ATTEMPTS` | `10` | Wrong codes a student may enter per check-in. After that they ask the instructor to mark them. |
| `CHECKIN_LOCATION_ALLOWED` | `false` | Lets instructors turn on the optional location check. See [Check-in safeguards](security.md#check-in-safeguards-optional). |

### Records

| Setting | Default | What it does |
|---|---|---|
| `RETENTION_DAYS_AFTER_TERM` | `0` | Days to keep a term's records after it ends; the nightly job then deletes the term. `0` keeps everything. Your records retention schedule decides this. |
| `STUDENT_SELF_VIEW` | `true` | Students can see their own marks and totals (each instructor can turn it off for a section). |
| `HICSUM_NOTES_ENABLED` | `true` | Instructors can add a short note to a mark. |
| `ABSENCE_STREAK_ALERT` | `3` | The on-screen alert to the instructor after this many absences in a row. `0` turns it off. No email is sent. |

### Absence alert emails (optional)

| Setting | Default | What it does |
|---|---|---|
| `ABSENCE_EMAILS` | `false` | Lets instructors turn on alert emails to students after a number of absences. |
| `ABSENCE_EMAILS_TO_ADVISORS` | `false` | Also lets them copy the advisor listed on the roster. Ask your registrar first. |
| `EMAIL_HOST` | none | Your SMTP relay. Without it, emails are written to the log instead of sent. |
| `EMAIL_PORT` | `587` | SMTP port. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | empty | SMTP login, if the relay needs one. |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `true` / `false` | STARTTLS (port 587) or TLS from the start (port 465). Not both. |
| `DEFAULT_FROM_EMAIL` | `attendance@localhost` | The From address. Use one your mail team approves, so alerts aren't marked as spam. |

### Rosters and the nightly job

| Setting | Default | What it does |
|---|---|---|
| `ROSTER_CSV_DIR` | none | Folder with the registrar's nightly CSV files ([Rosters](rosters.md)). Empty: no roster sync. |
| `NIGHTLY_AT` | `02:30` | When the nightly job runs, in `TIME_ZONE`. Read by the Docker `jobs` container, the Linux service timer and the Windows scheduled task (re-run the Windows installer after changing it). |

### Logs

| Setting | Default | What it does |
|---|---|---|
| `LOG_FORMAT` | `text` | `json` for a log system such as Splunk or Elastic. |
| `LOG_LEVEL` | `INFO` | `WARNING` for less, `DEBUG` for more (not on a real server for long). |
| `LOG_FILE` | none | Also write the log to this file (rotated at 10 MB). |

### Running the app (Docker image and start-up)

| Setting | Default | What it does |
|---|---|---|
| `RUN_MIGRATIONS` | `true` | Docker image only. `false` when several copies start together; run `python manage.py migrate` once per update instead. |
| `WEB_CONCURRENCY` | `3` | Docker image only: how many gunicorn worker processes to run. |
| `PORT` | `8000` | Docker image only: the port the app listens on. Cloud platforms such as Cloud Run set it for you. |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD`, `DJANGO_SUPERUSER_EMAIL` | none | If the username and password are set and that user doesn't exist, start-up creates it as a superuser. Used by the cloud guides; remove the password afterwards. The example password `change-me` is refused. |
| `HICSUM_ENV_FILE` | `.env` next to the code | Where to read settings from. The Windows install sets it. |

### Docker Compose and the helper script

These are read by `docker-compose.yml` and `hicsum.sh`, not by the app.
`sudo ./hicsum.sh configure` writes most of them.

| Setting | Default | What it does |
|---|---|---|
| `POSTGRES_PASSWORD` | none | Password for the bundled PostgreSQL. |
| `SITE_ADDRESS` | `localhost` | The web address for the bundled Caddy HTTPS server. |
| `COMPOSE_PROFILES` | none | `https` also runs Caddy; empty means no Caddy (you have your own proxy). |
| `HTTPS_MODE` | `automatic` | `automatic` (Let's Encrypt), `own-certificate` (files in `data/certs/`) or `test-certificate`. |
| `APP_PORT` | `127.0.0.1:8000` | Where the app listens on the server. `0.0.0.0:8000` lets another computer's web server reach it. |
| `BACKUP_KEEP` | `14` | How many backups `hicsum.sh backup` keeps. |
| `BACKUP_PASSPHRASE_FILE` | made by `configure` on new installs | A file holding a passphrase; backups are then encrypted with it (AES-256). Keep a copy of the passphrase off the server. Also used by the Linux service install. |
| `BACKUP_OFFSITE_DEST` | empty | A second place every backup is copied to as it is made: a folder (a mounted network share) or an rclone remote (`remote:hicsum`). `hicsum.sh check` warns when the copies stop working. Also used by the Linux service install. |
| `SSO_SECRET_EXPIRES` | empty | When the single sign-on client secret or certificate expires (YYYY-MM-DD). `hicsum.sh check` warns 30 days ahead and fails once it has passed. `hicsum.sh sso` records it for you. |
| `ALERT_EMAILS` | empty | Who the hourly health check emails about problems (comma-separated). Empty: every superuser with an email address. |
| `BACKUP_MAX_AGE_HOURS` | `26` | The Site check page goes red when no backup has been recorded in this many hours. `0` turns the check off, for sites whose database team backs up the database themselves. |
| `AUTO_UPDATES` | `fixes` | What the Sunday update job (Docker installs) may install by itself: `fixes` (fix releases), `all` (also feature releases after `AUTO_UPDATE_WAIT_DAYS`), or `off`. |
| `AUTO_UPDATE_WAIT_DAYS` | `7` | With `AUTO_UPDATES=all`, how long a feature release must have been out before it is installed. |

---

## Commands

Run these as `python manage.py <command>`; see
[Running a command on your setup](install/set-up.md#running-a-command-on-your-setup).

| Command | What it does |
|---|---|
| `run_nightly` | Roster sync (if `ROSTER_CSV_DIR` is set), absence alert emails (if turned on), clearing check-in device records, and the retention purge. `--forever` keeps running and does it nightly at `NIGHTLY_AT` (the Docker `jobs` container) |
| `sync_rosters [--dir PATH]` | Reads the registrar's CSV files ([Rosters](rosters.md)) |
| `send_absence_alerts [--dry-run]` | Sends the absence alerts that are due (also part of `run_nightly`). `--dry-run` lists them without sending |
| `purge_expired_terms [--dry-run]` | Deletes terms past `RETENTION_DAYS_AFTER_TERM` |
| `createsuperuser` | Creates an administrator who can sign in with a password (the break-glass account) |
| `changepassword USERNAME` | Sets a new password for an account |
| `setup_site` | Creates the first superuser from `DJANGO_SUPERUSER_*` (runs at start-up) |
| `migrate` | Applies database updates (runs at start-up unless `RUN_MIGRATIONS=false`) |
| `check --deploy` | Django's own checks for production settings |
| `check_health [--no-email]` | Checks backups, jobs, database and SSO, and emails administrators about problems (the bundled installs run it hourly) |
| `smoke_test [--url ...]` | Asks the running site for its pages, like a visitor; the update commands run it and roll back when it fails |
| `record_backup [--offsite\|--verified] [--failed] [--note ...]` | Tells Hicsum a backup (or offsite copy, or restore test) happened, for the Site check page. The bundled backup commands run it for you |
| `record_update RESULT [--note ...] [--email]` | Tells Hicsum what an update did (the update commands run it for you) |
| `reset_two_factor USERNAME` | Resets two-factor sign-in for someone who lost their phone; they set their app up again at the next sign-in |
| `load_demo --yes` | Fictional data, for trial copies only |

The Docker helper adds its own commands (`start`, `stop`, `check`, `backup`,
`restore`, `update` and more): see
[the cheat sheet](install/linux-docker.md#appendix-c-command-cheat-sheet).

## The nightly job

`run_nightly` should run once a night. Each setup schedules it for you:

| Setup | How |
|---|---|
| Linux with Docker | The `jobs` container (`run_nightly --forever`) |
| Linux without Docker | The `hicsum-nightly.timer` systemd timer |
| Windows Server | The **Hicsum nightly jobs** scheduled task |
| Azure Container Apps | A scheduled Container Apps job ([Azure guide](install/azure.md)) |
| AWS ECS | An EventBridge Scheduler schedule ([AWS guide](install/aws.md)) |
| Google Cloud Run | A Cloud Run job run by Cloud Scheduler ([Google Cloud guide](install/google-cloud.md)) |
| Anything else | Your scheduler, running `python manage.py run_nightly` once a night |

If one step fails (for example a roster file is malformed), the log says
`Roster sync failed` or `Absence alerts failed` and the other steps still run.

## Accounts and roles

| Role | Can do | How someone gets it |
|---|---|---|
| Student | Check in; see their own record if allowed | Single sign-on, matched to a roster entry by email or student ID |
| Teaching assistant | Take attendance in their sections; export only if **Can export** is ticked | `staff.csv`, or **Admin, Sections**, section staff |
| Instructor | Everything in their own sections | `staff.csv`, or **Admin, Sections**, section staff |
| Administrator (**Staff status**) | Every section, the **Last attended** report, and **Admin** | **Admin, Users**, or `SSO_ADMIN_GROUPS` |
| Superuser | Everything, and password sign-in when `LOCAL_LOGIN=admins-only` | `createsuperuser` |

There are no chair, advisor or registrar roles; see [decisions.md](decisions.md).
Every change to marks, rosters, settings and roles is in the audit trail
(**Admin, Audit events**), which administrators can read but not edit.

## Your own look

`HICSUM_SITE_NAME` and `HICSUM_INSTITUTION_NAME` cover most institutions. For
deeper changes, any page template can be replaced without changing the code.
Set `THEME_DIR` to a folder and put copies of the templates you want to change
in it, at the same relative path. For example, to change the header and
footer on every page:

```text
/srv/hicsum-theme/
└── base.html      # copied from templates/base.html
```

With Docker Compose, mount the folder into the container (in a
`docker-compose.override.yml` next to `docker-compose.yml`):

```yaml
services:
  app:
    volumes:
      - /srv/hicsum-theme:/theme:ro
    environment:
      THEME_DIR: /theme
```

Keep overrides small, start from the version you are running, and re-check
them after each update. Keep the page structure (headings, labels, landmarks)
and color contrast so the site stays accessible; see
[Accessibility](accessibility.md).

## Backups, updates and monitoring

### Backups

The database holds everything that matters: rosters, attendance, notes and
the audit trail. Also keep the settings file (`.env`), since it holds the
secret key and passwords, and the `data` folder if you use roster files or
your own certificate.

- **Linux with Docker:** `sudo ./hicsum.sh backup` and `restore`, scheduled
  with `schedule-jobs` ([Part 9](install/linux-docker.md#part-9-backups-and-restoring)).
- **Linux without Docker:** the `hicsum-backup.timer`
  ([step 7](install/linux-service.md)).
- **Windows and the cloud:** your database's own backups; each guide says how.

Backups hold confidential student records. Encrypt them
(`BACKUP_PASSPHRASE_FILE`, or encrypted storage), limit who can read them,
keep a copy off the server, and test a restore. See
[Security: backups](security.md#backups).

### Updates

On a Docker install, `sudo ./hicsum.sh update` backs up, moves to the newest
released version (`--to vX.Y.Z` picks one), restarts and checks the site
really works (the smoke test). **A failed update undoes itself**: the code
and the database go back to the backup made moments before, and
`sudo ./hicsum.sh rollback` undoes the last update by hand.

`sudo ./hicsum.sh schedule-jobs` also schedules `update --auto` every Sunday
at 3:30 AM: it installs what `AUTO_UPDATES` allows (fix releases by default),
with the same backup-first-and-roll-back-on-failure safety, and emails
administrators when it installed, held back or rolled back an update. A new
major version, or a release whose notes have "Upgrading" steps, is never
installed automatically.

Each install guide has an "Updating" section, including how to go back. Read
the release notes ([CHANGELOG](../CHANGELOG.md)) first for updates you run by
hand, and update outside class hours. Django 5.2 is a long-term-support
release with security fixes into 2028.

### Monitoring

- `/healthz` answers `ok` when the app and its database work. Point an uptime
  check at it.
- The app writes its log and the audit trail to standard output (Docker,
  systemd); on Windows it is in `C:\Hicsum\logs`. `LOG_FORMAT=json` suits a log system. Ask
  your security office whether these logs should go to the central log system.
- The **Site check** page (signed in as an administrator: the Site check link,
  or `/manage/site-check/`) grades the settings and jobs that matter: debug
  mode, HTTPS, backups and their offsite copies and restore tests, the
  nightly job, updates, SSO secret expiry, two-factor sign-in and more.
- `manage.py check_health` runs the same job checks every hour (the installers
  schedule it) and **emails administrators** (`ALERT_EMAILS`) when something
  breaks: once when it appears, daily while it lasts, and once when fixed.
- On Docker, `sudo ./hicsum.sh check` reports problems it can find from the
  outside: the database, HTTPS, the jobs container, missing administrators or
  terms, alert emails without a mail server, and more.
- Watch the nightly job's output for `Roster sync failed` or
  `Absence alerts failed`.

## Security and privacy checklist

- [ ] HTTPS everywhere, with HSTS once stable.
- [ ] Single sign-on turned on, `SSO_ALLOWED_EMAIL_DOMAINS` set, and
      `LOCAL_LOGIN=admins-only`.
- [ ] One break-glass superuser with a strong password in an approved
      password manager; no shared accounts.
- [ ] Few administrators, since they see every section.
- [ ] `RETENTION_DAYS_AFTER_TERM` set from your records retention schedule.
- [ ] Location check and advisor emails turned on only if your security
      office and registrar agree.
- [ ] Backups encrypted, copied off the server, and restore tested.
- [ ] `.env` readable only by the app and administrators (the installers do
      this).
- [ ] Logs kept as long as your security office requires.
- [ ] Server and Hicsum updates applied promptly.

The full picture, including privacy law, the audit trail and a security
review summary, is in [Security and privacy](security.md). The go-live
checklist is in [Set up Hicsum for your institution](install/set-up.md#go-live-checklist).
