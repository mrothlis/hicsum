"""Health alerts: email administrators when check_health finds a problem.

Each problem is emailed when it first appears, again every 24 hours while it
lasts, and once more when it is fixed. HealthAlert rows remember what was
sent, so an hourly job doesn't send the same email every hour.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from . import audit, sitecheck
from .models import HealthAlert, Heartbeat

log = logging.getLogger(__name__)

REPEAT = timedelta(hours=24)


@dataclass
class Outcome:
    problems: list = field(default_factory=list)  # every current problem (sitecheck.Check)
    new: list = field(default_factory=list)
    repeated: list = field(default_factory=list)
    fixed: list = field(default_factory=list)  # HealthAlert rows that were active and are now fine
    sent: bool = False
    recipients: int = 0

    @property
    def to_send(self) -> bool:
        return bool(self.new or self.repeated or self.fixed)


def compose(outcome: Outcome) -> tuple[str, str]:
    site = settings.SITE_URL
    count = len(outcome.problems)
    if count:
        subject = f"{count} problem{'s' if count != 1 else ''} need{'s' if count == 1 else ''} attention"
        if outcome.new:
            subject += ": " + ", ".join(c.title for c in outcome.new)
    else:
        subject = "Fixed: " + ", ".join(a.title for a in outcome.fixed)
    lines = [
        f"{settings.SITE_NAME}{' at ' + site if site else ''} checked itself at "
        f"{timezone.localtime():%Y-%m-%d %H:%M} ({settings.TIME_ZONE}).",
        "",
    ]
    if count:
        lines.append("Problems:")
        lines.append("")
        new_keys = {c.key for c in outcome.new}
        for c in outcome.problems:
            tag = "NEW" if c.key in new_keys else "STILL A PROBLEM"
            lines.append(f"{tag}: {c.title} ({c.label})")
            lines.append(f"  {c.summary}")
            lines.append("")
    if outcome.fixed:
        lines.append("Fixed since the last alert:")
        lines += [f"  {a.title}" for a in outcome.fixed]
        lines.append("")
    if site:
        lines.append(f"Every check: {site}/manage/site-check/")
    lines.append("")
    lines.append(
        "While a problem lasts this email comes again every 24 hours. You get it because your address "
        "is in ALERT_EMAILS, or you are a superuser."
    )
    return f"[{settings.SITE_NAME}] {subject}", "\n".join(lines)


def process(problems: list, now=None, send: bool = True) -> Outcome:
    """Compare today's problems with the alerts already sent, and email what changed."""
    now = now or timezone.now()
    outcome = Outcome(problems=problems)
    active = {a.key: a for a in HealthAlert.objects.filter(active=True)}
    seen = set()
    for check in problems:
        seen.add(check.key)
        row = active.get(check.key)
        if row is None:
            HealthAlert.objects.update_or_create(
                key=check.key,
                defaults={
                    "title": check.title,
                    "detail": check.summary,
                    "first_seen": now,
                    "last_seen": now,
                    "last_sent": None,
                    "active": True,
                    "resolved": None,
                },
            )
            outcome.new.append(check)
        else:
            row.title, row.detail, row.last_seen = check.title, check.summary, now
            row.save(update_fields=["title", "detail", "last_seen"])
            if row.last_sent is None or now - row.last_sent >= REPEAT:
                outcome.repeated.append(check)
    for key, row in active.items():
        if key not in seen:
            row.active, row.resolved = False, now
            row.save(update_fields=["active", "resolved"])
            if row.last_sent is not None:  # only say "fixed" about something we told people about
                outcome.fixed.append(row)
    if not send or not outcome.to_send:
        return outcome
    recipients = sitecheck.alert_recipients()
    outcome.recipients = len(recipients)
    if not recipients or not sitecheck.mail_configured():
        log.warning("health alert not sent (no recipients or EMAIL_HOST not set)")
        return outcome
    subject, body = compose(outcome)
    try:
        sent = send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
        outcome.sent = bool(sent)
    except Exception:
        log.exception("health alert email failed")
        return outcome
    if outcome.sent:
        keys = [c.key for c in outcome.new + outcome.repeated]
        HealthAlert.objects.filter(key__in=keys).update(last_sent=now)
        audit.record(
            "health.alert_sent",
            new=",".join(c.key for c in outcome.new),
            repeated=",".join(c.key for c in outcome.repeated),
            fixed=",".join(a.key for a in outcome.fixed),
            recipients=len(recipients),
        )
    return outcome


def run(send: bool = True) -> Outcome:
    problems = [c for c in sitecheck.alert_checks() if c.alert and c.is_problem]
    outcome = process(problems, send=send)
    Heartbeat.beat(Heartbeat.HEALTH_CHECK, ok=not problems, detail=f"{len(problems)} problem(s)")
    return outcome
