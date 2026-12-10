"""Optional check-in safeguards: instructor confirmation, one per device, location."""

from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone

from hicsum import checkin, reports, safeguards
from hicsum.models import AuditEvent, DeviceCheckin, Mark, Meeting
from tests.conftest import client_for

CLASSROOM = (Decimal("32.459300"), Decimal("-84.980600"))


@pytest.fixture
def meeting(section):
    m = Meeting.objects.create(section=section, date=timezone.localdate())
    m.open_checkin()
    return m


def code(meeting):
    return checkin.current_code(meeting)


# --- Instructor confirmation -------------------------------------------------------


@pytest.mark.django_db
def test_confirmation_holds_checkins_until_confirmed(client, meeting, section, users, students):
    section.confirm_checkins = True
    section.save()
    r = client_for(client, users["student"]).post("/c/", {"code": code(meeting)})
    assert b"Check-in received" in r.content and b"will confirm" in r.content
    mark = Mark.objects.get(meeting=meeting)
    assert not mark.confirmed and mark.counted_status == "A"
    _, totals = reports.section_totals(section)
    assert totals[0].absent == 1 and totals[0].present == 0

    client.force_login(users["instructor"])
    grid = client.get(f"/meetings/{meeting.pk}/").content.decode()
    assert "waiting for you to confirm" in grid and "Waiting to confirm" in grid
    client.post(f"/meetings/{meeting.pk}/confirm/", {"enrollment": mark.enrollment_id})
    mark.refresh_from_db()
    assert mark.confirmed and mark.counted_status == "P"
    assert AuditEvent.objects.filter(action="checkin.confirmed").exists()


@pytest.mark.django_db
def test_confirm_all_and_tap_to_confirm(client, meeting, section, users, students):
    section.confirm_checkins = True
    section.save()
    students[1].user = users["other"]
    students[1].save()
    for user in (users["student"], users["other"]):
        client.force_login(user)
        client.post("/c/", {"code": code(meeting)})
    assert Mark.objects.filter(confirmed=False).count() == 2
    client.force_login(users["instructor"])
    # Tapping a status confirms that student; a note alone doesn't.
    first = Mark.objects.get(enrollment__student=students[0])
    client.post(f"/meetings/{meeting.pk}/mark/", {"enrollment": first.enrollment_id, "status": "L", "note": "x"})
    first.refresh_from_db()
    assert not first.confirmed
    client.post(f"/meetings/{meeting.pk}/mark/", {"enrollment": first.enrollment_id, "status": "P"})
    first.refresh_from_db()
    assert first.confirmed
    client.post(f"/meetings/{meeting.pk}/confirm/")
    assert not Mark.objects.filter(confirmed=False).exists()


@pytest.mark.django_db
def test_student_sees_waiting_check_in(client, meeting, section, users, students):
    section.confirm_checkins = True
    section.save()
    c = client_for(client, users["student"])
    c.post("/c/", {"code": code(meeting)})
    assert "waiting for your instructor to confirm" in c.get("/me/").content.decode()


# --- One check-in per device ------------------------------------------------------------


@pytest.mark.django_db
def test_one_checkin_per_device(client, meeting, section, users, students):
    section.one_checkin_per_device = True
    section.save()
    students[1].user = users["other"]
    students[1].save()
    client.force_login(users["student"])
    r = client.post("/c/", {"code": code(meeting)})
    assert safeguards.DEVICE_COOKIE in r.cookies and r.cookies[safeguards.DEVICE_COOKIE]["httponly"]
    token = r.cookies[safeguards.DEVICE_COOKIE].value
    row = DeviceCheckin.objects.get()
    assert row.token_hash == safeguards.token_hash(token) and token not in row.token_hash
    # A friend on the same browser is turned away.
    client.force_login(users["other"])
    r = client.post("/c/", {"code": code(meeting)})
    assert b"already checked in another student" in r.content
    assert Mark.objects.count() == 1
    assert AuditEvent.objects.filter(action="checkin.device_refused").exists()
    # The same student again is fine.
    client.force_login(users["student"])
    assert b"already checked in" in client.post("/c/", {"code": code(meeting)}).content


