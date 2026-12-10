from __future__ import annotations

import io
import time
from datetime import timedelta

import segno
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_POST

from . import alerts, audit, checkin, reports, rosters, safeguards
from .access import is_admin, section_for, staff_sections
from .forms import AddMeetingForm, CheckinForm, GradeExportForm, RosterUploadForm, SectionSettingsForm
from .models import AbsenceAlert, CheckinAttempt, DeviceCheckin, Enrollment, Mark, Meeting, Section, Student, Term
from .security_headers import PERMISSIONS_POLICY_WITH_LOCATION

STATUS_CHOICES = Mark.STATUSES


def _student_for(user) -> Student | None:
    return getattr(user, "student", None) if user.is_authenticated else None


def _meeting_access(request, pk: int, **kwargs):
    meeting = get_object_or_404(Meeting.objects.select_related("section__term"), pk=pk)
    access = section_for(request, meeting.section_id, **kwargs)
    return meeting, access


def _checkin_url(request) -> str:
    base = settings.SITE_URL or request.build_absolute_uri("/").rstrip("/")
    return base + reverse("hicsum:checkin")


# --- Home ---------------------------------------------------------------------


@login_required
def home(request):
    sections = list(staff_sections(request.user))
    student = _student_for(request.user)
    if not sections and student is not None and not is_admin(request.user):
        return redirect("hicsum:my_attendance" if settings.STUDENT_SELF_VIEW else "hicsum:checkin")
    today = timezone.localdate()
    term_filter = request.GET.get("term", "")
    if is_admin(request.user) and term_filter:
        # Administrators can list any term's sections; opening one is logged.
        sections = list(Section.objects.select_related("term").filter(term__code=term_filter))
    current = [s for s in sections if s.first_day - timedelta(days=14) <= today <= s.last_day + timedelta(days=14)]
    other = [s for s in sections if s not in current]
    return render(
        request,
        "hicsum/home.html",
        {
            "current": current,
            "other": other,
            "student": student,
            "terms": Term.objects.all() if is_admin(request.user) else [],
            "term_filter": term_filter,
        },
    )


# --- Sections -------------------------------------------------------------------


@login_required
def section_detail(request, pk: int):
    access = section_for(request, pk)
    section = access.section
    today = timezone.localdate()
    meetings = list(
        section.meetings.annotate(
            marked=Count("marks"), pending=Count("marks", filter=Q(marks__confirmed=False))
        ).order_by("date", "id")
    )
    past = [m for m in meetings if m.date <= today]
    upcoming = [m for m in meetings if m.date > today][:5]
    _, totals = reports.section_totals(section, include_dropped=False)
    return render(
        request,
        "hicsum/section.html",
        {
            "access": access,
            "section": section,
            "past": list(reversed(past)),
            "upcoming": upcoming,
            "today_meeting": next((m for m in meetings if m.date == today and not m.cancelled), None),
            "enrolled": section.enrollments.filter(status=Enrollment.ACTIVE).count(),
            "alerts": reports.streak_alerts(totals),
            "streak": settings.ABSENCE_STREAK_ALERT,
            "has_schedule": bool(section.meeting_days),
            "alerts_on": alerts.alerts_on(section),
            "alerts_due": alerts.due(section) if alerts.alerts_on(section) else [],
            "alerts_sent": AbsenceAlert.objects.filter(enrollment__section=section).select_related(
                "enrollment__student"
            ),
        },
    )


@login_required
def section_settings(request, pk: int):
    access = section_for(request, pk, settings_change=request.method == "POST")
    section = access.section
    form = SectionSettingsForm(request.POST or None, instance=section)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit.record("section.settings_changed", request.user, section, fields=",".join(form.changed_data))
        messages.success(request, "Section settings saved.")
        return redirect("hicsum:section", pk=section.pk)
    response = render(request, "hicsum/section_settings.html", {"access": access, "section": section, "form": form})
    if "location_check" in form.fields:
        response.headers["Permissions-Policy"] = PERMISSIONS_POLICY_WITH_LOCATION
    return response


