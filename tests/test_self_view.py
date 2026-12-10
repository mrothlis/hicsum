"""Students' own view of their record: on by default, and can be turned off."""

import pytest
from django.test import override_settings

from tests.conftest import client_for


@pytest.mark.django_db
def test_instructor_can_hide_a_section(client, section, users, students):
    c = client_for(client, users["student"])
    assert "Present 0" in c.get("/me/").content.decode()
    section.student_view = False
    section.save()
    page = c.get("/me/").content.decode()
    assert "doesn't show attendance here" in page and "Present 0" not in page


@pytest.mark.django_db
@override_settings(STUDENT_SELF_VIEW=False)
def test_site_can_turn_it_off(client, section, users, students):
    c = client_for(client, users["student"])
    assert c.get("/").url == "/c/"
    page = c.get("/me/").content.decode()
    assert "doesn't show students their attendance" in page
    assert 'href="/me/"' not in c.get("/c/").content.decode()
    client.force_login(users["instructor"])
    assert b"students see their own record" not in client.get(f"/sections/{section.pk}/settings/").content.lower()
