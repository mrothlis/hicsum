"""Attendance totals, scores and exports.

Only meetings where attendance was taken (saved, or check-in used) and that
weren't cancelled count. A counted meeting with no mark for an enrolled
student counts as Absent. Excused meetings are left out of that student's
total, so they neither help nor hurt the score. A check-in still waiting for
the instructor to confirm it counts as Absent until it is confirmed.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.conf import settings

from .models import Enrollment, Mark, Meeting, Section


@dataclass
class StudentTotals:
    enrollment: Enrollment
    present: int = 0
    late: int = 0
    absent: int = 0
    excused: int = 0
    last_attended: date | None = None
    absence_streak: int = 0
    marks: dict[int, Mark] = field(default_factory=dict)

    @property
    def counted(self) -> int:
        return self.present + self.late + self.absent

    def points(self, late_credit: Decimal) -> Decimal:
        return Decimal(self.present) + Decimal(self.late) * late_credit

    def percent(self, late_credit: Decimal) -> Decimal | None:
        if not self.counted:
            return None
        return (self.points(late_credit) / Decimal(self.counted) * 100).quantize(Decimal("0.1"))


def counted_meetings(section: Section) -> list[Meeting]:
    return list(section.meetings.filter(taken=True, cancelled=False).order_by("date", "id"))


def section_totals(section: Section, include_dropped: bool = True) -> tuple[list[Meeting], list[StudentTotals]]:
    meetings = counted_meetings(section)
    enrollments = section.enrollments.select_related("student")
    if not include_dropped:
        enrollments = enrollments.filter(status=Enrollment.ACTIVE)
    marks: dict[tuple[int, int], Mark] = {
        (m.enrollment_id, m.meeting_id): m for m in Mark.objects.filter(meeting__in=meetings)
    }
    out = []
    for enrollment in enrollments:
        totals = StudentTotals(enrollment)
        streak = 0
        for meeting in meetings:
            if enrollment.dropped_on and meeting.date > enrollment.dropped_on:
                continue
            mark = marks.get((enrollment.pk, meeting.pk))
            status = mark.counted_status if mark else Mark.ABSENT
            if mark:
                totals.marks[meeting.pk] = mark
            if status == Mark.PRESENT:
                totals.present += 1
            elif status == Mark.LATE:
                totals.late += 1
            elif status == Mark.EXCUSED:
                totals.excused += 1
            else:
                totals.absent += 1
            if status in (Mark.PRESENT, Mark.LATE):
                totals.last_attended = meeting.date
                streak = 0
            elif status == Mark.ABSENT:
                streak += 1
        totals.absence_streak = streak
        out.append(totals)
    return meetings, out


def streak_alerts(totals: list[StudentTotals]) -> list[StudentTotals]:
    limit = settings.ABSENCE_STREAK_ALERT
    if not limit:
        return []
    return [t for t in totals if t.enrollment.active and t.absence_streak >= limit]


def _csv(rows: list[list]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerows(rows)
    return buffer.getvalue()


def full_csv(section: Section) -> str:
    meetings, totals = section_totals(section)
    header = ["Student ID", "Last name", "First name", "Status"] + [m.date.isoformat() for m in meetings]
    header += ["Present", "Late", "Absent", "Excused", "Percent", "Last attended"]
    rows = [header]
    for t in totals:
        s = t.enrollment.student
        row = [s.campus_id, s.last_name, s.preferred_name or s.first_name, t.enrollment.get_status_display()]
        for meeting in meetings:
            if t.enrollment.dropped_on and meeting.date > t.enrollment.dropped_on:
                row.append("")
            else:
                mark = t.marks.get(meeting.pk)
                row.append(mark.counted_status if mark else Mark.ABSENT)
        pct = t.percent(section.late_credit)
        row += [t.present, t.late, t.absent, t.excused, "" if pct is None else pct, t.last_attended or ""]
        rows.append(row)
    return _csv(rows)


SCORE_PERCENT, SCORE_POINTS = "percent", "points"


def d2l_grade_csv(section: Section, score: str = SCORE_PERCENT, identifier: str = "OrgDefinedId") -> str:
    """A file for Brightspace's Grades, Import.

    Brightspace's format: an identifier column (OrgDefinedId or Username), one
    column named "<grade item> Points Grade", and a last column named
    "End-of-Line Indicator" holding # on every row. The grade item must already
    exist in the gradebook with exactly that name, and its maximum points must
    suit the score (100 for a percentage, or the number of meetings for points).
    """
    _, totals = section_totals(section, include_dropped=False)
    column = f"{section.grade_item_name} Points Grade"
    rows = [[identifier, column, "End-of-Line Indicator"]]
    for t in totals:
        student = t.enrollment.student
        ident = student.campus_id if identifier == "OrgDefinedId" else student.lms_username
        if not ident:
            continue
        if score == SCORE_POINTS:
            value = t.points(section.late_credit).normalize()
        else:
            pct = t.percent(section.late_credit)
            value = "" if pct is None else pct
        # Brightspace writes identifiers as #value in its own exports, so spreadsheets
        # keep leading zeros. Not yet confirmed against a live CougarVIEW import:
        # see docs/lms.md, "Check the gradebook file in a test course".
        rows.append([f"#{ident}", value, "#"])
    return _csv(rows)