@login_required
@require_POST
def create_meetings(request, pk: int):
    access = section_for(request, pk)
    section = access.section
    existing = set(section.meetings.values_list("date", flat=True))
    new = [Meeting(section=section, date=d) for d in section.scheduled_dates() if d not in existing]
    Meeting.objects.bulk_create(new)
    audit.record("meetings.created_from_schedule", request.user, section, count=len(new))
    if new:
        messages.success(request, f"Added {len(new)} class meetings from the section's schedule.")
    else:
        messages.info(request, "Every scheduled class meeting is already listed.")
    return redirect("hicsum:section", pk=section.pk)


@login_required
@require_POST
def add_meeting(request, pk: int):
    access = section_for(request, pk)
    form = AddMeetingForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a date for the new class meeting.")
        return redirect("hicsum:section", pk=pk)
    meeting = Meeting.objects.create(section=access.section, date=form.cleaned_data["date"])
    audit.record("meeting.added", request.user, access.section, date=meeting.date)
    return redirect("hicsum:meeting", pk=meeting.pk)


@login_required
@require_POST
def take_today(request, pk: int):
    access = section_for(request, pk)
    today = timezone.localdate()
    meeting = access.section.meetings.filter(date=today, cancelled=False).first()
    if meeting is None:
        meeting = Meeting.objects.create(section=access.section, date=today)
        audit.record("meeting.added", request.user, access.section, date=today)
    return redirect("hicsum:meeting", pk=meeting.pk)


# --- Taking attendance -------------------------------------------------------------


def _grid_rows(meeting: Meeting):
    enrollments = list(
        meeting.section.enrollments.select_related("student")
        .filter(Q(status=Enrollment.ACTIVE) | Q(marks__meeting=meeting))
        .distinct()
    )
    marks = {m.enrollment_id: m for m in meeting.marks.all()}
    used_checkin = meeting.checkin_opened_at is not None
    rows = []
    for e in enrollments:
        mark = marks.get(e.pk)
        default = Mark.ABSENT if used_checkin else Mark.PRESENT
        rows.append({"enrollment": e, "mark": mark, "status": mark.status if mark else default, "saved": bool(mark)})
    return rows


@login_required
def meeting_grid(request, pk: int):
    meeting, access = _meeting_access(request, pk)
    if request.method == "POST":
        action = request.POST.get("action", "save")
        if action == "cancel":
            meeting.cancelled = not meeting.cancelled
            meeting.save(update_fields=["cancelled"])
            audit.record(
                "meeting.cancelled" if meeting.cancelled else "meeting.restored",
                request.user,
                meeting.section,
                date=meeting.date,
            )
            return redirect("hicsum:meeting", pk=meeting.pk)
        if action == "delete" and not meeting.marks.exists():
            section_pk = meeting.section_id
            audit.record("meeting.deleted", request.user, meeting.section, date=meeting.date)
            meeting.delete()
            messages.success(request, "Class meeting removed.")
            return redirect("hicsum:section", pk=section_pk)
        changed = _save_grid(request, meeting)
        messages.success(request, f"Attendance saved for {meeting.date:%A, %B} {meeting.date.day}.")
        audit.record("marks.saved", request.user, meeting.section, date=meeting.date, changed=changed)
        return redirect("hicsum:meeting", pk=meeting.pk)
    rows = _grid_rows(meeting)
    counts = {code: sum(1 for r in rows if r["status"] == code) for code, _ in STATUS_CHOICES}
    pending = sum(1 for r in rows if r["mark"] and not r["mark"].confirmed)
    return render(
        request,
        "hicsum/meeting.html",
        {
            "meeting": meeting,
            "section": meeting.section,
            "access": access,
            "rows": rows,
            "statuses": STATUS_CHOICES,
            "counts": counts,
            "pending": pending,
            "checkin_open": meeting.checkin_is_open(),
            "notes_enabled": settings.NOTES_ENABLED,
            "note_max": settings.NOTE_MAX_LENGTH,
        },
    )


