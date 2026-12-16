"""What Hicsum stores.

Attendance marks are confidential student records (education records under
FERPA in the United States, personal data under the GDPR in Europe). Store only what
attendance needs: no national identification numbers, no grades other than the
attendance score, no reasons for absences, no photos and no locations (the
optional location check keeps only pass or fail). See
docs/security.md for the full list and who can see what.
"""

from __future__ import annotations

import secrets
from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

DAY_LETTERS = "MTWRFSU"  # Monday ... Sunday, as most SIS schedules write them


class Term(models.Model):
    code = models.CharField(max_length=20, unique=True, help_text="The SIS term code, for example 202708.")
    name = models.CharField(max_length=100, help_text="For example Fall 2027.")
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.name

    def purge_after(self) -> date | None:
        days = settings.RETENTION_DAYS_AFTER_TERM
        return self.end_date + timedelta(days=days) if days else None


class Section(models.Model):
    term = models.ForeignKey(Term, on_delete=models.CASCADE, related_name="sections")
    external_id = models.CharField(
        "section ID", max_length=50, help_text="The SIS section ID (for example the CRN). Unique within a term."
    )
    subject = models.CharField(max_length=20)
    course_number = models.CharField(max_length=20)
    section_number = models.CharField(max_length=20, blank=True)
    title = models.CharField(max_length=200, blank=True)
    meeting_days = models.CharField(
        max_length=7, blank=True, help_text="Letters M T W R F S U, for example MWF. Empty for online sections."
    )
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True, help_text="Empty: the term's start date.")
    end_date = models.DateField(null=True, blank=True, help_text="Empty: the term's end date.")

    # Instructor choices
    checkin_enabled = models.BooleanField(
        "student check-in", default=False, help_text="Let students check themselves in with a code."
    )
    late_after_minutes = models.PositiveSmallIntegerField(
        "late after (minutes)",
        null=True,
        blank=True,
        help_text="Check-ins this many minutes after check-in opens count as Late. Empty: never late.",
    )
    late_credit = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=1,
        help_text="How much a Late counts towards the attendance score, from 0 to 1.",
    )
    grade_item_name = models.CharField(
        max_length=128,
        default="Attendance",
        help_text="The grade item's name in the LMS gradebook, exactly as it appears there.",
    )
    student_view = models.BooleanField(
        "students see their own record",
        default=True,
        help_text="Students can see their own marks and totals for this section.",
    )
    # Optional check-in safeguards, all off by default.
    confirm_checkins = models.BooleanField(
        "confirm each check-in",
        default=False,
        help_text="Check-ins wait on the attendance grid until you confirm them. Until then they count as absent.",
    )
    one_checkin_per_device = models.BooleanField(
        "one check-in per phone or computer",
        default=False,
        help_text="A browser that has checked in one student can't check in another for the same class meeting.",
    )
    location_check = models.BooleanField(
        "check location",
        default=False,
        help_text="Students are asked to share their location when they check in. Only pass or fail is kept, "
        "never where they were. A check-in that fails waits for you to confirm it.",
    )
    location_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_radius_m = models.PositiveIntegerField(
        "distance allowed (metres)",
        default=150,
        help_text="How far from the classroom a check-in may be. Phone locations indoors are often off by 50 metres "
        "or more.",
    )
    # Optional early-alert emails, off until a number is set.
    alert_after_absences = models.PositiveSmallIntegerField(
        "email an alert after this many absences",
        null=True,
        blank=True,
        help_text="Empty: no emails. Sent overnight, once per student. Excused absences don't count.",
    )
    alert_student = models.BooleanField("send the alert to the student", default=True)
    alert_advisor = models.BooleanField(
        "also send the alert to the student's advisor",
        default=False,
        help_text="Only for students whose roster lists an advisor's email.",
    )

    class Meta:
        ordering = ["subject", "course_number", "section_number"]
        constraints = [models.UniqueConstraint(fields=["term", "external_id"], name="unique_section_per_term")]

    def __str__(self) -> str:
        return self.label

    @property
    def label(self) -> str:
        number = f"-{self.section_number}" if self.section_number else ""
        return f"{self.subject} {self.course_number}{number}"

    @property
    def first_day(self) -> date:
        return self.start_date or self.term.start_date

    @property
    def last_day(self) -> date:
        return self.end_date or self.term.end_date

    def scheduled_dates(self) -> list[date]:
        """Every date the meeting pattern says the section meets."""
        weekdays = {DAY_LETTERS.index(c) for c in self.meeting_days.upper() if c in DAY_LETTERS}
        if not weekdays:
            return []
        out, day = [], self.first_day
        while day <= self.last_day:
            if day.weekday() in weekdays:
                out.append(day)
            day += timedelta(days=1)
        return out


