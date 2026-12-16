"""The Site check page, the health alerts, and the heartbeat commands."""

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from hicsum import healthalerts, sitecheck
from hicsum.models import HealthAlert, Heartbeat

pytestmark = pytest.mark.django_db


def by_key(checks, key):
    return next(c for c in checks if c.key == key)


def test_run_all_covers_the_basics(rf):
    checks = sitecheck.run_all()
    keys = {c.key for c in checks}
    assert {"debug", "secret-key", "https", "backups", "restore-test", "two-factor", "updates", "nightly"} <= keys
    for c in checks:
        assert c.summary and c.label


def test_backups_check_follows_the_heartbeat(settings):
    settings.BACKUP_MAX_AGE_HOURS = 26
    assert by_key([sitecheck.backups()], "backups").status == sitecheck.WARN  # never heard of one
    Heartbeat.beat(Heartbeat.BACKUP, detail="hicsum-x.tar.gz.enc")
    assert sitecheck.backups().status == sitecheck.OK
    Heartbeat.objects.filter(key=Heartbeat.BACKUP).update(last=timezone.now() - timedelta(hours=30))
    assert sitecheck.backups().status == sitecheck.FAIL
    Heartbeat.beat(Heartbeat.BACKUP, ok=False, detail="disk full")
    assert sitecheck.backups().status == sitecheck.FAIL
    settings.BACKUP_MAX_AGE_HOURS = 0
    assert sitecheck.backups().status == sitecheck.INFO


def test_update_check_reads_the_heartbeat():
    assert sitecheck.updates().status == sitecheck.INFO
    call_command("record_update", "updated", stdout=StringIO())
    assert sitecheck.updates().status == sitecheck.OK
    call_command("record_update", "rolled-back", stdout=StringIO())
    assert sitecheck.updates().status == sitecheck.WARN
    call_command("record_update", "failed", stdout=StringIO())
    assert sitecheck.updates().status == sitecheck.FAIL


def test_record_backup_command_writes_each_heartbeat():
    out = StringIO()
    call_command("record_backup", "--note", "hicsum-1.tar.gz.enc", stdout=out)
    call_command("record_backup", "--offsite", "--note", "to /mnt/backups", stdout=out)
    call_command("record_backup", "--verified", "--failed", "--note", "wrong passphrase", stdout=out)
    assert Heartbeat.get(Heartbeat.BACKUP).ok
    assert Heartbeat.get(Heartbeat.BACKUP_OFFSITE).detail == "to /mnt/backups"
    assert not Heartbeat.get(Heartbeat.BACKUP_VERIFIED).ok


def test_alerts_are_sent_once_then_repeated_then_resolved(settings):
    settings.EMAIL_HOST = ""  # console backend counts as configured
    settings.ALERT_EMAILS = ["it@example.edu"]
    problem = sitecheck.Check("backups", "Backups", sitecheck.FAIL, "The last backup failed.", alert=True)
    outcome = healthalerts.process([problem])
    assert [c.key for c in outcome.new] == ["backups"] and outcome.sent
    assert len(mail.outbox) == 1 and "Backups" in mail.outbox[0].subject
    # The same problem an hour later: no new email.
    outcome = healthalerts.process([problem])
    assert not outcome.new and not outcome.repeated and not outcome.to_send
    # A day later it is still broken: emailed again.
    HealthAlert.objects.update(last_sent=timezone.now() - timedelta(hours=25))
    outcome = healthalerts.process([problem])
    assert [c.key for c in outcome.repeated] == ["backups"] and outcome.sent
    # Fixed: one goodbye email, and the row closes.
    outcome = healthalerts.process([])
    assert [a.key for a in outcome.fixed] == ["backups"] and outcome.sent
    assert mail.outbox[-1].subject.startswith("[Hicsum] Fixed:")
    assert not HealthAlert.objects.filter(active=True).exists()


def test_alert_recipients_fall_back_to_superusers(settings):
    settings.ALERT_EMAILS = []
    get_user_model().objects.create_user("boss", "boss@example.edu", "x-Pass-word-123", is_superuser=True)
    get_user_model().objects.create_user("quiet", "", "x-Pass-word-123", is_superuser=True)
    assert sitecheck.alert_recipients() == ["boss@example.edu"]


def test_check_health_command_prints_and_beats(settings):
    settings.BACKUP_MAX_AGE_HOURS = 26
    out = StringIO()
    call_command("check_health", "--no-email", stdout=out)
    assert "PROBLEM" in out.getvalue()
    assert Heartbeat.get(Heartbeat.HEALTH_CHECK) is not None


def test_record_update_email_goes_to_administrators(settings):
    settings.ALERT_EMAILS = ["it@example.edu"]
    out = StringIO()
    call_command("record_update", "rolled-back", "--note", "v9 failed and was rolled back.", "--email", stdout=out)
    assert len(mail.outbox) == 1 and "rolled back" in mail.outbox[0].subject
    mail.outbox.clear()
    call_command("record_update", "up-to-date", "--email", stdout=out)
    assert not mail.outbox  # quiet weeks stay quiet


def test_site_check_page_is_for_administrators_only(client):
    get_user_model().objects.create_user("teacher1", "t@example.edu", "x-Pass-word-123")
    client.force_login(get_user_model().objects.get(username="teacher1"))
    assert client.get(reverse("hicsum:site_check")).status_code == 302
    admin = get_user_model().objects.create_user(
        "boss", "b@example.edu", "x-Pass-word-123", is_staff=True, is_superuser=True
    )
    client.force_login(admin)
    page = client.get(reverse("hicsum:site_check"))
    assert page.status_code == 200
    assert b"Site check" in page.content and b"Backups" in page.content
