import csv
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.test import override_settings

from hicsum import reports
from hicsum.models import AuditEvent, Mark, Meeting, Student, Term


@pytest.fixture
def marked(section, students):
    days = [date(2027, 8, 16) + timedelta(days=2 * i) for i in range(4)]
    meetings = [Meeting.objects.create(section=section, date=d, taken=True) for d in days]
    Meeting.objects.create(section=section, date=date(2027, 8, 30), taken=True, cancelled=True)
    Meeting.objects.create(section=section, date=date(2027, 9, 1))  # not taken: doesn't count
    a, b, c = (s.enrollments.get() for s in students)
    for m, status in zip(meetings, "PPLE", strict=False):
        Mark.objects.create(meeting=m, enrollment=a, status=status)
    for m, status in zip(meetings, "PAA", strict=False):  # last meeting unmarked: absent
        Mark.objects.create(meeting=m, enrollment=b, status=status)
    c.status, c.dropped_on = "dropped", days[1]
    c.save()
    Mark.objects.create(meeting=meetings[0], enrollment=c, status="P")
    return meetings


@pytest.mark.django_db
def test_totals(section, marked, students):
    meetings, totals = reports.section_totals(section)
    assert len(meetings) == 4
    a, b, c = totals_by_id(totals, students)
    assert (a.present, a.late, a.absent, a.excused) == (2, 1, 0, 1)
    assert a.percent(Decimal("1")) == Decimal("100.0")
    assert a.percent(Decimal("0.5")) == Decimal("83.3")
    assert (b.present, b.absent, b.absence_streak) == (1, 3, 3)
    assert b.last_attended == date(2027, 8, 16)
    assert c.counted == 2  # nothing after the drop date


def totals_by_id(totals, students):
    by = {t.enrollment.student_id: t for t in totals}
    return [by[s.pk] for s in students]


@pytest.mark.django_db
def test_streak_alerts(section, marked, students):
    _, totals = reports.section_totals(section, include_dropped=False)
    with override_settings(ABSENCE_STREAK_ALERT=3):
        assert [t.enrollment.student for t in reports.streak_alerts(totals)] == [students[1]]
    with override_settings(ABSENCE_STREAK_ALERT=0):
        assert reports.streak_alerts(totals) == []


@pytest.mark.django_db
def test_d2l_grade_file(section, marked, students):
    rows = list(csv.reader(io.StringIO(reports.d2l_grade_csv(section))))
    assert rows[0] == ["OrgDefinedId", "Attendance Points Grade", "End-of-Line Indicator"]
    assert rows[1] == ["#900000000", "100.0", "#"]
    assert len(rows) == 3  # dropped students are left out
    rows = list(csv.reader(io.StringIO(reports.d2l_grade_csv(section, "points", "Username"))))
    assert rows[0][0] == "Username" and rows[1] == ["#avery", "3", "#"]


@pytest.mark.django_db
def test_full_csv_has_every_counted_meeting(section, marked):
    rows = list(csv.reader(io.StringIO(reports.full_csv(section))))
    assert rows[0][4:8] == [m.date.isoformat() for m in marked]
    assert len(rows) == 4


@pytest.mark.django_db
def test_purge_respects_retention(section, marked, students):
    with override_settings(RETENTION_DAYS_AFTER_TERM=0):
        call_command("purge_expired_terms")
        assert Mark.objects.exists()
    Term.objects.update(end_date=date(2020, 1, 1))
    with override_settings(RETENTION_DAYS_AFTER_TERM=365):
        call_command("purge_expired_terms", "--dry-run")
        assert Mark.objects.exists()
        call_command("purge_expired_terms")
    assert not Mark.objects.exists() and not Student.objects.exists()


@pytest.mark.django_db
def test_student_sees_only_their_own_record(client, section, marked, users, students):
    client.force_login(users["student"])
    html = client.get("/me/").content.decode()
    assert "BIOL 1107" in html and "Baptiste" not in html


@pytest.mark.django_db
def test_last_attended_report_is_for_administrators(client, section, users, students):
    client.force_login(users["instructor"])
    assert client.get("/manage/last-attended/").status_code == 302  # to sign-in: not an administrator
    client.force_login(users["admin"])
    r = client.get(f"/manage/last-attended/?term={section.term.code}&format=csv")
    assert r.status_code == 200 and r["Content-Type"].startswith("text/csv")
    assert "Last attended" in r.content.decode() and students[0].campus_id in r.content.decode()
    assert AuditEvent.objects.filter(action="report.last_attended").exists()


@pytest.mark.django_db
def test_term_report_separates_courses_not_using_hicsum(client, section, users, students):
    # A second section the same student is in, whose instructor doesn't use Hicsum.
    from hicsum.models import Enrollment, Section

    other = Section.objects.create(term=section.term, external_id="555", subject="HIST", course_number="2111")
    Enrollment.objects.create(section=other, student=students[0])
    Meeting.objects.create(section=other, date=date(2027, 8, 20))  # added but never taken
    m1 = Meeting.objects.create(section=section, date=date(2027, 8, 16), taken=True)
    m2 = Meeting.objects.create(section=section, date=date(2027, 8, 18), taken=True)
    e0, e1 = (section.enrollments.get(student=s) for s in students[:2])
    Mark.objects.create(meeting=m1, enrollment=e0, status="P")
    Mark.objects.create(meeting=m2, enrollment=e0, status="A")
    for m in (m1, m2):
        Mark.objects.create(meeting=m, enrollment=e1, status="A")

    report = reports.term_report(section.term)
    assert [s.label for s in report.sections_in_use] == [section.label]
    assert [s.label for s in report.sections_not_in_use] == ["HIST 2111"]
    line = next(x for x in report.students if x.student == students[0])
    assert [c.section for c in line.tracked] == [section] and [c.section for c in line.untracked] == [other]
    assert line.last_attended == date(2027, 8, 16)
    hist = line.untracked[0]
    assert hist.last_attended is None and not hist.never_attended  # unknown, not "never"
    assert next(x for x in report.students if x.student == students[1]).tracked[0].never_attended

    client.force_login(users["admin"])
    page = client.get(f"/manage/last-attended/?term={section.term.code}").content.decode()
    assert "1</strong> of 2 sections" in page and "HIST 2111" in page
    by_course = client.get(f"/manage/last-attended/?term={section.term.code}&by=course").content.decode()
    assert "Course not using" in by_course and "Never attended" in by_course
    rows = list(
        csv.reader(
            io.StringIO(
                client.get(f"/manage/last-attended/?term={section.term.code}&by=course&format=csv").content.decode(
                    "utf-8-sig"
                )
            )
        )
    )
    hist_row = next(r for r in rows if r[2] == "HIST 2111")
    assert hist_row[3] == "no" and hist_row[9] == "Not using Hicsum" and hist_row[10] == "Not using Hicsum"
    rows = list(
        csv.reader(
            io.StringIO(
                client.get(f"/manage/last-attended/?term={section.term.code}&format=csv").content.decode("utf-8-sig")
            )
        )
    )
    avery = next(r for r in rows if r[1] == students[0].campus_id)
    assert avery[4] == "BIOL 1107-01 (2027-08-16)" and avery[5] == "2027-08-16" and avery[7] == "HIST 2111"
    assert avery[8].startswith("Not tracked")
    assert "aren't tracked" in page
