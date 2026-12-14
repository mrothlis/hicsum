"""Campus single sign-on: settings and how a sign-in finds its account."""

import pytest
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, override_settings

from config import sso as sso_config
from hicsum.sso import SocialAccountAdapter, identity_from

OIDC = sso_config.build(
    {
        "SSO_PROTOCOL": "oidc",
        "SSO_OIDC_ISSUER": "https://idp.example.edu/realms/campus",
        "SSO_OIDC_CLIENT_ID": "attendance",
        "SSO_OIDC_CLIENT_SECRET": "s3cret",
        "SSO_ALLOWED_EMAIL_DOMAINS": "example.edu",
    }
)


def sso(**extra):
    return override_settings(**{**OIDC, **extra})


def _login(claims, uid="abc-123"):
    account = SocialAccount(provider="campus", uid=uid, extra_data={"id_token": claims, "userinfo": {}})
    return SocialLogin(account=account, user=get_user_model()())


def _request():
    request = RequestFactory().get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    return request


def run(claims, uid="abc-123"):
    sociallogin = _login(claims, uid)
    SocialAccountAdapter().pre_social_login(_request(), sociallogin)
    return sociallogin


def test_off_by_default():
    out = sso_config.build({})
    assert out["SSO_ENABLED"] is False and out["LOCAL_LOGIN"] == "everyone"


def test_requires_a_domain_or_explicit_any():
    from django.core.exceptions import ImproperlyConfigured

    with pytest.raises(ImproperlyConfigured):
        sso_config.build(
            {"SSO_PROTOCOL": "oidc", "SSO_OIDC_ISSUER": "x", "SSO_OIDC_CLIENT_ID": "y", "SSO_OIDC_CLIENT_SECRET": "z"}
        )


def test_saml_settings():
    out = sso_config.build(
        {
            "SSO_PROTOCOL": "saml",
            "SSO_SAML_IDP_ENTITY_ID": "https://idp.example.edu",
            "SSO_SAML_IDP_METADATA_URL": "https://idp.example.edu/metadata",
            "SSO_ALLOW_ANY_DOMAIN": "true",
        }
    )
    app = out["SOCIALACCOUNT_PROVIDERS"]["saml"]["APPS"][0]
    assert app["client_id"] == "campus" and "student_id" not in app["settings"]["attribute_mapping"]


def test_identity_reads_student_id():
    ident = identity_from(_login({"email": "Ana@Students.Example.edu", "given_name": "Ana", "studentID": "111"}))
    assert ident.email == "ana@students.example.edu" and ident.student_id == "111"


@pytest.mark.django_db
def test_student_is_created_and_linked_to_roster(students):
    with sso():
        login = run({"email": "jordan@students.example.edu", "given_name": "Jordan"})
    students[1].refresh_from_db()
    assert students[1].user == login.user


@pytest.mark.django_db
def test_student_linked_by_id_when_email_differs(students):
    with sso(SSO_ATTRIBUTES={**OIDC["SSO_ATTRIBUTES"], "student_id": ["studentID"]}):
        login = run({"email": "rc@example.edu", "studentID": students[2].campus_id})
    students[2].refresh_from_db()
    assert students[2].user == login.user


@pytest.mark.django_db
def test_instructor_matched_by_email(users):
    with sso():
        login = run({"email": "inst@example.edu"})
    assert login.user == users["instructor"]


@pytest.mark.django_db
def test_other_domains_refused(db):
    with sso(), pytest.raises(ImmediateHttpResponse):
        run({"email": "someone@gmail.com"})


@pytest.mark.django_db
def test_admin_accounts_not_linked_by_email(users):
    with sso(), pytest.raises(ImmediateHttpResponse):
        run({"email": "admin@example.edu"})


@pytest.mark.django_db
def test_no_auto_create(db):
    with sso(SSO_AUTO_CREATE_USERS=False), pytest.raises(ImmediateHttpResponse):
        run({"email": "new@example.edu"})


@pytest.mark.django_db
def test_admin_groups_make_staff(db):
    with sso(SSO_ADMIN_GROUPS=["attendance-admins"]):
        login = run({"email": "boss@example.edu", "groups": ["attendance-admins"]})
    assert login.user.is_staff


@pytest.mark.django_db
def test_missing_email_refused(db):
    with sso(), pytest.raises(ImmediateHttpResponse):
        run({"given_name": "Nobody"})


@pytest.mark.django_db
@sso()
def test_unverified_email_is_refused():
    with pytest.raises(ImmediateHttpResponse) as exc:
        run({"email": "pat@example.edu", "email_verified": False})
    assert "verified" in exc.value.response.content.decode()
    with pytest.raises(ImmediateHttpResponse):
        run({"email": "pat@example.edu", "email_verified": "false"})
    assert run({"email": "pat@example.edu", "email_verified": True}).user.pk
    assert run({"email": "lee@example.edu"}, uid="def-456").user.pk  # not sent: allowed by default


@pytest.mark.django_db
@sso(SSO_OIDC_REQUIRE_EMAIL_VERIFIED=True)
def test_email_verified_can_be_required():
    with pytest.raises(ImmediateHttpResponse):
        run({"email": "new@example.edu"})
    assert run({"email": "new@example.edu", "email_verified": "true"}).user.pk