@transaction.atomic
def _save_grid(request, meeting: Meeting) -> int:
    valid = {code for code, _ in STATUS_CHOICES}
    changed = 0
    enrollments = meeting.section.enrollments.all()
    existing = {m.enrollment_id: m for m in meeting.marks.select_for_update()}
    for e in enrollments:
        status = request.POST.get(f"status-{e.pk}")
        if status not in valid:
            continue
        note = request.POST.get(f"note-{e.pk}", "")[: settings.NOTE_MAX_LENGTH] if settings.NOTES_ENABLED else ""
        mark = existing.get(e.pk)
        if mark is None:
            Mark.objects.create(meeting=meeting, enrollment=e, status=status, note=note, updated_by=request.user)
            changed += 1
        elif mark.status != status or (settings.NOTES_ENABLED and mark.note != note):
            if mark.status != status:
                mark.confirmed = True
            mark.status, mark.note, mark.updated_by = status, note, request.user
            if mark.source == Mark.CHECKIN and mark.status not in (Mark.PRESENT, Mark.LATE):
                mark.source = Mark.MANUAL
            mark.save()
            changed += 1
    if not meeting.taken:
        meeting.taken = True
        meeting.save(update_fields=["taken"])
    return changed


@login_required
@require_POST
def mark_update(request, pk: int):
    """Saves one student's mark as soon as the instructor changes it (JavaScript)."""
    meeting, access = _meeting_access(request, pk)
    enrollment = get_object_or_404(Enrollment, pk=request.POST.get("enrollment"), section=meeting.section)
    status = request.POST.get("status")
    if status not in {c for c, _ in STATUS_CHOICES}:
        return JsonResponse({"error": "Unknown status."}, status=400)
    note = request.POST.get("note")
    with transaction.atomic():
        mark, created = Mark.objects.select_for_update().get_or_create(
            meeting=meeting, enrollment=enrollment, defaults={"status": status, "updated_by": request.user}
        )
        if note is None:
            mark.confirmed = True  # the instructor chose this mark (a note-only change leaves it waiting)
        mark.status, mark.updated_by = status, request.user
        if note is not None and settings.NOTES_ENABLED:
            mark.note = note[: settings.NOTE_MAX_LENGTH]
        mark.save()
        if not meeting.taken:
            meeting.taken = True
            meeting.save(update_fields=["taken"])
    audit.record(
        "mark.changed",
        request.user,
        meeting.section,
        date=meeting.date,
        student=enrollment.student.campus_id,
        status=status,
    )
    return JsonResponse({"ok": True, "status": mark.status, "confirmed": mark.confirmed})


@login_required
@require_POST
def confirm_checkins(request, pk: int):
    """Confirms one waiting check-in, or all of them, for the confirm safeguard."""
    meeting, access = _meeting_access(request, pk)
    waiting = meeting.marks.filter(confirmed=False)
    if request.POST.get("enrollment"):
        waiting = waiting.filter(enrollment_id=request.POST["enrollment"])
    confirmed = waiting.update(confirmed=True, updated_by=request.user, updated_at=timezone.now())
    audit.record("checkin.confirmed", request.user, meeting.section, date=meeting.date, count=confirmed)
    messages.success(request, f"Confirmed {confirmed} check-in{'s' if confirmed != 1 else ''}.")
    return redirect("hicsum:meeting", pk=meeting.pk)


@login_required
@require_GET
def meeting_marks(request, pk: int):
    """Current marks, polled by the attendance grid while check-in is open."""
    meeting, _ = _meeting_access(request, pk)
    marks = {
        str(m.enrollment_id): {
            "status": m.status,
            "checkin": m.source == Mark.CHECKIN,
            "confirmed": m.confirmed,
            "location_ok": m.location_ok,
        }
        for m in meeting.marks.all()
    }
    return JsonResponse({"marks": marks, "checkin_open": meeting.checkin_is_open()})


# --- Check-in: instructor side -------------------------------------------------------------


