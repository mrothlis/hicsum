import pytest

from attendance.models import Mark, Meeting
from tests.conftest import client_for


@pytest.mark.django_db
def test_save_grid_marks_everyone_and_meeting_taken(client, section, users, students):
    m = Meeting.objects.create(section=section, date=section.term.start_date)
    enrollments = list(section.enrollments.all())
    data = {f"status-{e.pk}": "P" for e in enrollments}
    data[f"status-{enrollments[1].pk}"] = "A"
    data[f"note-{enrollments[1].pk}"] = "Left early"
    r = client_for(client, users["ta"]).post(f"/meetings/{m.pk}/", data)
    assert r.status_code == 302
    m.refresh_from_db()
    assert m.taken
    assert Mark.objects.filter(meeting=m).count() == 3
    assert Mark.objects.get(meeting=m, enrollment=enrollments[1]).note == "Left early"


@pytest.mark.django_db
def test_grid_defaults_to_present_before_checkin(client, section, users, students):
    m = Meeting.objects.create(section=section, date=section.term.start_date)
    r = client_for(client, users["instructor"]).get(f"/meetings/{m.pk}/")
    html = r.content.decode()
    assert html.count('value="P" checked') == 3


@pytest.mark.django_db
def test_single_mark_update(client, section, users, students):
    m = Meeting.objects.create(section=section, date=section.term.start_date)
    e = section.enrollments.first()
    c = client_for(client, users["instructor"])
    r = c.post(f"/meetings/{m.pk}/mark/", {"enrollment": e.pk, "status": "L"})
    assert r.json()["status"] == "L"
    assert c.post(f"/meetings/{m.pk}/mark/", {"enrollment": e.pk, "status": "Z"}).status_code == 400


@pytest.mark.django_db
def test_mark_update_rejects_student_from_another_section(client, section, users, students, term):
    from attendance.models import Enrollment, Section, Student

    other = Section.objects.create(term=term, external_id="999", subject="X", course_number="1")
    e = Enrollment.objects.create(section=other, student=Student.objects.create(campus_id="x1"))
    m = Meeting.objects.create(section=section, date=term.start_date)
    r = client_for(client, users["instructor"]).post(f"/meetings/{m.pk}/mark/", {"enrollment": e.pk, "status": "P"})
    assert r.status_code == 404


@pytest.mark.django_db
def test_meetings_from_schedule(client, section, users):
    client_for(client, users["instructor"]).post(f"/sections/{section.pk}/meetings/from-schedule/")
    dates = list(section.meetings.values_list("date", flat=True))
    assert dates and all(d.weekday() in (0, 2, 4) for d in dates)
    # Running it again adds nothing.
    client.post(f"/sections/{section.pk}/meetings/from-schedule/")
    assert section.meetings.count() == len(dates)


@pytest.mark.django_db
def test_cancel_meeting(client, section, users):
    m = Meeting.objects.create(section=section, date=section.term.start_date)
    client_for(client, users["instructor"]).post(f"/meetings/{m.pk}/", {"action": "cancel"})
    m.refresh_from_db()
    assert m.cancelled
