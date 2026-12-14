"""Who someone is after campus single sign-on, and which account they get.

Adapted from Syllabrary. django-allauth handles the SAML / OpenID Connect
exchange; this decides what happens next:

1. Read email, names, student ID and groups from what the campus service sent
   (attribute names in settings.SSO_ATTRIBUTES).
2. Refuse people outside SSO_ALLOWED_EMAIL_DOMAINS or SSO_ALLOWED_GROUPS.
3. Find their account: one already linked to this campus identity, else an
   account with the same email (never a staff or superuser account unless
   SSO_LINK_STAFF_BY_EMAIL / SSO_LINK_SUPERUSERS say so), else create one if
   SSO_AUTO_CREATE_USERS is on.
4. Link the account to the student roster entry with the same email or
   student ID, so a student can check in and see their own record.
5. If SSO_ADMIN_GROUPS is set, make the account an administrator or not to
   match their groups, at every sign-in. Superusers are never changed.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.providers.base import AuthError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import redirect, render

from . import audit
from .models import Student

log = logging.getLogger(__name__)


@dataclass
class Identity:
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    student_id: str = ""
    groups: list[str] = field(default_factory=list)

    def group_set(self) -> set[str]:
        return {g.strip().lower() for g in self.groups if g and g.strip()}


def _raw_attributes(sociallogin) -> dict:
    data = sociallogin.account.extra_data or {}
    if isinstance(data.get("id_token"), dict) or isinstance(data.get("userinfo"), dict):
        merged = {}
        for part in (data.get("id_token"), data.get("userinfo")):
            if isinstance(part, dict):
                merged.update(part)
        data = merged
    return {k: (v if isinstance(v, list) else [v]) for k, v in data.items() if v not in (None, "")}


def _first(raw: dict, names: list[str]) -> str:
    for name in names:
        for value in raw.get(name) or []:
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return str(value)
    return ""


def identity_from(sociallogin) -> Identity:
    names = settings.SSO_ATTRIBUTES
    raw = _raw_attributes(sociallogin)
    email = _first(raw, names["email"]) or (getattr(sociallogin.user, "email", "") or "")
    first = _first(raw, names["first_name"])
    last = _first(raw, names["last_name"])
    if not (first or last):
        first, _, last = _first(raw, names["full_name"]).partition(" ")
    groups = [v.strip() for n in names["groups"] for v in raw.get(n) or [] if isinstance(v, str) and v.strip()]
    return Identity(
        email=email.lower() if "@" in email else "",
        first_name=first[:150],
        last_name=last[:150],
        student_id=_first(raw, names["student_id"]),
        groups=groups,
    )


def email_verified(sociallogin) -> bool | None:
    """The OpenID Connect email_verified claim: True, False, or None when not sent."""
    values = _raw_attributes(sociallogin).get("email_verified") or []
    if not values:
        return None
    value = values[0]
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def refuse(request, title: str, message: str, ask_it: str = "") -> ImmediateHttpResponse:
    log.warning("Campus sign-in refused: %s", title)
    response = render(
        request,
        "registration/sso_refused.html",
        {"title": title, "message": message, "ask_it": ask_it, "local_login": settings.LOCAL_LOGIN == "everyone"},
        status=403,
    )
    return ImmediateHttpResponse(response)


def domain_allowed(email: str) -> bool:
    allowed = settings.SSO_ALLOWED_EMAIL_DOMAINS
    if not allowed:
        return True
    domain = email.rpartition("@")[2]
    return any(domain == d or domain.endswith("." + d) for d in allowed)


def groups_allowed(identity: Identity) -> bool:
    allowed = {g.lower() for g in settings.SSO_ALLOWED_GROUPS}
    return not allowed or bool(allowed & identity.group_set())


def apply_roles(user, identity: Identity) -> None:
    admin_groups = {g.lower() for g in settings.SSO_ADMIN_GROUPS}
    if not admin_groups or user.is_superuser:
        return
    make_admin = bool(admin_groups & identity.group_set())
    if make_admin != user.is_staff:
        user.is_staff = make_admin
        user.save(update_fields=["is_staff"])
        audit.record("auth.sso_admin_role", user, administrator=make_admin)


def link_student(user, identity: Identity) -> None:
    """Connect the account to the roster entry with the same email or student ID."""
    if Student.objects.filter(user=user).exists():
        return
    query = Q()
    if identity.email:
        query |= Q(email__iexact=identity.email)
    if identity.student_id:
        query |= Q(campus_id=identity.student_id)
    if not query:
        return
    matches = list(Student.objects.filter(query, user__isnull=True)[:2])
    if len(matches) == 1:
        matches[0].user = user
        matches[0].save(update_fields=["user"])
        audit.record("auth.student_linked", user, campus_id=matches[0].campus_id)


def find_or_create_user(request, identity: Identity):
    User = get_user_model()
    user = User.objects.filter(email__iexact=identity.email).order_by("id").first()
    if user is not None:
        if (user.is_superuser and not settings.SSO_LINK_SUPERUSERS) or (
            user.is_staff and not user.is_superuser and not settings.SSO_LINK_STAFF_BY_EMAIL
        ):
            raise refuse(
                request,
                "This is an administrator account",
                "Your email address belongs to an administrator account. To keep administrator accounts "
                "safe, campus sign-in does not connect to them on its own.",
                "Ask another administrator to connect your campus sign-in to this account by hand "
                "(docs/single-sign-on.md). Until then, sign in with your username and password.",
            )
        if not user.is_active:
            raise refuse(
                request,
                "This account is turned off",
                "Your account has been deactivated.",
                "Ask the attendance administrator to reactivate it.",
            )
        return user
    if not settings.SSO_AUTO_CREATE_USERS:
        raise refuse(
            request,
            "No account for you yet",
            "Campus sign-in worked, but no instructor or student record matches you.",
            "If you teach or take a class here, ask your instructor or the attendance administrator.",
        )
    base = identity.email.split("@")[0] or "user"
    username, n = base[:140], 1
    while User.objects.filter(username__iexact=username).exists():
        n += 1
        username = f"{base[:140]}{n}"
    user = User(username=username, email=identity.email, first_name=identity.first_name, last_name=identity.last_name)
    user.set_unusable_password()
    user.save()
    audit.record("auth.sso_account_created", user)
    return user


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        with transaction.atomic():
            identity = identity_from(sociallogin)
            if not identity.email:
                raise refuse(
                    request,
                    "Campus sign-in did not send your email address",
                    "Hicsum needs your email address to find your classes.",
                    "Ask campus IT to release the email (mail) attribute to this site.",
                )
            if settings.SSO_PROTOCOL == "oidc":
                verified = email_verified(sociallogin)
                if verified is False or (verified is None and settings.SSO_OIDC_REQUIRE_EMAIL_VERIFIED):
                    raise refuse(
                        request,
                        "Your email address isn't verified",
                        "The campus sign-in service says it has not checked that this email address belongs "
                        "to you, so Hicsum can't use it to find your classes.",
                        "Ask campus IT to verify the email address on your account, or to send the "
                        "email_verified claim to this site.",
                    )
            if not domain_allowed(identity.email):
                raise refuse(
                    request,
                    "This email address can't sign in here",
                    f"Only accounts at {', '.join(settings.SSO_ALLOWED_EMAIL_DOMAINS)} can use this site.",
                )
            if not groups_allowed(identity):
                raise refuse(
                    request,
                    "Your account isn't allowed to sign in here",
                    "Campus sign-in worked, but your account is not in a group allowed to use this site.",
                )
            if sociallogin.is_existing:
                user = sociallogin.user
                if not user.is_active:
                    raise refuse(request, "This account is turned off", "Your account has been deactivated.")
            else:
                user = find_or_create_user(request, identity)
                sociallogin.connect(request, user)
            link_student(user, identity)
            apply_roles(user, identity)

    def is_open_for_signup(self, request, sociallogin):
        return False

    def on_authentication_error(self, request, provider, error=None, exception=None, extra_context=None):
        if error == AuthError.CANCELLED:
            messages.info(request, "Campus sign-in was cancelled.")
            raise ImmediateHttpResponse(redirect("login"))
        log.warning("Campus sign-in failed: %s %s", error, exception or "")
        raise refuse(
            request,
            "Campus sign-in didn't finish",
            "The campus sign-in service did not complete the sign-in. Try again.",
            'Ask the administrator to check the server log for "Campus sign-in failed".',
        )


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False
