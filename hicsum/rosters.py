"""Reading class rosters from CSV files.

Two kinds of file are accepted:

* One section's roster, uploaded by its instructor: a Brightspace (D2L)
  class list export, or any CSV with a student ID and names. Column names are
  matched loosely (see ALIASES), so most exports work without editing.
* Institution-wide files from the SIS, read by ``manage.py sync_rosters`` from
  ROSTER_CSV_DIR every night: terms.csv, sections.csv, enrollments.csv and
  staff.csv. See docs/rosters.md for their columns.

Nothing here ever deletes attendance marks. A student missing from a complete
roster is marked Dropped (with the date), and their past marks stay.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import Enrollment, Section, SectionStaff, Student, Term

MAX_ROWS = 5000

ALIASES = {
    "campus_id": [
        "campus_id",
        "student_id",
        "studentid",
        "orgdefinedid",
        "org_defined_id",
        "id",
        "banner_id",
        "sis_id",
        "student_number",
        "emplid",
    ],
    "first_name": ["first_name", "firstname", "first", "given_name"],
    "last_name": ["last_name", "lastname", "last", "surname", "family_name"],
    "preferred_name": ["preferred_name", "preferred_first_name", "chosen_name"],
    "name": ["name", "full_name", "student_name", "student"],
    "email": ["email", "email_address", "e_mail", "campus_email"],
    "advisor_email": ["advisor_email", "advisor_email_address", "advisor", "primary_advisor_email"],
    "lms_username": ["username", "user_name", "lms_username", "login"],
    "role": ["role", "course_role"],
    "section_id": ["section_id", "crn", "section"],
    "term_code": ["term_code", "term"],
}

STUDENT_ROLES = {"", "student", "learner", "students"}


def _key(header: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in header.strip().lower()).strip("_")


def _clean_id(value: str) -> str:
    # Brightspace exports write IDs as #12345 so spreadsheets keep leading zeros.
    return (value or "").strip().lstrip("#").strip()


def _email(value: str) -> str:
    value = (value or "").strip().lower()
    return value[:254] if "@" in value and " " not in value else ""


def decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def read_rows(text: str) -> tuple[list[dict], dict[str, str]]:
    """Rows as dicts with our own keys, and which file column fed each key."""
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], {}
    lookup = {_key(h): h for h in reader.fieldnames if h}
    mapping: dict[str, str] = {}
    for ours, names in ALIASES.items():
        for name in names:
            if name in lookup:
                mapping[ours] = lookup[name]
                break
    rows = []
    for i, raw in enumerate(reader):
        if i >= MAX_ROWS:
            break
        rows.append({ours: (raw.get(col) or "").strip() for ours, col in mapping.items()})
    return rows, mapping


@dataclass
class RosterRow:
    campus_id: str
    first_name: str = ""
    last_name: str = ""
    preferred_name: str = ""
    email: str = ""
    lms_username: str = ""
    advisor_email: str = ""

    @property
    def display_name(self) -> str:
        return f"{self.last_name}, {self.preferred_name or self.first_name}".strip(", ") or self.campus_id


@dataclass
class ParsedRoster:
    rows: list[RosterRow] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    skipped_non_students: int = 0
    columns: dict[str, str] = field(default_factory=dict)


def parse_roster(data: bytes) -> ParsedRoster:
    result = ParsedRoster()
    rows, mapping = read_rows(decode(data))
    result.columns = mapping
    if "campus_id" not in mapping:
        result.errors.append(
            "The file needs a student ID column, such as OrgDefinedId, Student ID or Campus ID. "
            f"In {settings.LMS_NAME}, export the class list with the Org Defined ID included."
        )
        return result
    seen = set()
    for number, row in enumerate(rows, start=2):
        if row.get("role", "").strip().lower() not in STUDENT_ROLES:
            result.skipped_non_students += 1
            continue
        campus_id = _clean_id(row.get("campus_id", ""))
        if not campus_id:
            result.errors.append(f"Row {number}: no student ID, so it was skipped.")
            continue
        if campus_id in seen:
            continue
        seen.add(campus_id)
        first, last = row.get("first_name", ""), row.get("last_name", "")
        if not (first or last) and row.get("name"):
            full = row["name"]
            if "," in full:
                last, _, first = (p.strip() for p in full.partition(","))
            else:
                first, _, last = full.partition(" ")
        result.rows.append(
            RosterRow(
                campus_id=campus_id[:50],
                first_name=first[:100],
                last_name=last[:100],
                preferred_name=row.get("preferred_name", "")[:100],
                email=row.get("email", "").lower()[:254] if "@" in row.get("email", "") else "",
                lms_username=_clean_id(row.get("lms_username", ""))[:150],
                advisor_email=_email(row.get("advisor_email", "")),
            )
        )
    if not result.rows and not result.errors:
        result.errors.append("No students were found in the file.")
    return result


@dataclass
class RosterChanges:
    added: list[str] = field(default_factory=list)
    returning: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    unchanged: int = 0

    @property
    def any(self) -> bool:
        return bool(self.added or self.returning or self.dropped)


def preview(section: Section, rows: list[RosterRow], complete: bool) -> RosterChanges:
    changes = RosterChanges()
    current = {e.student.campus_id: e for e in section.enrollments.select_related("student")}
    ids = set()
    for row in rows:
        ids.add(row.campus_id)
        enrollment = current.get(row.campus_id)
        if enrollment is None:
            changes.added.append(row.display_name)
        elif not enrollment.active:
            changes.returning.append(row.display_name)
        else:
            changes.unchanged += 1
    if complete:
        changes.dropped = [e.student.display_name for cid, e in current.items() if e.active and cid not in ids]
    return changes


def _upsert_student(row: RosterRow) -> Student:
    student, created = Student.objects.get_or_create(
        campus_id=row.campus_id,
        defaults={
            "first_name": row.first_name,
            "last_name": row.last_name,
            "preferred_name": row.preferred_name,
            "email": row.email,
            "lms_username": row.lms_username,
            "advisor_email": row.advisor_email,
        },
    )
    if not created:
        changed = []
        for attr in ("first_name", "last_name", "preferred_name", "email", "lms_username", "advisor_email"):
            value = getattr(row, attr)
            if value and value != getattr(student, attr):
                setattr(student, attr, value)
                changed.append(attr)
        if changed:
            student.save(update_fields=changed)
    return student


@transaction.atomic
def apply(section: Section, rows: list[RosterRow], complete: bool, today: date | None = None) -> RosterChanges:
    today = today or timezone.localdate()
    changes = preview(section, rows, complete)
    ids = set()
    for row in rows:
        ids.add(row.campus_id)
        student = _upsert_student(row)
        enrollment, created = Enrollment.objects.get_or_create(section=section, student=student)
        if not created and not enrollment.active:
            enrollment.status, enrollment.dropped_on = Enrollment.ACTIVE, None
            enrollment.save(update_fields=["status", "dropped_on"])
    if complete:
        section.enrollments.filter(status=Enrollment.ACTIVE).exclude(student__campus_id__in=ids).update(
            status=Enrollment.DROPPED, dropped_on=today
        )
    return changes


# --- Institution-wide files (manage.py sync_rosters) --------------------------------


def _parse_date(value: str) -> date | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return timezone.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{value!r} is not a date (use YYYY-MM-DD)")


def _parse_time(value: str):
    value = (value or "").strip().upper().replace(".", "")
    if not value:
        return None
    for fmt in ("%H:%M", "%H%M", "%I:%M %p", "%I:%M%p"):
        try:
            return timezone.datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"{value!r} is not a time (use HH:MM)")


def _dict_rows(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    return [{_key(k): (v or "").strip() for k, v in row.items() if k} for row in reader]


@dataclass
class SyncResult:
    terms: int = 0
    sections: int = 0
    enrollments_added: int = 0
    enrollments_dropped: int = 0
    staff: int = 0
    errors: list[str] = field(default_factory=list)


@transaction.atomic
def sync_files(files: dict[str, str], today: date | None = None) -> SyncResult:
    """Apply terms.csv, sections.csv, enrollments.csv and staff.csv (any may be missing).

    enrollments.csv is treated as complete for every section it mentions: a
    student no longer listed for such a section is marked Dropped.
    """
    today = today or timezone.localdate()
    out = SyncResult()
    for row in _dict_rows(files.get("terms.csv", "")):
        try:
            Term.objects.update_or_create(
                code=row["term_code"],
                defaults={
                    "name": row.get("term_name") or row["term_code"],
                    "start_date": _parse_date(row["start_date"]),
                    "end_date": _parse_date(row["end_date"]),
                },
            )
            out.terms += 1
        except (KeyError, ValueError) as exc:
            out.errors.append(f"terms.csv: {exc}")
    terms = {t.code: t for t in Term.objects.all()}
    for row in _dict_rows(files.get("sections.csv", "")):
        term = terms.get(row.get("term_code", ""))
        if term is None or not row.get("section_id"):
            out.errors.append(f"sections.csv: unknown term or missing section_id in {row}")
            continue
        try:
            Section.objects.update_or_create(
                term=term,
                external_id=row["section_id"],
                defaults={
                    "subject": row.get("subject", ""),
                    "course_number": row.get("course_number", ""),
                    "section_number": row.get("section_number", ""),
                    "title": row.get("title", ""),
                    "meeting_days": "".join(c for c in row.get("meeting_days", "").upper() if c in "MTWRFSU"),
                    "start_time": _parse_time(row.get("start_time", "")),
                    "end_time": _parse_time(row.get("end_time", "")),
                    "start_date": _parse_date(row.get("start_date", "")),
                    "end_date": _parse_date(row.get("end_date", "")),
                },
            )
            out.sections += 1
        except ValueError as exc:
            out.errors.append(f"sections.csv, section {row['section_id']}: {exc}")
    sections = {(s.term.code, s.external_id): s for s in Section.objects.select_related("term")}
    listed: dict[int, set[str]] = {}
    for row in _dict_rows(files.get("enrollments.csv", "")):
        section = sections.get((row.get("term_code", ""), row.get("section_id", "")))
        campus_id = _clean_id(row.get("student_id", "") or row.get("campus_id", ""))
        if section is None or not campus_id:
            out.errors.append(f"enrollments.csv: unknown section or missing student_id in {row}")
            continue
        student = _upsert_student(
            RosterRow(
                campus_id=campus_id,
                first_name=row.get("first_name", ""),
                last_name=row.get("last_name", ""),
                preferred_name=row.get("preferred_name", ""),
                email=row.get("email", "").lower() if "@" in row.get("email", "") else "",
                lms_username=_clean_id(row.get("lms_username", "") or row.get("username", "")),
                advisor_email=_email(row.get("advisor_email", "")),
            )
        )
        listed.setdefault(section.pk, set()).add(campus_id)
        enrollment, created = Enrollment.objects.get_or_create(section=section, student=student)
        if created or not enrollment.active:
            if not created:
                enrollment.status, enrollment.dropped_on = Enrollment.ACTIVE, None
                enrollment.save(update_fields=["status", "dropped_on"])
            out.enrollments_added += 1
    for section_id, ids in listed.items():
        out.enrollments_dropped += (
            Enrollment.objects.filter(section_id=section_id, status=Enrollment.ACTIVE)
            .exclude(student__campus_id__in=ids)
            .update(status=Enrollment.DROPPED, dropped_on=today)
        )
    User = get_user_model()
    for row in _dict_rows(files.get("staff.csv", "")):
        section = sections.get((row.get("term_code", ""), row.get("section_id", "")))
        email = row.get("email", "").lower()
        username = row.get("username", "")
        if section is None or not (email or username):
            out.errors.append(f"staff.csv: unknown section or missing email in {row}")
            continue
        user = None
        if username:
            user = User.objects.filter(username__iexact=username).first()
        if user is None and email:
            user = User.objects.filter(email__iexact=email).order_by("id").first()
        if user is None:
            user = User(
                username=(username or email)[:150],
                email=email,
                first_name=row.get("first_name", ""),
                last_name=row.get("last_name", ""),
            )
            user.set_unusable_password()
            user.save()
        role = (
            SectionStaff.TA if row.get("role", "").lower() in {"ta", "teaching assistant"} else SectionStaff.INSTRUCTOR
        )
        SectionStaff.objects.get_or_create(
            section=section, user=user, defaults={"role": role, "can_export": role == SectionStaff.INSTRUCTOR}
        )
        out.staff += 1
    return out
