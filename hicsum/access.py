"""Who may see which section.

Attendance is a confidential student record, so a person sees only the sections
they teach or were added to. Administrators (staff accounts) can see every
section, and each time they open one that isn't theirs it is logged.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from . import audit
from .models import Section, SectionStaff


@dataclass
class SectionAccess:
    section: Section
    role: str  # "instructor", "ta" or "admin"
    can_export: bool

    @property
    def can_edit_settings(self) -> bool:
        return self.role in ("instructor", "admin")


def is_admin(user) -> bool:
    return user.is_authenticated and user.is_active and user.is_staff


def staff_sections(user):
    return (
        Section.objects.filter(staff__user=user)
        .select_related("term")
        .order_by("-term__start_date", "subject", "course_number", "section_number")
        .distinct()
    )


def section_for(request, pk: int, *, export: bool = False, settings_change: bool = False) -> SectionAccess:
    section = get_object_or_404(Section.objects.select_related("term"), pk=pk)
    role = SectionStaff.objects.filter(section=section, user=request.user).first()
    if role is not None:
        access = SectionAccess(section, role.role, role.can_export)
    elif is_admin(request.user):
        access = SectionAccess(section, "admin", True)
        if request.method == "GET":
            audit.record("admin.section_viewed", request.user, section, path=request.path)
    else:
        raise PermissionDenied("You don't teach this section.")
    if export and not access.can_export:
        raise PermissionDenied("Your role in this section doesn't include downloads.")
    if settings_change and not access.can_edit_settings:
        raise PermissionDenied("Only the section's instructors can change its settings.")
    return access