@login_required
@require_POST
def checkin_start(request, pk: int):
    meeting, access = _meeting_access(request, pk)
    if not meeting.section.checkin_enabled:
        messages.error(request, "Turn on student check-in in the section's settings first.")
        return redirect("hicsum:meeting", pk=meeting.pk)
    if meeting.cancelled:
        raise PermissionDenied("This class meeting is cancelled.")
    meeting.open_checkin()
    audit.record("checkin.opened", request.user, meeting.section, date=meeting.date)
    return redirect("hicsum:projector", pk=meeting.pk)


@login_required
@require_POST
def checkin_stop(request, pk: int):
    meeting, access = _meeting_access(request, pk)
    meeting.close_checkin()
    DeviceCheckin.objects.filter(meeting=meeting).delete()
    audit.record(
        "checkin.closed",
        request.user,
        meeting.section,
        date=meeting.date,
        checked_in=meeting.marks.filter(source=Mark.CHECKIN).count(),
    )
    messages.success(request, "Check-in closed. Students who didn't check in show as Absent until you save.")
    return redirect("hicsum:meeting", pk=meeting.pk)


@login_required
def projector(request, pk: int):
    meeting, _ = _meeting_access(request, pk)
    return render(
        request,
        "hicsum/projector.html",
        {
            "meeting": meeting,
            "section": meeting.section,
            "open": meeting.checkin_is_open(),
            "code": checkin.current_code(meeting) if meeting.checkin_is_open() else "",
            "seconds_left": checkin.seconds_left(),
            "checkin_url": _checkin_url(request),
            "enrolled": meeting.section.enrollments.filter(status=Enrollment.ACTIVE).count(),
            "checked_in": meeting.marks.filter(source=Mark.CHECKIN).count(),
        },
    )


@login_required
@require_GET
def projector_state(request, pk: int):
    meeting, _ = _meeting_access(request, pk)
    is_open = meeting.checkin_is_open()
    now = time.time()
    return JsonResponse(
        {
            "open": is_open,
            "code": checkin.current_code(meeting, now) if is_open else "",
            "window": checkin.window(now),
            "seconds_left": checkin.seconds_left(now),
            "checked_in": meeting.marks.filter(source=Mark.CHECKIN).count(),
            "closes_at": meeting.checkin_closes_at.isoformat() if meeting.checkin_closes_at else None,
        }
    )


@login_required
@require_GET
def projector_qr(request, pk: int):
    meeting, _ = _meeting_access(request, pk)
    if not meeting.checkin_is_open():
        raise Http404
    url = f"{_checkin_url(request)}?code={checkin.current_code(meeting)}"
    buffer = io.BytesIO()
    segno.make(url, error="m").save(
        buffer,
        kind="svg",
        scale=10,
        border=2,
        dark="#000",
        light="#fff",
        xmldecl=True,
        svgns=True,
        omitsize=True,
        title="Check-in QR code",
    )
    response = HttpResponse(buffer.getvalue(), content_type="image/svg+xml")
    response["Cache-Control"] = "no-store"
    return response


# --- Check-in: student side --------------------------------------------------------------


def _open_meetings_for(student: Student):
    now = timezone.now()
    window_start = now - timedelta(minutes=settings.CHECKIN_EXTENDED_MINUTES)
    return (
        Meeting.objects.filter(
            section__enrollments__student=student,
            section__enrollments__status=Enrollment.ACTIVE,
            section__checkin_enabled=True,
            cancelled=False,
            checkin_opened_at__lte=now,
            checkin_closes_at__gt=window_start,
        )
        .select_related("section")
        .distinct()
    )


DEVICE_REFUSED = (
    "This phone or browser has already checked in another student for this class. "
    "Each student checks in on their own device. If that's a problem, ask your instructor."
)


