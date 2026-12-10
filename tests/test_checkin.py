import time
from datetime import timedelta

import pytest
from django.test import override_settings
from django.utils import timezone

from attendance import checkin
from attendance.models import CheckinAttempt, Mark, Meeting
from tests.conftest import client_for


@pytest.fixture
def meeting(section):
    m = Meeting.objects.create(section=section, date=timezone.localdate())
    m.open_checkin()
    return m


def test_code_shape_and_rotation(db, meeting):
    now = time.time()
    code = checkin.current_code(meeting, now)
    assert len(code) == 6 and set(code) <= set(checkin.ALPHABET)
    assert checkin.verify(meeting, code.lower(), now)
    assert checkin.verify(meeting, code, now + 30)  # previous window still accepted
    assert not checkin.verify(meeting, code, now + 90)


def test_code_changes_when_checkin_reopens(db, meeting):
    first = checkin.current_code(meeting)
    meeting.open_checkin()
    assert checkin.current_code(meeting) != first


@pytest.mark.django_db
def test_student_checks_in(client, meeting, users, students):
    c = client_for(client, users["student"])
    r = c.post("/c/", {"code": checkin.current_code(meeting)})
    assert r.status_code == 200 and b"checked in" in r.content
    mark = Mark.objects.get(meeting=meeting, enrollment__student=students[0])
    assert mark.status == "P" and mark.source == "checkin"
    # Twice is harmless.
    assert b"already checked in" in c.post("/c/", {"code": checkin.current_code(meeting)}).content


@pytest.mark.django_db
def test_late_after_cutoff(client, meeting, users, students, section):
    section.late_after_minutes = 5
    section.save()
    meeting.checkin_opened_at = timezone.now() - timedelta(minutes=6)
    meeting.save()
    client_for(client, users["student"]).post("/c/", {"code": checkin.current_code(meeting)})
    assert Mark.objects.get(meeting=meeting).status == "L"


@pytest.mark.django_db
def test_wrong_codes_are_limited(client, meeting, users, students):
    c = client_for(client, users["student"])
    with override_settings(CHECKIN_MAX_ATTEMPTS=2):
        c.post("/c/", {"code": "AAAAAA"})
        c.post("/c/", {"code": "AAAAAA"})
        r = c.post("/c/", {"code": checkin.current_code(meeting)})
    assert b"Too many wrong codes" in r.content
    assert CheckinAttempt.objects.get(meeting=meeting).failures == 2
    assert not Mark.objects.filter(meeting=meeting).exists()


@pytest.mark.django_db
def test_closed_checkin_refuses_but_extended_students_get_more_time(client, meeting, users, students):
    code = checkin.current_code(meeting)
    meeting.close_checkin()
    c = client_for(client, users["student"])
    assert b"None of your classes" in c.post("/c/", {"code": code}).content
    e = students[0].enrollments.get()
    e.extended_checkin = True
    e.save()
    assert b"checked in" in c.post("/c/", {"code": code}).content


@pytest.mark.django_db
def test_dropped_student_cannot_check_in(client, meeting, users, students):
    e = students[0].enrollments.get()
    e.status = "dropped"
    e.save()
    r = client_for(client, users["student"]).post("/c/", {"code": checkin.current_code(meeting)})
    assert b"None of your classes" in r.content


@pytest.mark.django_db
def test_checkin_needs_section_setting(client, section, users, students):
    section.checkin_enabled = False
    section.save()
    m = Meeting.objects.create(section=section, date=timezone.localdate())
    client_for(client, users["instructor"]).post(f"/meetings/{m.pk}/checkin/start/")
    m.refresh_from_db()
    assert not m.checkin_secret


@pytest.mark.django_db
def test_projector_and_qr_only_for_staff(client, meeting, users, students):
    staff = client_for(client, users["instructor"])
    state = staff.get(f"/meetings/{meeting.pk}/projector/state.json").json()
    assert state["open"] and len(state["code"]) == 6
    assert staff.get(f"/meetings/{meeting.pk}/projector/qr.svg")["Content-Type"] == "image/svg+xml"
    client.logout()
    student = client_for(client, users["student"])
    assert student.get(f"/meetings/{meeting.pk}/projector/state.json").status_code == 403


@pytest.mark.django_db
def test_signed_in_non_student_sees_help(client, meeting, users):
    assert client_for(client, users["other"]).get("/c/").status_code == 403


@pytest.mark.django_db
def test_checkin_replaces_an_absent_saved_before_it_opened(client, section, users, students):
    m = Meeting.objects.create(section=section, date=timezone.localdate())
    e = students[0].enrollments.get()
    Mark.objects.create(meeting=m, enrollment=e, status="A")
    m.open_checkin()
    client_for(client, users["student"]).post("/c/", {"code": checkin.current_code(m)})
    mark = Mark.objects.get(meeting=m, enrollment=e)
    assert mark.status == "P" and mark.source == "checkin"


@pytest.mark.django_db
def test_checkin_keeps_a_mark_the_instructor_set_during_checkin(client, meeting, users, students):
    e = students[0].enrollments.get()
    Mark.objects.create(meeting=meeting, enrollment=e, status="E")
    r = client_for(client, users["student"]).post("/c/", {"code": checkin.current_code(meeting)})
    assert b"Your instructor has already marked you" in r.content
    assert Mark.objects.get(meeting=meeting, enrollment=e).status == "E"
