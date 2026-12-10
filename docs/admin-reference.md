# Administration reference

## Settings

Every setting is an environment variable, set in `.env` (Docker and the
Linux and Windows installs) or in your platform's configuration. `.env.example`
lists them all with comments. The main groups:

| Group | Settings |
|---|---|
| Required | `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `HICSUM_SITE_URL`, `DATABASE_URL` (or `POSTGRES_PASSWORD` with Docker), `TIME_ZONE` |
| HTTPS | `DJANGO_BEHIND_HTTPS_PROXY`, `DJANGO_SSL_REDIRECT`, `DJANGO_HSTS_SECONDS`, `SITE_ADDRESS`, `HTTPS_MODE` |
| Check-in | `CHECKIN_CODE_SECONDS` (30), `CHECKIN_MAX_MINUTES` (20), `CHECKIN_EXTENDED_MINUTES` (10), `CHECKIN_MAX_ATTEMPTS` (10) |
| Check-in safeguards | `CHECKIN_LOCATION_ALLOWED` (false) lets instructors turn on the location check. The other safeguards need no site setting |
| Records | `RETENTION_DAYS_AFTER_TERM` (0 = keep), `HICSUM_NOTES_ENABLED`, `ABSENCE_STREAK_ALERT` (3, the on-screen alert to instructors), `STUDENT_SELF_VIEW` (true) |
| Absence alert emails | `ABSENCE_EMAILS` (false), `ABSENCE_EMAILS_TO_ADVISORS` (false), and the mail server: `EMAIL_HOST`, `EMAIL_PORT` (587), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` (true), `EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`. Without `EMAIL_HOST`, emails are written to the log instead |
| Rosters | `ROSTER_CSV_DIR`, `NIGHTLY_AT` (02:30) |
| Sign-in | `SSO_*`, `LOCAL_LOGIN`, `LOGIN_MAX_FAILURES`, `LOGIN_LOCKOUT_MINUTES` |
| Logs | `LOG_FORMAT` (text or json), `LOG_LEVEL`, `LOG_FILE` |

## Commands

| Command | What it does |
|---|---|
| `python manage.py run_nightly` | Roster sync (if `ROSTER_CSV_DIR` is set), absence alert emails (if turned on), clearing check-in device records, and the retention purge. `--forever` keeps running and does it nightly at `NIGHTLY_AT` |
| `python manage.py sync_rosters [--dir PATH]` | Reads the registrar's CSV files ([Rosters](rosters.md)) |
| `python manage.py send_absence_alerts [--dry-run]` | Sends the absence alerts that are due (also part of `run_nightly`) |
| `python manage.py purge_expired_terms [--dry-run]` | Deletes terms past `RETENTION_DAYS_AFTER_TERM` |
| `python manage.py setup_site` | Creates the first administrator from `DJANGO_SUPERUSER_*` |
| `python manage.py load_demo --yes` | Fictional data, for trial copies only |

## Health check

`GET /healthz` answers `ok` when the database is reachable, for load
balancers and container platforms.

## Scheduling the nightly job on other hosts

- Linux without Docker: a cron line, `30 2 * * * cd /opt/attendance && .venv/bin/python manage.py run_nightly`
- Windows: Task Scheduler, daily, running the same command
- Azure Container Apps: a scheduled job with the same image and command
- AWS ECS: a scheduled task; Google Cloud: Cloud Scheduler with a Cloud Run job

## Adding people by hand

*Admin, Sections*: add a section and, under it, its instructors and teaching
assistants. Instructors and students must have accounts; with campus sign-in,
accounts are made on first sign-in and matched by email.