@login_required
def student_checkin(request):
    student = _student_for(request.user)
    if student is None:
        return render(request, "hicsum/checkin_not_student.html", status=403)
    form = CheckinForm(request.POST or None, initial={"code": request.GET.get("code", "")[:12]})
    open_sections = [m.section for m in _open_meetings_for(student)]
    needs_location = any(safeguards.location_active(s) for s in open_sections)
    needs_device = any(s.one_checkin_per_device for s in open_sections)
    token = safeguards.device_token(request)
    new_token = None
    if needs_device and token is None:
        token = new_token = safeguards.new_device_token()
    if request.method == "POST" and form.is_valid():
        result = _try_checkin(request, student, form.cleaned_data["code"], token)
        if result["ok"]:
            response = render(request, "hicsum/checkin_done.html", result)
            if new_token:
                safeguards.set_device_cookie(response, new_token)
            return response
        form.add_error("code", result["message"])
    response = render(
        request, "hicsum/checkin.html", {"form": form, "student": student, "needs_location": needs_location}
    )
    if needs_location:
        response.headers["Permissions-Policy"] = PERMISSIONS_POLICY_WITH_LOCATION
    if new_token:
        safeguards.set_device_cookie(response, new_token)
    return response


def _try_checkin(request, student: Student, code: str, token: str | None = None) -> dict:
    candidates = []
    for meeting in _open_meetings_for(student):
        enrollment = meeting.section.enrollments.get(student=student)
        if meeting.checkin_is_open(extended=enrollment.extended_checkin):
            candidates.append((meeting, enrollment))
    if not candidates:
        return {"ok": False, "message": "None of your classes has check-in open right now. Ask your instructor."}
    for meeting, enrollment in candidates:
        attempt, _ = CheckinAttempt.objects.get_or_create(meeting=meeting, student=student)
        if attempt.failures >= settings.CHECKIN_MAX_ATTEMPTS:
            return {"ok": False, "message": "Too many wrong codes. Ask your instructor to mark you present."}
        if checkin.verify(meeting, code):
            return _record_checkin(request, meeting, enrollment, token)
    for meeting, _ in candidates:
        CheckinAttempt.objects.filter(meeting=meeting, student=student).update(failures=F("failures") + 1)
    return {
        "ok": False,
        "message": "That code didn't match. Check the screen and try again; it changes every "
        f"{settings.CHECKIN_CODE_SECONDS} seconds.",
    }


def _record_checkin(request, meeting: Meeting, enrollment: Enrollment, token: str | None = None) -> dict:
    now = timezone.now()
    section = meeting.section
    device_hash = safeguards.token_hash(token) if section.one_checkin_per_device and token else None
    if section.one_checkin_per_device:
        used_by_other = (
            device_hash is None
            or DeviceCheckin.objects.filter(meeting=meeting, token_hash=device_hash)
            .exclude(student=enrollment.student)
            .exists()
        )
        if used_by_other:
            audit.record("checkin.device_refused", request.user, section, date=meeting.date)
            return {"ok": False, "message": DEVICE_REFUSED}
    location_ok = safeguards.location_result(section, request.POST)
    confirmed = not (section.confirm_checkins or location_ok is False)
    late = bool(
        section.late_after_minutes is not None
        and now > meeting.checkin_opened_at + timedelta(minutes=section.late_after_minutes)
    )
    status = Mark.LATE if late else Mark.PRESENT
    fields = {
        "status": status,
        "source": Mark.CHECKIN,
        "checked_in_at": now,
        "updated_by": request.user,
        "confirmed": confirmed,
        "location_ok": location_ok,
    }
    try:
        with transaction.atomic():
            mark, created = Mark.objects.get_or_create(meeting=meeting, enrollment=enrollment, defaults=fields)
    except IntegrityError:
        mark, created = Mark.objects.get(meeting=meeting, enrollment=enrollment), False
    replaced = False
    if not created and mark.status == Mark.ABSENT and mark.updated_at < meeting.checkin_opened_at:
        # An Absent saved before check-in opened (the grid's defaults) gives way to
        # the check-in. One the instructor set while check-in was open stays.
        for name, value in fields.items():
            setattr(mark, name, value)
        mark.save()
        replaced = True
    if created or replaced:
        if device_hash:
            try:
                with transaction.atomic():
                    DeviceCheckin.objects.get_or_create(
                        meeting=meeting, token_hash=device_hash, defaults={"student": enrollment.student}
                    )
            except IntegrityError:
                pass
        audit.record(
            "checkin.student",
            request.user,
            section,
            date=meeting.date,
            status=mark.status,
            confirmed=mark.confirmed,
            location_ok="" if location_ok is None else location_ok,
        )
    return {
        "ok": True,
        "already": not (created or replaced),
        "by_instructor": mark.source != Mark.CHECKIN,
        "pending": not mark.confirmed,
        "location_failed": mark.location_ok is False,
        "section": section,
        "meeting": meeting,
        "status": mark.get_status_display(),
        "time": mark.checked_in_at or now,
        "self_view": settings.STUDENT_SELF_VIEW and section.student_view,
    }