class SectionStaff(models.Model):
    """Who may take attendance for a section."""

    INSTRUCTOR, TA = "instructor", "ta"
    ROLES = [(INSTRUCTOR, "Instructor"), (TA, "Teaching assistant")]

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="staff")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="section_roles")
    role = models.CharField(max_length=20, choices=ROLES, default=INSTRUCTOR)
    can_export = models.BooleanField(
        default=True, help_text="May download reports and gradebook files. Teaching assistants default to no."
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["section", "user"], name="unique_staff_per_section")]
        verbose_name = "section staff member"

    def __str__(self) -> str:
        return f"{self.user} ({self.get_role_display()}) in {self.section}"


class Student(models.Model):
    campus_id = models.CharField(
        "campus ID", max_length=50, unique=True, help_text="The roster's student ID (SIS ID or LMS OrgDefinedId)."
    )
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    preferred_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    lms_username = models.CharField(
        "LMS username", max_length=150, blank=True, help_text="For gradebook files when the LMS matches by username."
    )
    advisor_email = models.EmailField(
        blank=True, help_text="From the roster or SIS feed. Used only for absence alerts, when they are turned on."
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="student",
        help_text="Filled in when the student first signs in.",
    )

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self) -> str:
        return self.display_name

    @property
    def display_name(self) -> str:
        first = self.preferred_name or self.first_name
        return f"{self.last_name}, {first}".strip(", ") or self.campus_id


class Enrollment(models.Model):
    ACTIVE, DROPPED = "active", "dropped"
    STATUSES = [(ACTIVE, "Enrolled"), (DROPPED, "Dropped")]

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="enrollments")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(max_length=10, choices=STATUSES, default=ACTIVE)
    dropped_on = models.DateField(null=True, blank=True)
    extended_checkin = models.BooleanField(
        default=False,
        help_text="Gets extra minutes to check in. The reason is never stored here.",
    )

    class Meta:
        ordering = ["student__last_name", "student__first_name"]
        constraints = [models.UniqueConstraint(fields=["section", "student"], name="unique_enrollment")]

    def __str__(self) -> str:
        return f"{self.student} in {self.section}"

    @property
    def active(self) -> bool:
        return self.status == self.ACTIVE


class Meeting(models.Model):
    """One class meeting, the unit attendance is taken for."""

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="meetings")
    date = models.DateField()
    cancelled = models.BooleanField(default=False, help_text="Cancelled meetings don't count.")
    taken = models.BooleanField(default=False, help_text="Attendance was saved or check-in was used.")
    # Check-in
    checkin_secret = models.CharField(max_length=64, blank=True)
    checkin_opened_at = models.DateTimeField(null=True, blank=True)
    checkin_closes_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date", "id"]

    def __str__(self) -> str:
        return f"{self.section} on {self.date:%a %b} {self.date.day}"

    @property
    def counts(self) -> bool:
        return self.taken and not self.cancelled

    def open_checkin(self, minutes: int | None = None) -> None:
        now = timezone.now()
        self.checkin_secret = secrets.token_hex(32)
        self.checkin_opened_at = now
        self.checkin_closes_at = now + timedelta(minutes=minutes or settings.CHECKIN_MAX_MINUTES)
        self.taken = True
        self.save(update_fields=["checkin_secret", "checkin_opened_at", "checkin_closes_at", "taken"])

    def close_checkin(self) -> None:
        self.checkin_closes_at = timezone.now()
        self.save(update_fields=["checkin_closes_at"])

    def checkin_is_open(self, extended: bool = False, now=None) -> bool:
        if not (self.checkin_secret and self.checkin_opened_at and self.checkin_closes_at):
            return False
        now = now or timezone.now()
        closes = self.checkin_closes_at
        if extended:
            closes += timedelta(minutes=settings.CHECKIN_EXTENDED_MINUTES)
        return self.checkin_opened_at <= now < closes


class Mark(models.Model):
    PRESENT, ABSENT, LATE, EXCUSED = "P", "A", "L", "E"
    STATUSES = [(PRESENT, "Present"), (ABSENT, "Absent"), (LATE, "Late"), (EXCUSED, "Excused")]
    MANUAL, CHECKIN, IMPORT = "manual", "checkin", "import"
    SOURCES = [(MANUAL, "Instructor"), (CHECKIN, "Student check-in"), (IMPORT, "Import")]

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="marks")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name="marks")
    status = models.CharField(max_length=1, choices=STATUSES)
    note = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=10, choices=SOURCES, default=MANUAL)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    confirmed = models.BooleanField(
        default=True, help_text="False: a check-in waiting for the instructor. It counts as absent until confirmed."
    )
    location_ok = models.BooleanField(
        null=True, blank=True, help_text="Result of the optional location check. Empty: not checked."
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["meeting", "enrollment"], name="one_mark_per_meeting")]

    def __str__(self) -> str:
        return f"{self.enrollment.student}: {self.get_status_display()} on {self.meeting.date}"

    @property
    def counted_status(self) -> str:
        """The status that counts in totals: an unconfirmed check-in counts as Absent."""
        return self.status if self.confirmed else self.ABSENT


