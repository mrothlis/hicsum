import pytest
from django.test import override_settings

from hicsum.models import LoginThrottle


@pytest.mark.django_db
def test_security_headers(client):
    r = client.get("/accounts/login/")
    assert "script-src 'self'" in r["Content-Security-Policy"]
    assert "camera=()" in r["Permissions-Policy"]


@pytest.mark.django_db
def test_healthz(client):
    assert client.get("/healthz").content == b"ok"


@pytest.mark.django_db
def test_login_throttle(client, users):
    with override_settings(LOGIN_MAX_FAILURES=3):
        for _ in range(3):
            client.post("/accounts/login/", {"username": "inst", "password": "wrong"})
        r = client.post("/accounts/login/", {"username": "inst", "password": "pw-123456!"})
    assert b"Too many failed" in r.content
    assert LoginThrottle.objects.exists()


@pytest.mark.django_db
def test_login_works(client, users):
    r = client.post("/accounts/login/", {"username": "inst", "password": "pw-123456!"})
    assert r.status_code == 302


@pytest.mark.django_db
def test_admins_only_turns_off_passwords_except_superusers(client, users, django_user_model):
    django_user_model.objects.create_superuser("root", "root@example.edu", "pw-123456!")
    with override_settings(SSO_ENABLED=True, LOCAL_LOGIN="admins-only"):
        for name in ("inst", "admin"):
            r = client.post("/accounts/login/", {"username": name, "password": "pw-123456!"})
            assert r.status_code == 200 and "_auth_user_id" not in client.session
        r = client.post("/admin/login/", {"username": "admin", "password": "pw-123456!"})
        assert r.status_code == 200
        r = client.post("/admin/login/", {"username": "root", "password": "pw-123456!"})
        assert r.status_code == 302


@pytest.mark.django_db
def test_admin_sign_in_is_throttled(client, users):
    with override_settings(LOGIN_MAX_FAILURES=3):
        for _ in range(3):
            client.post("/admin/login/", {"username": "admin", "password": "wrong"})
        r = client.post("/admin/login/", {"username": "admin", "password": "pw-123456!"})
    assert b"Too many failed" in r.content


def test_example_secret_refused(monkeypatch):
    import importlib

    import config.settings as s

    monkeypatch.setenv("DJANGO_DEBUG", "false")
    monkeypatch.setenv("DJANGO_SECRET_KEY", "change-me-please-change-me-please-0000")
    with pytest.raises(RuntimeError):
        importlib.reload(s)
    monkeypatch.setenv("DJANGO_DEBUG", "true")
    importlib.reload(s)