# --- Students: their own record ------------------------------------------------------------


@login_required
def my_attendance(request):
    student = _student_for(request.user)
    if student is None:
        return redirect("hicsum:home")
    if not settings.STUDENT_SELF_VIEW:
        return render(request, "hicsum/my_attendance.html", {"student": student, "turned_off": True})
    items = []
    for enrollment in student.enrollments.select_related("section__term").order_by("-section__term__start_date"):
        if not enrollment.section.student_view:
            items.append({"enrollment": enrollment, "hidden": True})
            continue
        meetings, totals = reports.section_totals(enrollment.section)
        mine = next(t for t in totals if t.enrollment.pk == enrollment.pk)
        rows = []
        for m in meetings:
            if enrollment.dropped_on and m.date > enrollment.dropped_on:
                continue
            mark = mine.marks.get(m.pk)
            if mark and not mark.confirmed:
                label = "Checked in, waiting for your instructor to confirm"
            else:
                label = mark.get_status_display() if mark else "Absent"
            rows.append({"meeting": m, "status": label})
        items.append(
            {
                "enrollment": enrollment,
                "totals": mine,
                "rows": rows,
                "percent": mine.percent(enrollment.section.late_credit),
            }
        )
    return render(request, "hicsum/my_attendance.html", {"student": student, "items": items})


# --- Rosters ---------------------------------------------------------------------------------

SESSION_KEY = "roster_upload"


@login_required
def roster(request, pk: int):
    access = section_for(request, pk)
    section = access.section
    if request.method == "POST":
        enrollment = get_object_or_404(Enrollment, pk=request.POST.get("enrollment"), section=section)
        enrollment.extended_checkin = request.POST.get("extended") == "on"
        enrollment.save(update_fields=["extended_checkin"])
        audit.record(
            "enrollment.extended_checkin",
            request.user,
            section,
            student=enrollment.student.campus_id,
            on=enrollment.extended_checkin,
        )
        messages.success(request, f"Saved for {enrollment.student.display_name}.")
        return redirect("hicsum:roster", pk=section.pk)
    return render(
        request,
        "hicsum/roster.html",
        {
            "access": access,
            "section": section,
            "enrollments": section.enrollments.select_related("student"),
            "form": RosterUploadForm(),
            "extended_minutes": settings.CHECKIN_EXTENDED_MINUTES,
        },
    )


@login_required
@require_POST
def roster_upload(request, pk: int):
    access = section_for(request, pk)
    section = access.section
    form = RosterUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(
            request,
            "hicsum/roster.html",
            {
                "access": access,
                "section": section,
                "form": form,
                "enrollments": section.enrollments.select_related("student"),
                "extended_minutes": settings.CHECKIN_EXTENDED_MINUTES,
            },
        )
    parsed = rosters.parse_roster(form.cleaned_data["file"].read())
    complete = form.cleaned_data["complete"]
    if not parsed.rows:
        for error in parsed.errors:
            messages.error(request, error)
        return redirect("hicsum:roster", pk=section.pk)
    request.session[SESSION_KEY] = {
        "section": section.pk,
        "complete": complete,
        "rows": [r.__dict__ for r in parsed.rows],
    }
    changes = rosters.preview(section, parsed.rows, complete)
    return render(
        request,
        "hicsum/roster_preview.html",
        {"access": access, "section": section, "changes": changes, "parsed": parsed, "complete": complete},
    )