class DeviceCheckin(models.Model):
    """Which browser checked in which student, for the one-per-device safeguard.

    Holds a hash of a random cookie value, never a device fingerprint. Rows are
    deleted when check-in closes, and by the nightly job.
    """

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="+")
    token_hash = models.CharField(max_length=64)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["meeting", "token_hash"], name="one_student_per_device")]


class AbsenceAlert(models.Model):
    """An absence alert email that was sent, so each student gets one per section."""

    enrollment = models.OneToOneField(Enrollment, on_delete=models.CASCADE, related_name="absence_alert")
    absences = models.PositiveSmallIntegerField()
    sent_at = models.DateTimeField(default=timezone.now)
    to_student = models.BooleanField(default=False)
    to_advisor = models.BooleanField(default=False)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self) -> str:
        return f"Alert for {self.enrollment} after {self.absences} absences"


class CheckinAttempt(models.Model):
    """Wrong check-in codes, counted in the database so every server shares the count."""

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="+")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="+")
    failures = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["meeting", "student"], name="one_attempt_row")]


class LoginThrottle(models.Model):
    """Failed password sign-ins per username (hashed), shared by every server."""

    key = models.CharField(max_length=64, unique=True)
    failures = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class AuditEvent(models.Model):
    """Who looked at or changed student records, and when.

    Records the person acting, never a student's network address.
    """

    when = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_name = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=60, db_index=True)
    section = models.ForeignKey(Section, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    section_label = models.CharField(max_length=100, blank=True)
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-when"]

    def __str__(self) -> str:
        return f"{self.when:%Y-%m-%d %H:%M} {self.actor_name} {self.action}"


class TwoFactorDevice(models.Model):
    """A person's authenticator app, for two-factor sign-in (hicsum/two_factor.py).

    A row is only written once the person types a first code, which proves the
    app is set up (``confirmed``); until then the new key waits in their
    session. Recovery codes are stored only as password hashes. Deleting this
    row resets two-factor sign-in for the person (``manage.py
    reset_two_factor`` does the same)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor")
    secret = models.CharField(max_length=64)
    created = models.DateTimeField(default=timezone.now)
    confirmed = models.DateTimeField(null=True, blank=True)
    last_step = models.BigIntegerField(default=-1, help_text="The last code's time step, so no code works twice.")
    last_used = models.DateTimeField(null=True, blank=True)
    recovery_codes = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "two-factor sign-in"
        verbose_name_plural = "two-factor sign-in"

    def __str__(self) -> str:
        return f"Two-factor sign-in for {self.user}"

    @property
    def recovery_codes_left(self) -> int:
        return len(self.recovery_codes or [])


class Heartbeat(models.Model):
    """When a job that runs outside the web app last reported in.

    ``backup`` is written by ``manage.py record_backup`` (the bundled backup
    commands run it), ``backup_offsite`` and ``backup_verified`` by its
    ``--offsite`` and ``--verified`` flags, ``nightly`` by ``run_nightly``,
    ``health_check`` by ``check_health``, and ``update`` by ``manage.py
    record_update`` (the weekly ``update --auto`` job runs it).
    """

    BACKUP, HEALTH_CHECK, UPDATE, NIGHTLY = "backup", "health_check", "update", "nightly"
    BACKUP_OFFSITE, BACKUP_VERIFIED = "backup_offsite", "backup_verified"

    key = models.CharField(max_length=40, unique=True)
    last = models.DateTimeField(default=timezone.now)
    ok = models.BooleanField(default=True)
    detail = models.CharField(max_length=500, blank=True)

    def __str__(self) -> str:
        return f"{self.key} {self.last:%Y-%m-%d %H:%M}"

    @classmethod
    def beat(cls, key: str, ok: bool = True, detail: str = "") -> Heartbeat:
        row, _ = cls.objects.update_or_create(
            key=key, defaults={"last": timezone.now(), "ok": ok, "detail": detail[:500]}
        )
        return row

    @classmethod
    def get(cls, key: str) -> Heartbeat | None:
        return cls.objects.filter(key=key).first()


class HealthAlert(models.Model):
    """A problem ``check_health`` found, so each one is emailed once (and again
    every 24 hours while it lasts), and a note goes out when it is fixed."""

    key = models.CharField(max_length=60, unique=True)
    title = models.CharField(max_length=200)
    detail = models.TextField(blank=True)
    first_seen = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(default=timezone.now)
    last_sent = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=True)
    resolved = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-active", "-last_seen"]
        verbose_name = "health alert"

    def __str__(self) -> str:
        return self.title
