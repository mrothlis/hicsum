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

from .models import Enrollment, Mark, Meeting, Section, Term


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
        # keep leading zeros. Not yet confirmed against a live Brightspace import:
        # see docs/lms-lti.md, "Check the gradebook file in a test course".
        rows.append([f"#{ident}", value, "#"])
    return _csv(rows)


# --- Term-wide reports for administrators --------------------------------------------------
#
# Faculty use is voluntary, so a student's courses split in two: courses whose
# instructor uses Hicsum, where absence means absence, and courses that don't,
# where Hicsum knows nothing. A section counts as using Hicsum once attendance
# has been taken at least once this term (see in_use). Reports never show a
# course that isn't using Hicsum as missed or "never attended".
#
# Hicsum only knows the sections and enrollments it has been given, usually by
# the instructors who use it. A student's other courses are not tracked, and
# the reports say so. If a full enrollment file ever exists, the nightly
# roster files can load it (docs/rosters.md).


def in_use(counted_meeting_count: int) -> bool:
    return counted_meeting_count > 0


@dataclass
class CourseLine:
    section: Section
    in_use: bool
    totals: StudentTotals

    @property
    def enrollment(self) -> Enrollment:
        return self.totals.enrollment

    @property
    def last_attended(self) -> date | None:
        return self.totals.last_attended if self.in_use else None

    @property
    def never_attended(self) -> bool:
        return bool(self.in_use and self.totals.counted and not self.totals.last_attended)


@dataclass
class StudentLine:
    student: object
    courses: list[CourseLine] = field(default_factory=list)

    @property
    def tracked(self) -> list[CourseLine]:
        return [c for c in self.courses if c.in_use]

    @property
    def untracked(self) -> list[CourseLine]:
        return [c for c in self.courses if not c.in_use]

    @property
    def last_attended(self) -> date | None:
        dates = [c.last_attended for c in self.tracked if c.last_attended]
        return max(dates) if dates else None


@dataclass
class TermReport:
    term: Term
    sections: list[tuple[Section, int]]  # (section, counted meetings)
    rows: list[CourseLine]  # one per enrollment
    students: list[StudentLine]

    @property
    def sections_in_use(self) -> list[Section]:
        return [s for s, n in self.sections if in_use(n)]

    @property
    def sections_not_in_use(self) -> list[Section]:
        return [s for s, n in self.sections if not in_use(n)]


def term_report(term: Term) -> TermReport:
    sections, rows = [], []
    by_student: dict[int, StudentLine] = {}
    for section in term.sections.all():
        meetings, totals = section_totals(section)
        used = in_use(len(meetings))
        sections.append((section, len(meetings)))
        for t in totals:
            line = CourseLine(section, used, t)
            rows.append(line)
            student = t.enrollment.student
            by_student.setdefault(student.pk, StudentLine(student)).courses.append(line)
    rows.sort(key=lambda c: (c.section.label, c.section.external_id))
    students = sorted(by_student.values(), key=lambda s: (s.student.last_name, s.student.first_name, s.student.pk))
    return TermReport(term, sections, rows, students)


NOT_IN_USE = "Not using Hicsum"
OTHER_COURSES = "Not tracked: Hicsum only knows courses whose instructors use it"


def term_course_csv(report: TermReport) -> str:
    header = [
        "Term",
        "Section ID",
        "Course",
        "Course uses Hicsum",
        "Student ID",
        "Last name",
        "First name",
        "Enrollment",
        "Dropped on",
        "Last attended",
        "Never attended",
    ]
    out = [header]
    for c in report.rows:
        e = c.enrollment
        s = e.student
        out.append(
            [
                report.term.code,
                c.section.external_id,
                c.section.label,
                "yes" if c.in_use else "no",
                s.campus_id,
                s.last_name,
                s.first_name,
                e.get_status_display(),
                e.dropped_on or "",
                (c.last_attended or "") if c.in_use else NOT_IN_USE,
                ("yes" if c.never_attended else "") if c.in_use else NOT_IN_USE,
            ]
        )
    return _csv(out)


def term_student_csv(report: TermReport) -> str:
    header = [
        "Term",
        "Student ID",
        "Last name",
        "First name",
        "Courses using Hicsum",
        "Last attended (any course using Hicsum)",
        "Courses using Hicsum, never attended",
        "Courses in Hicsum not using it",
        "Other courses",
    ]
    out = [header]
    for line in report.students:
        s = line.student
        out.append(
            [
                report.term.code,
                s.campus_id,
                s.last_name,
                s.first_name,
                "; ".join(f"{c.section.label} ({c.last_attended or 'never'})" for c in line.tracked),
                line.last_attended or "",
                "; ".join(c.section.label for c in line.tracked if c.never_attended),
                "; ".join(c.section.label for c in line.untracked),
                OTHER_COURSES,
            ]
        )
    return _csv(out)