@login_required
@require_POST
def roster_confirm(request, pk: int):
    access = section_for(request, pk)
    data = request.session.pop(SESSION_KEY, None)
    if not data or data.get("section") != access.section.pk:
        messages.error(request, "That upload has expired. Please upload the file again.")
        return redirect("hicsum:roster", pk=pk)
    rows = [rosters.RosterRow(**r) for r in data["rows"]]
    changes = rosters.apply(access.section, rows, data["complete"])
    audit.record(
        "roster.imported",
        request.user,
        access.section,
        added=len(changes.added),
        returning=len(changes.returning),
        dropped=len(changes.dropped),
    )
    messages.success(
        request,
        f"Roster updated: {len(changes.added)} added, {len(changes.returning)} back, "
        f"{len(changes.dropped)} marked dropped, {changes.unchanged} unchanged.",
    )
    return redirect("hicsum:roster", pk=pk)


# --- Reports and exports ----------------------------------------------------------------------


@login_required
def report(request, pk: int):
    access = section_for(request, pk)
    section = access.section
    meetings, totals = reports.section_totals(section)
    audit.record("report.viewed", request.user, section)
    rows = []
    for t in totals:
        cells = []
        for m in meetings:
            if t.enrollment.dropped_on and m.date > t.enrollment.dropped_on:
                cells.append("")
            else:
                mark = t.marks.get(m.pk)
                cells.append(mark.counted_status if mark else Mark.ABSENT)
        rows.append({"t": t, "cells": cells, "percent": t.percent(section.late_credit)})
    return render(
        request,
        "hicsum/report.html",
        {
            "access": access,
            "section": section,
            "meetings": meetings,
            "rows": rows,
            "export_form": GradeExportForm(),
            "status_names": dict(STATUS_CHOICES),
        },
    )


def _download(content: str, filename: str) -> HttpResponse:
    response = HttpResponse("﻿" + content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


def _file_stem(section) -> str:
    return slugify(f"{section.term.code}-{section.label}") or "section"


@login_required
@require_GET
def export_full(request, pk: int):
    access = section_for(request, pk, export=True)
    audit.record("export.full", request.user, access.section)
    return _download(reports.full_csv(access.section), f"attendance-{_file_stem(access.section)}-FERPA.csv")


@login_required
@require_POST
def export_grades(request, pk: int):
    access = section_for(request, pk, export=True)
    form = GradeExportForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a score type and an identifier.")
        return redirect("hicsum:report", pk=pk)
    score, identifier = form.cleaned_data["score"], form.cleaned_data["identifier"]
    audit.record("export.grades", request.user, access.section, score=score, identifier=identifier)
    content = reports.d2l_grade_csv(access.section, score, identifier)
    return _download(content, f"grades-{_file_stem(access.section)}-FERPA.csv")


# --- Administrators ---------------------------------------------------------------------------


@user_passes_test(is_admin)
def last_attended(request):
    """Administrators only: every student's last date attended, for a whole term."""
    term = Term.objects.filter(code=request.GET.get("term", "")).first()
    rows = []
    if term:
        for section in term.sections.all():
            _, totals = reports.section_totals(section)
            for t in totals:
                rows.append({"section": section, "t": t})
        audit.record("report.last_attended", request.user, term=term.code)
        if request.GET.get("format") == "csv":
            lines = [
                [
                    "Term",
                    "Section ID",
                    "Course",
                    "Student ID",
                    "Last name",
                    "First name",
                    "Status",
                    "Dropped on",
                    "Last attended",
                    "Never attended",
                ]
            ]
            for r in rows:
                s, e = r["t"].enrollment.student, r["t"].enrollment
                lines.append(
                    [
                        term.code,
                        r["section"].external_id,
                        r["section"].label,
                        s.campus_id,
                        s.last_name,
                        s.first_name,
                        e.get_status_display(),
                        e.dropped_on or "",
                        r["t"].last_attended or "",
                        "yes" if r["t"].counted and not r["t"].last_attended else "",
                    ]
                )
            return _download(reports._csv(lines), f"last-attended-{term.code}-FERPA.csv")
    return render(request, "hicsum/last_attended.html", {"terms": Term.objects.all(), "term": term, "rows": rows})
