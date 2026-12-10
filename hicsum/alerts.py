"""Absence alert emails ("early alert"), all optional and off by default.

A section sends alerts only when:

* the site allows them (ABSENCE_EMAILS=true), and
* its instructor set "email an alert after this many absences".

Each student gets at most one alert per section. It goes to the student, and to
the student's advisor when the site allows advisor emails
(ABSENCE_EMAILS_TO_ADVISORS=true), the instructor ticked that box, and the
roster lists an advisor's email. Excused absences don't count. A student with
a check-in still waiting for the instructor to confirm is skipped until it is
confirmed, because an unconfirmed check-in counts as Absent in the totals.

Alerts are sent by the nightly job (manage.py send_absence_alerts), so an
instructor can fix a wrong mark the same day before anything goes out.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from . import audit, reports
from .models import AbsenceAlert, Mark, Section, SectionStaff

log = logging.getLogger("hicsum.alerts")


@dataclass
class DueAlert:
    totals: reports.StudentTotals
    to_student: str
    to_advisor: str

    @property
    def enrollment(self):
        return self.totals.enrollment


def advisor_emails_allowed(section: Section) -> bool:
    return settings.ABSENCE_EMAILS_TO_ADVISORS and section.alert_advisor


def alerts_on(section: Section) -> bool:
    return bool(settings.ABSENCE_EMAILS and section.alert_after_absences)


def due(section: Section) -> list[DueAlert]:
    """Students at or over the section's threshold who haven't had an alert yet."""
    if not alerts_on(section):
        return []
    _, totals = reports.section_totals(section, include_dropped=False)
    already = set(AbsenceAlert.objects.filter(enrollment__section=section).values_list("enrollment_id", flat=True))
    pending = set(
        Mark.objects.filter(meeting__section=section, confirmed=False).values_list("enrollment_id", flat=True)
    )
    out = []
    for t in totals:
        e = t.enrollment
        if t.absent < section.alert_after_absences or e.pk in already or e.pk in pending:
            continue
        student = e.student
        to_student = student.email if section.alert_student else ""
        to_advisor = student.advisor_email if advisor_emails_allowed(section) else ""
        if to_student or to_advisor:
            out.append(DueAlert(t, to_student, to_advisor))
    return out


def _instructors(section: Section) -> list:
    return [s.user for s in section.staff.select_related("user").filter(role=SectionStaff.INSTRUCTOR)]


def _site_url() -> str:
    return settings.SITE_URL


def student_message(section: Section, alert: DueAlert) -> EmailMessage:
    student = alert.enrollment.student
    teachers = _instructors(section)
    names = ", ".join(u.get_full_name() or u.get_username() for u in teachers)
    lines = [
        f"Hello {student.preferred_name or student.first_name or student.display_name},",
        "",
        f"Our records show you have missed {alert.totals.absent} classes of {section.label} {section.title}".rstrip()
        + f" so far this term (as of {timezone.localdate():%B} "
        f"{timezone.localdate().day}).",
        "",
        "Missing class can make a course harder. If a mark looks wrong, or you need help catching up, "
        f"please talk to your instructor{(' (' + names + ')') if names else ''}.",
    ]
    if settings.STUDENT_SELF_VIEW and section.student_view and _site_url():
        lines += ["", f"See your attendance: {_site_url()}{reverse('hicsum:my_attendance')}"]
    lines += ["", f"This message was sent by {settings.SITE_NAME} on behalf of your instructor."]
    return EmailMessage(
        subject=f"Attendance in {section.label}",
        body="\n".join(lines),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[alert.to_student],
        reply_to=[u.email for u in teachers if u.email],
    )


def advisor_message(section: Section, alert: DueAlert) -> EmailMessage:
    student = alert.enrollment.student
    teachers = _instructors(section)
    names = ", ".join(u.get_full_name() or u.get_username() for u in teachers)
    lines = [
        f"{student.display_name} ({student.campus_id}) has missed {alert.totals.absent} classes of "
        f"{section.label} {section.title}".rstrip()
        + f", {section.term.name}, as of {timezone.localdate():%B} {timezone.localdate().day}.",
        "",
        "You're receiving this because you are listed as this student's advisor and the instructor"
        f"{(' (' + names + ')') if names else ''} turned on absence alerts for the class.",
        "",
        "This is a student education record protected by FERPA. Please share it only with people who "
        "need it to support the student.",
        "",
        f"Sent by {settings.SITE_NAME}.",
    ]
    return EmailMessage(
        subject=f"Absence alert: {student.display_name}, {section.label}",
        body="\n".join(lines),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[alert.to_advisor],
        reply_to=[u.email for u in teachers if u.email],
    )


def send_for_section(section: Section, dry_run: bool = False) -> int:
    sent = 0
    for alert in due(section):
        if dry_run:
            sent += 1
            continue
        try:
            with transaction.atomic():
                record = AbsenceAlert.objects.create(
                    enrollment=alert.enrollment,
                    absences=alert.totals.absent,
                    to_student=bool(alert.to_student),
                    to_advisor=bool(alert.to_advisor),
                )
                if alert.to_student:
                    student_message(section, alert).send()
                if alert.to_advisor:
                    advisor_message(section, alert).send()
        except IntegrityError:
            continue  # another server already sent it
        except Exception:  # noqa: BLE001 - one bad address must not stop the others
            log.exception("Absence alert for enrollment %s failed; it will be tried again.", alert.enrollment.pk)
            continue
        audit.record(
            "alert.sent",
            None,
            section,
            student=alert.enrollment.student.campus_id,
            absences=record.absences,
            to_student=record.to_student,
            to_advisor=record.to_advisor,
        )
        sent += 1
    return sent


def send_all(dry_run: bool = False) -> int:
    if not settings.ABSENCE_EMAILS:
        return 0
    today = timezone.localdate()
    sections = Section.objects.select_related("term").filter(
        alert_after_absences__isnull=False, term__start_date__lte=today, term__end_date__gte=today
    )
    return sum(send_for_section(s, dry_run=dry_run) for s in sections)
