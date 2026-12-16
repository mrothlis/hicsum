"""The Site check page and the health alerts.

Each check looks at one setting or job and says green ("ok"), yellow
("warn"), red ("fail") or gray ("info": not used on this site). Checks marked
``alert`` are also what ``manage.py check_health`` emails administrators
about.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import dateformat, timezone

from .models import Heartbeat

OK, WARN, FAIL, INFO = "ok", "warn", "fail", "info"
LABELS = {OK: "Good", WARN: "Check this", FAIL: "Needs fixing", INFO: "Not used"}
# How often check_health is expected to run (hourly), with room to spare.
HEALTH_CHECK_LATE = timedelta(hours=3)
# The nightly job should run every night; two missed nights is a problem.
NIGHTLY_LATE = timedelta(hours=50)
# The update job runs weekly; a little over a week late is worth a look.
UPDATE_JOB_LATE = timedelta(days=9)
# The restore test runs monthly; past this, someone turned it off or it is stuck.
RESTORE_TEST_LATE = timedelta(days=40)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}


@dataclass
class Check:
    key: str
    title: str
    status: str
    summary: str
    alert: bool = False  # check_health emails about it when it is a problem

    @property
    def label(self) -> str:
        return LABELS[self.status]

    @property
    def is_problem(self) -> bool:
        return self.status in (FAIL, WARN)


def _ago(when) -> str:
    seconds = int((timezone.now() - when).total_seconds())
    if seconds < 3600:
        n, unit = max(1, seconds // 60), "minute"
    elif seconds < 2 * 86400:
        n, unit = seconds // 3600, "hour"
    else:
        n, unit = seconds // 86400, "day"
    return f"{n} {unit}{'s' if n != 1 else ''} ago"


def mail_configured() -> bool:
    return settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend" or bool(settings.EMAIL_HOST)


def alert_recipients() -> list[str]:
    """ALERT_EMAILS, or else every active superuser who has an email address."""
    if settings.ALERT_EMAILS:
        return list(dict.fromkeys(settings.ALERT_EMAILS))
    emails = (
        get_user_model()
        .objects.filter(is_superuser=True, is_active=True)
        .exclude(email="")
        .order_by("pk")
        .values_list("email", flat=True)
    )
    return list(dict.fromkeys(emails))


# --- Settings --------------------------------------------------------------------


def debug() -> Check:
    if settings.DEBUG:
        return Check(
            "debug",
            "Debug mode",
            FAIL,
            "DJANGO_DEBUG is on. Error pages show settings and code to anyone. Turn it off on any server "
            "people other than you can reach.",
        )
    return Check("debug", "Debug mode", OK, "DJANGO_DEBUG is off.")


def secret_key() -> Check:
    key = settings.SECRET_KEY or ""
    if key.startswith(("insecure-", "change-me")) or len(key) < 32:
        return Check(
            "secret-key",
            "Secret key",
            FAIL,
            "DJANGO_SECRET_KEY is the built-in development value or too short. Anyone who knows it can sign in "
            "as anyone. Set a long random one.",
        )
    return Check("secret-key", "Secret key", OK, f"Set ({len(key)} characters). It is never shown.")


def allowed_hosts() -> Check:
    hosts = settings.ALLOWED_HOSTS
    if "*" in hosts:
        return Check(
            "allowed-hosts",
            "Allowed web addresses",
            FAIL,
            "DJANGO_ALLOWED_HOSTS includes *, so the site answers to any name. List only your site's address.",
        )
    real = [h for h in hosts if h not in LOCAL_HOSTS]
    if not real:
        return Check(
            "allowed-hosts",
            "Allowed web addresses",
            WARN,
            "Only this computer (localhost) is allowed. Add your site's address to DJANGO_ALLOWED_HOSTS before "
            "anyone else uses it.",
        )
    return Check("allowed-hosts", "Allowed web addresses", OK, "The site answers to: " + ", ".join(real) + ".")


def https(request=None) -> Check:
    if request is not None and request.is_secure():
        if not settings.SESSION_COOKIE_SECURE:
            return Check(
                "https",
                "HTTPS",
                WARN,
                "This page came over HTTPS, but sign-in cookies may also be sent over plain HTTP. "
                "Set DJANGO_BEHIND_HTTPS_PROXY=true (or DJANGO_SSL_REDIRECT=true).",
            )
        return Check("https", "HTTPS", OK, "Pages are served over HTTPS and sign-in cookies are HTTPS-only.")
    host = request.get_host().split(":")[0] if request is not None else ""
    if settings.DEBUG or host in LOCAL_HOSTS:
        return Check(
            "https",
            "HTTPS",
            WARN,
            "This page came over plain HTTP. That's fine for a test copy on your own computer; "
            "a real site needs HTTPS.",
        )
    return Check(
        "https",
        "HTTPS",
        FAIL,
        "This page came over plain HTTP, so passwords and sign-ins travel unencrypted. Turn on HTTPS "
        "(your install guide's HTTPS step). If HTTPS is on at a proxy, set DJANGO_BEHIND_HTTPS_PROXY=true.",
    )


def database() -> Check:
    vendor = connection.vendor
    names = {"postgresql": "PostgreSQL", "microsoft": "SQL Server", "mysql": "MySQL or MariaDB", "sqlite": "SQLite"}
    name = names.get(vendor, vendor)
    if vendor == "sqlite":
        return Check(
            "database",
            "Database",
            WARN,
            "SQLite, a single file. Fine for a trial or a test copy; use PostgreSQL, SQL Server or MySQL "
            "for the real site.",
        )
    return Check("database", "Database", OK, f"{name}.")


def migrations() -> Check:
    try:
        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception as exc:  # the database isn't reachable
        return Check("migrations", "Database is up to date", FAIL, f"Couldn't read the database: {exc}", alert=True)
    if pending:
        return Check(
            "migrations",
            "Database is up to date",
            FAIL,
            f"{len(pending)} database update(s) haven't been applied, so some pages may fail. "
            "Run manage.py migrate (Docker installs do this when they start).",
            alert=True,
        )
    return Check("migrations", "Database is up to date", OK, "Every database update is applied.", alert=True)


def email() -> Check:
    title = "Email"
    if not mail_configured():
        return Check(
            "email",
            title,
            WARN,
            "Not set up, so nobody is emailed about problems or absences. Set EMAIL_HOST to your "
            "institution's mail relay.",
        )
    if settings.DEFAULT_FROM_EMAIL.endswith("@localhost"):
        return Check(
            "email",
            title,
            WARN,
            "Set DEFAULT_FROM_EMAIL to the sender address your IT department approved; most relays refuse "
            "the placeholder.",
        )
    recipients = alert_recipients()
    if not recipients:
        return Check(
            "email",
            title,
            WARN,
            "Nobody gets alerts. Set ALERT_EMAILS, or give a superuser an email address.",
        )
    relay = f"{settings.EMAIL_HOST}:{settings.EMAIL_PORT}" if settings.EMAIL_HOST else settings.EMAIL_BACKEND
    count = len(recipients)
    return Check(
        "email",
        title,
        OK,
        f"Sent through {relay} from {settings.DEFAULT_FROM_EMAIL}. Alerts go to {count} "
        f"address{'es' if count != 1 else ''}.",
    )


def sso() -> Check:
    if settings.SSO_ENABLED:
        extra = " Only superusers can use a password." if settings.LOCAL_LOGIN == "admins-only" else ""
        expires = settings.SSO_SECRET_EXPIRES
        if expires is not None:
            days = (expires - timezone.localdate()).days
            when = dateformat.format(expires, "N j, Y")
            if days < 0:
                return Check(
                    "sso",
                    "Single sign-on",
                    FAIL,
                    f"The SSO client secret or certificate expired on {when}. Sign-in through your identity "
                    "provider is probably broken. Register a new one and update the settings "
                    "(sudo ./hicsum.sh sso).",
                    alert=True,
                )
            if days <= 30:
                return Check(
                    "sso",
                    "Single sign-on",
                    WARN,
                    f"On ({settings.SSO_PROTOCOL.upper()}).{extra} The SSO client secret or certificate expires "
                    f"on {when}, in {days} days. Register a new one with your identity team now, before "
                    "sign-in breaks (sudo ./hicsum.sh sso).",
                    alert=True,
                )
            extra += f" The client secret or certificate expires {when}."
        return Check("sso", "Single sign-on", OK, f"On ({settings.SSO_PROTOCOL.upper()}).{extra}", alert=True)
    return Check("sso", "Single sign-on", INFO, "Off. People sign in with usernames and passwords.")


def two_factor() -> Check:
    policy = settings.TWO_FACTOR_REQUIRED
    if policy == "off":
        return Check(
            "two-factor",
            "Two-factor sign-in",
            WARN,
            "Off: a stolen password is enough to sign in. Set TWO_FACTOR_REQUIRED=admins (or everyone). "
            "People signing in through SSO use your identity provider's MFA instead.",
        )
    who = "administrators" if policy == "admins" else "everyone"
    return Check(
        "two-factor",
        "Two-factor sign-in",
        OK,
        f"Required for {who} who sign in with a password. SSO sign-ins use your identity provider's MFA.",
    )


# --- Jobs ------------------------------------------------------------------------


def health_job() -> Check:
    title = "Health alerts job"
    beat = Heartbeat.get(Heartbeat.HEALTH_CHECK)
    if beat is None:
        return Check(
            "health-job",
            title,
            WARN,
            "manage.py check_health has never run, so nobody is told about problems. The bundled installs "
            "schedule it hourly; see docs/admin-reference.md.",
        )
    if timezone.now() - beat.last > HEALTH_CHECK_LATE:
        return Check(
            "health-job",
            title,
            WARN,
            f"check_health last ran {_ago(beat.last)}. It should run every hour; check the scheduled task.",
        )
    return Check("health-job", title, OK, f"check_health last ran {_ago(beat.last)}.")


def nightly_job() -> Check:
    title = "Nightly jobs"
    beat = Heartbeat.get(Heartbeat.NIGHTLY)
    if beat is None:
        return Check(
            "nightly",
            title,
            WARN,
            "run_nightly has never reported in. It sends absence alerts and applies the retention rules; "
            "the bundled installs run it every night.",
            alert=True,
        )
    if not beat.ok:
        return Check(
            "nightly", title, FAIL, f"The last nightly run ({_ago(beat.last)}) failed: {beat.detail}", alert=True
        )
    if timezone.now() - beat.last > NIGHTLY_LATE:
        return Check(
            "nightly",
            title,
            WARN,
            f"The last nightly run was {_ago(beat.last)}. It should run every night; check the scheduled task.",
            alert=True,
        )
    return Check("nightly", title, OK, f"The last nightly run was {_ago(beat.last)}.", alert=True)


def backups() -> Check:
    title = "Backups"
    hours = settings.BACKUP_MAX_AGE_HOURS
    if hours <= 0:
        return Check(
            "backups",
            title,
            INFO,
            "Not checked by Hicsum (BACKUP_MAX_AGE_HOURS is 0). Make sure your database team or "
            "platform backs up the database.",
            alert=True,
        )
    beat = Heartbeat.get(Heartbeat.BACKUP)
    if beat is None:
        return Check(
            "backups",
            title,
            WARN,
            "Hicsum hasn't heard about a backup. Schedule nightly backups; if another tool makes them, "
            "have it run manage.py record_backup afterwards, or set BACKUP_MAX_AGE_HOURS=0.",
        )
    if not beat.ok:
        return Check("backups", title, FAIL, f"The last backup ({_ago(beat.last)}) failed: {beat.detail}", alert=True)
    if timezone.now() - beat.last > timedelta(hours=hours):
        return Check(
            "backups",
            title,
            FAIL,
            f"The last backup was {_ago(beat.last)}; one is expected every {hours} hours. Check the scheduled backup.",
            alert=True,
        )
    detail = f" ({beat.detail})" if beat.detail else ""
    return Check("backups", title, OK, f"The last backup was {_ago(beat.last)}{detail}.", alert=True)


def offsite_backups() -> Check:
    title = "Offsite backup copies"
    dest = settings.BACKUP_OFFSITE_DEST
    beat = Heartbeat.get(Heartbeat.BACKUP_OFFSITE)
    if not dest and beat is None:
        return Check(
            "offsite",
            title,
            INFO,
            "Backups stay on this server, so losing the server loses them too. Set BACKUP_OFFSITE_DEST "
            "to a mounted folder or rclone remote and each backup is copied there as it is made.",
        )
    if beat is None:
        return Check(
            "offsite",
            title,
            WARN,
            "BACKUP_OFFSITE_DEST is set, but no offsite copy has been made yet. The next backup makes one.",
            alert=True,
        )
    if not beat.ok:
        return Check(
            "offsite",
            title,
            FAIL,
            f"Copying the last backup offsite ({_ago(beat.last)}) failed: {beat.detail}",
            alert=True,
        )
    hours = settings.BACKUP_MAX_AGE_HOURS
    if hours > 0 and timezone.now() - beat.last > timedelta(hours=hours):
        return Check(
            "offsite",
            title,
            FAIL,
            f"The last offsite copy was {_ago(beat.last)}; one is made with every backup. Check the "
            "scheduled backup and the offsite destination.",
            alert=True,
        )
    detail = f" ({beat.detail})" if beat.detail else ""
    return Check("offsite", title, OK, f"The last backup was copied offsite {_ago(beat.last)}{detail}.", alert=True)


def restore_test() -> Check:
    title = "Backup restore test"
    beat = Heartbeat.get(Heartbeat.BACKUP_VERIFIED)
    if beat is None:
        return Check(
            "restore-test",
            title,
            WARN,
            "No backup has been restore-tested yet, so nobody knows the backups actually work. "
            "sudo ./hicsum.sh schedule-jobs sets up a monthly test (verify-backup).",
        )
    if not beat.ok:
        return Check(
            "restore-test",
            title,
            FAIL,
            f"The last restore test ({_ago(beat.last)}) failed: {beat.detail} Until this is fixed, "
            "assume the backups cannot be restored.",
            alert=True,
        )
    if timezone.now() - beat.last > RESTORE_TEST_LATE:
        return Check(
            "restore-test",
            title,
            WARN,
            f"The last restore test was {_ago(beat.last)}. It should run monthly; check the scheduled task.",
            alert=True,
        )
    detail = f" ({beat.detail})" if beat.detail else ""
    return Check("restore-test", title, OK, f"A backup was restored and checked {_ago(beat.last)}{detail}.", alert=True)


def updates() -> Check:
    """What the weekly update job last reported (hicsum.sh update --auto)."""
    title = "Updates"
    beat = Heartbeat.get(Heartbeat.UPDATE)
    if beat is None:
        return Check(
            "updates",
            title,
            INFO,
            "No update job has reported in. On Linux with Docker, sudo ./hicsum.sh schedule-jobs turns on "
            "weekly automatic updates; other installs are updated by hand each term (see the install guide).",
        )
    when = _ago(beat.last)
    if not beat.ok:
        # An update that failed outright stays a problem until someone fixes or
        # rolls it back, so check_health keeps raising it.
        return Check("updates", title, FAIL, f"{when}: {beat.detail}", alert=True)
    if "rolled back" in beat.detail:
        # The site is fine (it was put back) and the update report already went out.
        return Check(
            "updates", title, WARN, f"{when}: {beat.detail} Please report it (SUPPORT.md); the next run tries again."
        )
    if timezone.now() - beat.last > UPDATE_JOB_LATE:
        return Check(
            "updates",
            title,
            WARN,
            f"The weekly update job last reported {when}; it should run every Sunday. Check the scheduled "
            "jobs (sudo ./hicsum.sh schedule-jobs).",
        )
    return Check("updates", title, OK, f"Last run {when}: {beat.detail}", alert=True)


def time_zone() -> Check:
    import os

    now = dateformat.format(timezone.localtime(), r"g:i A \o\n F j")
    if not os.environ.get("TIME_ZONE"):
        return Check(
            "time-zone",
            "Time zone",
            WARN,
            f"Not set, so Hicsum uses {settings.TIME_ZONE}; it thinks it is {now}. Set TIME_ZONE to your "
            "institution's time zone (for example America/Chicago or Europe/London). Check-in windows "
            "open and close by this clock.",
        )
    return Check("time-zone", "Time zone", OK, f"{settings.TIME_ZONE}. Hicsum thinks it is {now}.")


def retention() -> Check:
    days = settings.RETENTION_DAYS_AFTER_TERM
    if days <= 0:
        return Check(
            "retention",
            "Data retention",
            WARN,
            "RETENTION_DAYS_AFTER_TERM is 0, so attendance records are kept forever. Set how long to keep "
            "records after a term ends, to match your institution's retention schedule.",
        )
    return Check(
        "retention",
        "Data retention",
        OK,
        f"Records are removed {days} days after their term ends (RETENTION_DAYS_AFTER_TERM).",
    )


# --- Putting them together -----------------------------------------------------


def run_all(request=None) -> list[Check]:
    """Every check, in the order the Site check page shows them."""
    return [
        debug(),
        secret_key(),
        allowed_hosts(),
        https(request),
        updates(),
        sso(),
        two_factor(),
        email(),
        health_job(),
        nightly_job(),
        backups(),
        offsite_backups(),
        restore_test(),
        time_zone(),
        migrations(),
        database(),
        retention(),
    ]


def alert_checks() -> list[Check]:
    """What check_health emails about: the jobs and things that break without anyone touching them."""
    return [
        nightly_job(),
        backups(),
        offsite_backups(),
        restore_test(),
        sso(),
        migrations(),
        updates(),
    ]


def summary(checks: list[Check]) -> dict:
    counts = {s: sum(1 for c in checks if c.status == s) for s in (OK, WARN, FAIL, INFO)}
    return {"checks": checks, "counts": counts, "worst": FAIL if counts[FAIL] else WARN if counts[WARN] else OK}
