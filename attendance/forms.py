from __future__ import annotations

import hashlib
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from .models import LoginThrottle, Section

LOCKED = "Too many failed sign-in attempts. Wait {minutes} minutes and try again."


def _throttle_key(username: str) -> str:
    return hashlib.sha256((username or "").strip().lower().encode()).hexdigest()


class ThrottledLoginForm(AuthenticationForm):
    """Username and password sign-in that pauses after repeated failures.

    Counts are kept in the database, so every server and restart shares them.
    Campus single sign-on does its own throttling.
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
        return cleaned


class SectionSettingsForm(forms.ModelForm):
    class Meta:
        model = Section
        fields = ["checkin_enabled", "late_after_minutes", "late_credit", "grade_item_name"]

    def clean_late_credit(self):
        value = self.cleaned_data["late_credit"]
        if value < 0 or value > 1:
            raise forms.ValidationError("Enter a number from 0 to 1, such as 0.5 for half credit.")
        return value


class RosterUploadForm(forms.Form):
    file = forms.FileField(
        label="Roster file (CSV)",
        help_text="A CougarVIEW class list export, or any CSV with a student ID column and names.",
    )
    complete = forms.BooleanField(
        required=False,
        initial=True,
        label="This file is the whole class",
        help_text="Students missing from the file are marked Dropped. Their past attendance is kept.",
    )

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
