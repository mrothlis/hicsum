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

from . import audit, checkin, reports, rosters
from .access import is_admin, section_for, staff_sections
from .forms import AddMeetingForm, CheckinForm, GradeExportForm, RosterUploadForm, SectionSettingsForm
from .models import CheckinAttempt, Enrollment, Mark, Meeting, Section, Student, Term

STATUS_CHOICES = Mark.STATUSES


def _student_for(user) -> Student | None:
    return getattr(user, "student", None) if user.is_authenticated else None


def _meeting_access(request, pk: int, **kwargs):
    meeting = get_object_or_404(Meeting.objects.select_related("section__term"), pk=pk)
    access = section_for(request, meeting.section_id, **kwargs)
    return meeting, access


def _checkin_url(request) -> str:
    base = settings.SITE_URL or request.build_absolute_uri("/").rstrip("/")
    return base + reverse("attendance:checkin")


# --- Home ---------------------------------------------------------------------


@login_required
def home(request):
    sections = list(staff_sections(request.user))
    student = _student_for(request.user)
    if not sections and student is not None and not is_admin(request.user):
        return redirect("attendance:my_attendance")
    today = timezone.localdate()
    term_filter = request.GET.get("term", "")
    if is_admin(request.user) and term_filter:
        # Administrators can list any term's sections; opening one is logged.
        sections = list(Section.objects.select_related("term").filter(term__code=term_filter))
    current = [s for s in sections if s.first_day - timedelta(days=14) <= today <= s.last_day + timedelta(days=14)]
    other = [s for s in sections if s not in current]
    return render(
        request,
        "attendance/home.html",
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
    meetings = list(section.meetings.annotate(marked=Count("marks")).order_by("date", "id"))
    past = [m for m in meetings if m.date <= today]
    upcoming = [m for m in meetings if m.date > today][:5]
    _, totals = reports.section_totals(section, include_dropped=False)
    return render(
        request,
        "attendance/section.html",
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
        return redirect("attendance:section", pk=section.pk)
    return render(request, "attendance/section_settings.html", {"access": access, "section": section, "form": form})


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
    return redirect("attendance:section", pk=section.pk)


@login_required
@require_POST
def add_meeting(request, pk: int):
    access = section_for(request, pk)
    form = AddMeetingForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a date for the new class meeting.")
        return redirect("attendance:section", pk=pk)
    meeting = Meeting.objects.create(section=access.section, date=form.cleaned_data["date"])
    audit.record("meeting.added", request.user, access.section, date=meeting.date)
    return redirect("attendance:meeting", pk=meeting.pk)


@login_required
@require_POST
def take_today(request, pk: int):
    access = section_for(request, pk)
    today = timezone.localdate()
    meeting = access.section.meetings.filter(date=today, cancelled=False).first()
    if meeting is None:
        meeting = Meeting.objects.create(section=access.section, date=today)
        audit.record("meeting.added", request.user, access.section, date=today)
    return redirect("attendance:meeting", pk=meeting.pk)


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
            return redirect("attendance:meeting", pk=meeting.pk)
        if action == "delete" and not meeting.marks.exists():
            section_pk = meeting.section_id
            audit.record("meeting.deleted", request.user, meeting.section, date=meeting.date)
            meeting.delete()
            messages.success(request, "Class meeting removed.")
            return redirect("attendance:section", pk=section_pk)
        changed = _save_grid(request, meeting)
        messages.success(request, f"Attendance saved for {meeting.date:%A, %B} {meeting.date.day}.")
        audit.record("marks.saved", request.user, meeting.section, date=meeting.date, changed=changed)
        return redirect("attendance:meeting", pk=meeting.pk)
    rows = _grid_rows(meeting)
    counts = {code: sum(1 for r in rows if r["status"] == code) for code, _ in STATUS_CHOICES}
    return render(
        request,
        "attendance/meeting.html",
        {
            "meeting": meeting,
            "section": meeting.section,
            "access": access,
            "rows": rows,
            "statuses": STATUS_CHOICES,
            "counts": counts,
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
    return JsonResponse({"ok": True, "status": mark.status})


@login_required
@require_GET
def meeting_marks(request, pk: int):
    """Current marks, polled by the attendance grid while check-in is open."""
    meeting, _ = _meeting_access(request, pk)
    marks = {
        str(m.enrollment_id): {"status": m.status, "checkin": m.source == Mark.CHECKIN} for m in meeting.marks.all()
    }
    return JsonResponse({"marks": marks, "checkin_open": meeting.checkin_is_open()})


# --- Check-in: instructor side -------------------------------------------------------------


@login_required
@require_POST
def checkin_start(request, pk: int):
    meeting, access = _meeting_access(request, pk)
    if not meeting.section.checkin_enabled:
        messages.error(request, "Turn on student check-in in the section's settings first.")
        return redirect("attendance:meeting", pk=meeting.pk)
    if meeting.cancelled:
        raise PermissionDenied("This class meeting is cancelled.")
    meeting.open_checkin()
    audit.record("checkin.opened", request.user, meeting.section, date=meeting.date)
    return redirect("attendance:projector", pk=meeting.pk)


@login_required
@require_POST
def checkin_stop(request, pk: int):
    meeting, access = _meeting_access(request, pk)
    meeting.close_checkin()
    audit.record(
        "checkin.closed",
        request.user,
        meeting.section,
        date=meeting.date,
        checked_in=meeting.marks.filter(source=Mark.CHECKIN).count(),
    )
    messages.success(request, "Check-in closed. Students who didn't check in show as Absent until you save.")
    return redirect("attendance:meeting", pk=meeting.pk)


@login_required
def projector(request, pk: int):
    meeting, _ = _meeting_access(request, pk)
    return render(
        request,
        "attendance/projector.html",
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


@login_required
def student_checkin(request):
    student = _student_for(request.user)
    if student is None:
        return render(request, "attendance/checkin_not_student.html", status=403)
    form = CheckinForm(request.POST or None, initial={"code": request.GET.get("code", "")[:12]})
    result = None
    if request.method == "POST" and form.is_valid():
        result = _try_checkin(request, student, form.cleaned_data["code"])
        if result["ok"]:
            return render(request, "attendance/checkin_done.html", result)
        form.add_error("code", result["message"])
    return render(request, "attendance/checkin.html", {"form": form, "student": student})


def _try_checkin(request, student: Student, code: str) -> dict:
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
            return _record_checkin(request, meeting, enrollment)
    for meeting, _ in candidates:
        CheckinAttempt.objects.filter(meeting=meeting, student=student).update(failures=F("failures") + 1)
    return {
        "ok": False,
        "message": "That code didn't match. Check the screen and try again; it changes every "
        f"{settings.CHECKIN_CODE_SECONDS} seconds.",
    }


def _record_checkin(request, meeting: Meeting, enrollment: Enrollment) -> dict:
    now = timezone.now()
    section = meeting.section
    late = bool(
        section.late_after_minutes is not None
        and now > meeting.checkin_opened_at + timedelta(minutes=section.late_after_minutes)
    )
    status = Mark.LATE if late else Mark.PRESENT
    try:
        with transaction.atomic():
            mark, created = Mark.objects.get_or_create(
                meeting=meeting,
                enrollment=enrollment,
                defaults={"status": status, "source": Mark.CHECKIN, "checked_in_at": now, "updated_by": request.user},
            )
    except IntegrityError:
        mark, created = Mark.objects.get(meeting=meeting, enrollment=enrollment), False
    replaced = False
    if not created and mark.status == Mark.ABSENT and mark.updated_at < meeting.checkin_opened_at:
        # An Absent saved before check-in opened (the grid's defaults) gives way to
        # the check-in. One the instructor set while check-in was open stays.
        mark.status, mark.source, mark.checked_in_at, mark.updated_by = status, Mark.CHECKIN, now, request.user
        mark.save()
        replaced = True
    if created or replaced:
        audit.record("checkin.student", request.user, section, date=meeting.date, status=mark.status)
    return {
        "ok": True,
        "already": not (created or replaced),
        "by_instructor": mark.source != Mark.CHECKIN,
        "section": section,
        "meeting": meeting,
        "status": mark.get_status_display(),
        "time": mark.checked_in_at or now,
    }


# --- Students: their own record ------------------------------------------------------------


@login_required
def my_attendance(request):
    student = _student_for(request.user)
    if student is None:
        return redirect("attendance:home")
    items = []
    for enrollment in student.enrollments.select_related("section__term").order_by("-section__term__start_date"):
        meetings, totals = reports.section_totals(enrollment.section)
        mine = next(t for t in totals if t.enrollment.pk == enrollment.pk)
        rows = []
        for m in meetings:
            if enrollment.dropped_on and m.date > enrollment.dropped_on:
                continue
            mark = mine.marks.get(m.pk)
            rows.append({"meeting": m, "status": mark.get_status_display() if mark else "Absent"})
        items.append(
            {
                "enrollment": enrollment,
                "totals": mine,
                "rows": rows,
                "percent": mine.percent(enrollment.section.late_credit),
            }
        )
    return render(request, "attendance/my_attendance.html", {"student": student, "items": items})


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
        return redirect("attendance:roster", pk=section.pk)
    return render(
        request,
        "attendance/roster.html",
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
            "attendance/roster.html",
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
        return redirect("attendance:roster", pk=section.pk)
    request.session[SESSION_KEY] = {
        "section": section.pk,
        "complete": complete,
        "rows": [r.__dict__ for r in parsed.rows],
    }
    changes = rosters.preview(section, parsed.rows, complete)
    return render(
        request,
        "attendance/roster_preview.html",
        {"access": access, "section": section, "changes": changes, "parsed": parsed, "complete": complete},
    )


@login_required
@require_POST
def roster_confirm(request, pk: int):
    access = section_for(request, pk)
    data = request.session.pop(SESSION_KEY, None)
    if not data or data.get("section") != access.section.pk:
        messages.error(request, "That upload has expired. Please upload the file again.")
        return redirect("attendance:roster", pk=pk)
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
    return redirect("attendance:roster", pk=pk)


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
                cells.append(mark.status if mark else Mark.ABSENT)
        rows.append({"t": t, "cells": cells, "percent": t.percent(section.late_credit)})
    return render(
        request,
        "attendance/report.html",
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
        return redirect("attendance:report", pk=pk)
    score, identifier = form.cleaned_data["score"], form.cleaned_data["identifier"]
    audit.record("export.grades", request.user, access.section, score=score, identifier=identifier)
    content = reports.d2l_grade_csv(access.section, score, identifier)
    return _download(content, f"grades-{_file_stem(access.section)}-FERPA.csv")


# --- Administrators ---------------------------------------------------------------------------


@user_passes_test(is_admin)
def last_attended(request):
    if not settings.LAST_ATTENDED_REPORT:
        raise Http404("This report is turned off (LAST_ATTENDED_REPORT).")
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
    return render(request, "attendance/last_attended.html", {"terms": Term.objects.all(), "term": term, "rows": rows})
