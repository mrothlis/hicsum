from __future__ import annotations

import hashlib
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from .models import LoginThrottle, Section

LOCKED = "Too many failed sign-in attempts. Wait {minutes} minutes and try again."


def _throttle_key(username: str) -> str:
    return hashlib.sha256((username or "").strip().lower().encode()).hexdigest()


class ThrottleMixin:
    """Username and password sign-in that pauses after repeated failures.

    Counts are kept in the database, so every server and restart shares them.
    Single sign-on does its own throttling. With single sign-on on and
    LOCAL_LOGIN=admins-only, passwords work only for superusers (the
    break-glass account if single sign-on is down).
    """

    def clean(self):
        username = self.data.get("username", "")
        limit = settings.LOGIN_MAX_FAILURES
        row = LoginThrottle.objects.filter(key=_throttle_key(username)).first() if limit else None
        now = timezone.now()
        if row and row.locked_until and row.locked_until > now:
            minutes = max(1, int((row.locked_until - now).total_seconds() // 60) + 1)
            raise forms.ValidationError(LOCKED.format(minutes=minutes), code="locked")
        try:
            cleaned = super().clean()
        except forms.ValidationError:
            if limit:
                row, _ = LoginThrottle.objects.get_or_create(key=_throttle_key(username))
                if row.updated_at and now - row.updated_at > timedelta(days=1):
                    row.failures = 0
                row.failures += 1
                if row.failures >= limit:
                    row.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                    row.failures = 0
                row.save()
            raise
        if limit:
            LoginThrottle.objects.filter(key=_throttle_key(username)).delete()
        request = getattr(self, "request", None)
        if request is not None:
            # two_factor._password_sign_in reads this: "a password was checked here".
            request._password_verified = True
        return cleaned

    def confirm_login_allowed(self, user):
        if settings.SSO_ENABLED and settings.LOCAL_LOGIN == "admins-only" and not user.is_superuser:
            # Same answer as a wrong password, so the page doesn't reveal
            # whether a password was right. The page itself says to use single sign-on.
            raise forms.ValidationError(
                self.error_messages["invalid_login"],
                code="invalid_login",
                params={"username": self.username_field.verbose_name},
            )
        super().confirm_login_allowed(user)


class ThrottledLoginForm(ThrottleMixin, AuthenticationForm):
    """The sign-in page's form."""


class ThrottledAdminLoginForm(ThrottleMixin, AdminAuthenticationForm):
    """The Admin site's sign-in form: the same limits, and staff only."""


class SectionSettingsForm(forms.ModelForm):
    """A section's settings, in groups. Options the site hasn't allowed are left out."""

    GROUPS = [
        ("Check-in", ["checkin_enabled", "late_after_minutes", "late_credit"]),
        (
            "Check-in safeguards (optional)",
            [
                "confirm_checkins",
                "one_checkin_per_device",
                "location_check",
                "location_latitude",
                "location_longitude",
                "location_radius_m",
            ],
        ),
        ("Students", ["student_view"]),
        ("Absence alert emails (optional)", ["alert_after_absences", "alert_student", "alert_advisor"]),
        ("Gradebook", ["grade_item_name"]),
    ]

    class Meta:
        model = Section
        fields = [
            "checkin_enabled",
            "late_after_minutes",
            "late_credit",
            "confirm_checkins",
            "one_checkin_per_device",
            "location_check",
            "location_latitude",
            "location_longitude",
            "location_radius_m",
            "student_view",
            "alert_after_absences",
            "alert_student",
            "alert_advisor",
            "grade_item_name",
        ]
        labels = {"location_latitude": "Classroom latitude", "location_longitude": "Classroom longitude"}
        help_texts = {
            "location_latitude": "Stand in the classroom and use the button below, or type it in.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        drop = set()
        if not settings.CHECKIN_LOCATION_ALLOWED:
            drop |= {"location_check", "location_latitude", "location_longitude", "location_radius_m"}
        if not settings.STUDENT_SELF_VIEW:
            drop.add("student_view")
        if not settings.ABSENCE_EMAILS:
            drop |= {"alert_after_absences", "alert_student", "alert_advisor"}
        elif not settings.ABSENCE_EMAILS_TO_ADVISORS:
            drop.add("alert_advisor")
        for name in drop:
            del self.fields[name]

    def groups(self):
        out = []
        for title, names in self.GROUPS:
            fields = [self[n] for n in names if n in self.fields]
            if fields:
                out.append((title, fields))
        return out

    def clean_late_credit(self):
        value = self.cleaned_data["late_credit"]
        if value < 0 or value > 1:
            raise forms.ValidationError("Enter a number from 0 to 1, such as 0.5 for half credit.")
        return value

    def clean_location_radius_m(self):
        value = self.cleaned_data["location_radius_m"]
        if not 25 <= value <= 5000:
            raise forms.ValidationError("Enter a distance from 25 to 5,000 metres.")
        return value

    def clean_alert_after_absences(self):
        value = self.cleaned_data["alert_after_absences"]
        if value is not None and value < 1:
            raise forms.ValidationError("Enter 1 or more, or leave it empty for no emails.")
        return value

    def clean(self):
        data = super().clean()
        if data.get("location_check"):
            lat, lon = data.get("location_latitude"), data.get("location_longitude")
            if lat is None or lon is None:
                raise forms.ValidationError("To check location, set the classroom's latitude and longitude.")
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise forms.ValidationError("That latitude or longitude isn't a real place.")
        if data.get("alert_after_absences") and not (data.get("alert_student") or data.get("alert_advisor")):
            raise forms.ValidationError("Choose who gets the absence alert, or leave the number empty.")
        return data


class RosterUploadForm(forms.Form):
    file = forms.FileField(
        label="Roster file (CSV)",
        help_text="An LMS class list export, or any CSV with a student ID column and names.",
    )
    complete = forms.BooleanField(
        required=False,
        initial=True,
        label="This file is the whole class",
        help_text="Students missing from the file are marked Dropped. Their past attendance is kept.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[
            "file"
        ].help_text = f"A {settings.LMS_NAME} class list export, or any CSV with a student ID column and names."

    def clean_file(self):
        f = self.cleaned_data["file"]
        if f.size > 2 * 1024 * 1024:
            raise forms.ValidationError("That file is larger than 2 MB. A class roster should be far smaller.")
        return f


class AddMeetingForm(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))


class CheckinForm(forms.Form):
    code = forms.CharField(
        label="Check-in code",
        max_length=12,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "autocapitalize": "characters",
                "spellcheck": "false",
                "inputmode": "text",
                "class": "code-input",
                "aria-describedby": "code-help",
            }
        ),
    )


class GradeExportForm(forms.Form):
    score = forms.ChoiceField(
        choices=[
            ("percent", "Percentage attended (grade item out of 100)"),
            ("points", "Points: 1 per meeting attended (grade item out of the number of meetings)"),
        ],
        widget=forms.RadioSelect,
        initial="percent",
    )
    identifier = forms.ChoiceField(
        choices=[("OrgDefinedId", "Org Defined ID (student ID)"), ("Username", "Username")],
        widget=forms.RadioSelect,
        initial="OrgDefinedId",
    )
