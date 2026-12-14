"""Optional absence alert emails, with the advisor option."""

from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from hicsum import alerts
from hicsum.models import AbsenceAlert, AuditEvent, Mark, Meeting, Term

ON = {"ABSENCE_EMAILS": True, "SITE_URL": "https://hicsum.example.edu"}


@pytest.fixture
def current(section, students):
    """Put the section's term around today and give it three counted meetings."""
    today = timezone.localdate()
    Term.objects.filter(pk=section.term_id).update(
        start_date=today - timedelta(days=30), end_date=today + timedelta(days=30)
    )
    section.refresh_from_db()
    section.alert_after_absences = 2
    section.save()
    students[0].advisor_email = "advisor@example.edu"
    students[0].save()
    meetings = [Meeting.objects.create(section=section, date=today - timedelta(days=d), taken=True) for d in (5, 3, 1)]
    # Everyone present except: student 0 absent twice, student 1 absent once, student 2 excused twice.
    for m in meetings:
        for e in section.enrollments.all():
            Mark.objects.create(meeting=m, enrollment=e, status="P")
    Mark.objects.filter(meeting__in=meetings[:2], enrollment__student=students[0]).update(status="A")
    Mark.objects.filter(meeting=meetings[0], enrollment__student=students[1]).update(status="A")
    Mark.objects.filter(meeting__in=meetings[:2], enrollment__student=students[2]).update(status="E")
    return section


@pytest.mark.django_db
def test_off_by_default(current):
    assert alerts.send_all() == 0
    assert not mail.outbox


@pytest.mark.django_db
@override_settings(**ON)
def test_student_alert_once(current, students):
    assert [a.enrollment.student for a in alerts.due(current)] == [students[0]]
    assert alerts.send_all() == 1
    (msg,) = mail.outbox
    assert msg.to == [students[0].email] and msg.reply_to == ["inst@example.edu"]
    assert "missed 2 classes of BIOL 1107-01" in msg.body
    assert "https://hicsum.example.edu/me/" in msg.body
    record = AbsenceAlert.objects.get()
    assert record.to_student and not record.to_advisor
    assert AuditEvent.objects.filter(action="alert.sent").exists()
    # Only once per student per section.
    assert alerts.send_all() == 0 and len(mail.outbox) == 1


@pytest.mark.django_db
@override_settings(**ON)
def test_advisor_needs_site_and_section_switch(current, students):
    current.alert_advisor = True
    current.save()
    alerts.send_all()
    assert [m.to for m in mail.outbox] == [[students[0].email]]  # site hasn't allowed advisor emails
    AbsenceAlert.objects.all().delete()
    mail.outbox.clear()
    with override_settings(ABSENCE_EMAILS_TO_ADVISORS=True):
        alerts.send_all()
    assert sorted(m.to[0] for m in mail.outbox) == ["advisor@example.edu", students[0].email]
    advisor = next(m for m in mail.outbox if m.to == ["advisor@example.edu"])
    assert "confidential student record" in advisor.body and students[0].campus_id in advisor.body
    assert AbsenceAlert.objects.get().to_advisor


@pytest.mark.django_db
@override_settings(**ON, ABSENCE_EMAILS_TO_ADVISORS=True)
def test_advisor_only(current, students):
    current.alert_student, current.alert_advisor = False, True
    current.save()
    alerts.send_all()
    assert [m.to for m in mail.outbox] == [["advisor@example.edu"]]


@pytest.mark.django_db
@override_settings(**ON)
def test_waits_for_pending_checkins(current, students):
    Mark.objects.filter(enrollment__student=students[0], status="A").update(confirmed=False, status="P")
    assert alerts.due(current) == []


@pytest.mark.django_db
@override_settings(**ON)
def test_nightly_job_and_dry_run(current, capsys):
    call_command("send_absence_alerts", "--dry-run")
    assert "1 absence alert due" in capsys.readouterr().out and not mail.outbox
    call_command("run_nightly")
    assert len(mail.outbox) == 1


@pytest.mark.django_db
@override_settings(**ON, ABSENCE_EMAILS_TO_ADVISORS=True)
def test_instructor_sees_alerts(client, current, users):
    client.force_login(users["instructor"])
    page = client.get(f"/sections/{current.pk}/").content.decode()
    assert "Going out tonight" in page and "Abernathy, Avery (2)" in page
    alerts.send_all()
    page = client.get(f"/sections/{current.pk}/").content.decode()
    assert "Going out tonight" not in page and "Abernathy, Avery" in page
    settings_page = client.get(f"/sections/{current.pk}/settings/").content.decode()
    assert "also send the alert to the student" in settings_page.lower()


@pytest.mark.django_db
@override_settings(**ON)
def test_settings_validation(client, section, users):
    client.force_login(users["instructor"])
    base = {"late_credit": "1", "grade_item_name": "Attendance", "student_view": "on"}
    r = client.post(f"/sections/{section.pk}/settings/", {**base, "alert_after_absences": "3"})
    assert b"Choose who gets the absence alert" in r.content
    client.post(f"/sections/{section.pk}/settings/", {**base, "alert_after_absences": "3", "alert_student": "on"})
    section.refresh_from_db()
    assert section.alert_after_absences == 3 and section.alert_student
