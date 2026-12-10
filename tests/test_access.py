import pytest

from attendance.models import AuditEvent, Meeting
from tests.conftest import client_for


@pytest.mark.django_db
def test_only_section_staff_and_admins_see_a_section(client, section, users, students):
    url = f"/sections/{section.pk}/"
    assert client_for(client, users["other"]).get(url).status_code == 403
    assert client_for(client, users["student"]).get(url).status_code == 403
    assert client_for(client, users["ta"]).get(url).status_code == 200
    assert client_for(client, users["instructor"]).get(url).status_code == 200


@pytest.mark.django_db
def test_admin_viewing_someone_elses_section_is_logged(client, section, users):
    client_for(client, users["admin"]).get(f"/sections/{section.pk}/")
    assert AuditEvent.objects.filter(action="admin.section_viewed", actor=users["admin"]).exists()


@pytest.mark.django_db
def test_ta_cannot_download_or_change_settings(client, section, users, students):
    c = client_for(client, users["ta"])
    assert c.get(f"/sections/{section.pk}/export/full.csv").status_code == 403
    assert (
        c.post(f"/sections/{section.pk}/export/grades/", {"score": "percent", "identifier": "OrgDefinedId"}).status_code
        == 403
    )
    assert c.post(f"/sections/{section.pk}/settings/", {"grade_item_name": "X", "late_credit": "1"}).status_code == 403


@pytest.mark.django_db
def test_every_export_is_audited(client, section, users, students):
    c = client_for(client, users["instructor"])
    assert c.get(f"/sections/{section.pk}/export/full.csv").status_code == 200
    c.post(f"/sections/{section.pk}/export/grades/", {"score": "percent", "identifier": "OrgDefinedId"})
    actions = set(AuditEvent.objects.values_list("action", flat=True))
    assert {"export.full", "export.grades"} <= actions


@pytest.mark.django_db
def test_other_instructor_cannot_touch_a_meeting(client, section, users, students):
    m = Meeting.objects.create(section=section, date=section.term.start_date)
    c = client_for(client, users["other"])
    assert c.get(f"/meetings/{m.pk}/").status_code == 403
    assert c.post(f"/meetings/{m.pk}/mark/", {"enrollment": 1, "status": "P"}).status_code == 403
    assert c.get(f"/meetings/{m.pk}/marks.json").status_code == 403
    assert c.post(f"/meetings/{m.pk}/checkin/start/").status_code == 403


@pytest.mark.django_db
def test_sign_in_required(client, section):
    r = client.get(f"/sections/{section.pk}/")
    assert r.status_code == 302 and "/accounts/login/" in r.url
