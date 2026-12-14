"""Every page opens, with the fictional demo data loaded."""

import pytest
from django.core.management import call_command
from django.test import override_settings

from hicsum.models import Meeting, Section, Term


@pytest.fixture
def demo(db):
    call_command("load_demo", "--password", "demo-pass-123", "--yes")


@pytest.mark.django_db
def test_instructor_pages(client, demo):
    assert client.login(username="demo.instructor", password="demo-pass-123")
    s = Section.objects.get(external_id="10001")
    for url in [
        "/",
        f"/sections/{s.pk}/",
        f"/sections/{s.pk}/roster/",
        f"/sections/{s.pk}/report/",
        f"/sections/{s.pk}/settings/",
    ]:
        assert client.get(url).status_code == 200, url
    r = client.post(f"/sections/{s.pk}/today/")
    assert client.get(r.url).status_code == 200
    m = Meeting.objects.get(pk=r.url.strip("/").split("/")[-1])
    r = client.post(f"/meetings/{m.pk}/checkin/start/")
    assert client.get(r.url).status_code == 200
    assert client.post(f"/meetings/{m.pk}/checkin/stop/").status_code == 302
    r = client.post(
        f"/sections/{s.pk}/settings/",
        {"checkin_enabled": "on", "late_credit": "0.5", "grade_item_name": "Participation", "late_after_minutes": "5"},
    )
    assert r.status_code == 302
    s.refresh_from_db()
    assert s.grade_item_name == "Participation"
    r = client.post(f"/sections/{s.pk}/settings/", {"late_credit": "2", "grade_item_name": "X"})
    assert b"from 0 to 1" in r.content
    r = client.post(f"/sections/{s.pk}/meetings/add/", {"date": "2030-01-01"})
    new = Meeting.objects.get(section=s, date="2030-01-01")
    assert client.post(f"/meetings/{new.pk}/", {"action": "delete"}).status_code == 302
    assert not Meeting.objects.filter(pk=new.pk).exists()
    e = s.enrollments.first()
    client.post(f"/sections/{s.pk}/roster/", {"enrollment": e.pk, "extended": "on"})
    e.refresh_from_db()
    assert e.extended_checkin


@pytest.mark.django_db
def test_admin_pages(client, demo):
    assert client.login(username="demo.admin", password="demo-pass-123")
    assert client.get("/?term=DEMO").status_code == 200
    assert client.get(f"/manage/last-attended/?term={Term.objects.get().code}").status_code == 200
    assert client.get("/admin/hicsum/auditevent/").status_code == 200


@pytest.mark.django_db
def test_student_pages(client, demo):
    assert client.login(username="demo.student", password="demo-pass-123")
    assert client.get("/").status_code == 302
    assert client.get("/me/").status_code == 200
    assert client.get("/c/?code=ABC").status_code == 200


@pytest.mark.django_db
def test_demo_refuses_without_debug(db):
    from django.core.management.base import CommandError

    with override_settings(DEBUG=False), pytest.raises(CommandError):
        call_command("load_demo")


@pytest.mark.django_db
def test_sync_rosters_command(tmp_path, db):
    (tmp_path / "terms.csv").write_text("term_code,term_name,start_date,end_date\nT1,Term,2027-01-01,2027-05-01\n")
    (tmp_path / "sections.csv").write_text("term_code,section_id,subject,course_number\nT1,1,ART,1000\n")
    call_command("sync_rosters", "--dir", str(tmp_path))
    assert Section.objects.filter(external_id="1").exists()


@pytest.mark.django_db
def test_setup_site_creates_admin(monkeypatch, db):
    from django.contrib.auth import get_user_model

    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "root")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "a-long-password-123")
    call_command("setup_site")
    call_command("setup_site")
    assert get_user_model().objects.get(username="root").is_superuser


@pytest.mark.django_db
def test_setup_site_refuses_the_example_password(monkeypatch, db):
    from django.contrib.auth import get_user_model

    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "change-me")
    call_command("setup_site")
    assert not get_user_model().objects.filter(username="admin").exists()


@pytest.mark.django_db
def test_run_nightly_once(db, settings, tmp_path):
    settings.ROSTER_CSV_DIR = str(tmp_path)
    (tmp_path / "terms.csv").write_text("term_code,term_name,start_date,end_date\nT9,Term,2027-01-01,2027-05-01\n")
    call_command("run_nightly")
    assert Term.objects.filter(code="T9").exists()


@pytest.mark.django_db
def test_lms_name_is_a_setting(client, section, users):
    from django.test import override_settings

    client.force_login(users["instructor"])
    with override_settings(LMS_NAME="CougarVIEW"):
        page = client.get(f"/sections/{section.pk}/report/").content.decode()
    assert "For the CougarVIEW gradebook" in page