@pytest.mark.django_db
def test_device_records_go_when_checkin_closes(client, meeting, section, users, students):
    section.one_checkin_per_device = True
    section.save()
    client_for(client, users["student"]).post("/c/", {"code": code(meeting)})
    assert DeviceCheckin.objects.exists()
    client.force_login(users["instructor"])
    client.post(f"/meetings/{meeting.pk}/checkin/stop/")
    assert not DeviceCheckin.objects.exists()


@pytest.mark.django_db
def test_device_cookie_only_when_needed(client, meeting, users, students):
    r = client_for(client, users["student"]).get("/c/")
    assert safeguards.DEVICE_COOKIE not in r.cookies


# --- Location ---------------------------------------------------------------------------------


def test_distance():
    # About 111 km per degree of latitude.
    assert 110_000 < safeguards.distance_m(32, -85, 33, -85) < 112_000
    assert safeguards.distance_m(32.4593, -84.9806, 32.4593, -84.9806) == 0


def _with_location(section):
    section.location_check = True
    section.location_latitude, section.location_longitude = CLASSROOM
    section.location_radius_m = 150
    section.save()


@pytest.mark.django_db
@override_settings(CHECKIN_LOCATION_ALLOWED=True)
def test_location_pass_keeps_no_coordinates(client, meeting, section, users, students):
    _with_location(section)
    c = client_for(client, users["student"])
    page = c.get("/c/")
    assert "geolocation=(self)" in page["Permissions-Policy"] and b"checks location" in page.content
    c.post("/c/", {"code": code(meeting), "latitude": "32.4595", "longitude": "-84.9807", "accuracy": "20"})
    mark = Mark.objects.get()
    assert mark.location_ok is True and mark.confirmed
    event = AuditEvent.objects.get(action="checkin.student")
    assert "32.45" not in str(event.detail)


@pytest.mark.django_db
@override_settings(CHECKIN_LOCATION_ALLOWED=True)
@pytest.mark.parametrize(
    "data",
    [
        {"latitude": "33.7490", "longitude": "-84.3880", "accuracy": "10"},  # Atlanta
        {},  # declined to share
        {"latitude": "nonsense", "longitude": "1"},
    ],
)
def test_location_fail_waits_for_instructor(client, meeting, section, users, students, data):
    _with_location(section)
    r = client_for(client, users["student"]).post("/c/", {"code": code(meeting), **data})
    assert b"location couldn" in r.content
    mark = Mark.objects.get()
    assert mark.location_ok is False and not mark.confirmed


@pytest.mark.django_db
def test_location_off_unless_site_allows_it(client, meeting, section, users, students):
    _with_location(section)
    c = client_for(client, users["student"])
    assert "geolocation=()" in c.get("/c/")["Permissions-Policy"]
    c.post("/c/", {"code": code(meeting)})
    assert Mark.objects.get().location_ok is None
    client.force_login(users["instructor"])
    assert b"Classroom latitude" not in client.get(f"/sections/{section.pk}/settings/").content


@pytest.mark.django_db
@override_settings(CHECKIN_LOCATION_ALLOWED=True)
def test_settings_need_a_classroom_spot(client, section, users):
    client.force_login(users["instructor"])
    page = client.get(f"/sections/{section.pk}/settings/")
    assert b"Use my current location" in page.content and "geolocation=(self)" in page["Permissions-Policy"]
    base = {"late_credit": "1", "grade_item_name": "Attendance", "location_radius_m": "150", "student_view": "on"}
    r = client.post(f"/sections/{section.pk}/settings/", {**base, "location_check": "on"})
    assert b"set the classroom" in r.content
    client.post(
        f"/sections/{section.pk}/settings/",
        {**base, "location_check": "on", "location_latitude": "32.4593", "location_longitude": "-84.9806"},
    )
    section.refresh_from_db()
    assert section.location_check and section.location_latitude == Decimal("32.459300")
