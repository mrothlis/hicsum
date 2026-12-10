from datetime import date

import pytest

from hicsum import rosters
from hicsum.models import Enrollment, Mark, Meeting, Section, SectionStaff, Student
from tests.conftest import client_for

D2L_EXPORT = (
    "OrgDefinedId,Username,Last Name,First Name,Email,Role\r\n"
    "#900000000,avery,Abernathy,Avery,avery@students.example.edu,Student\r\n"
    "#900000009,newkid,Nguyen,Kai,kai@students.example.edu,Student\r\n"
    "#100,prof,Rivers,Dana,dana@example.edu,Instructor\r\n"
).encode("utf-8-sig")


def test_parse_brightspace_export():
    parsed = rosters.parse_roster(D2L_EXPORT)
    assert [r.campus_id for r in parsed.rows] == ["900000000", "900000009"]
    assert parsed.skipped_non_students == 1
    assert parsed.rows[1].lms_username == "newkid"


def test_parse_full_name_and_cp1252():
    parsed = rosters.parse_roster('Student ID,Name\n1,"Muñoz, José"\n'.encode("cp1252"))
    assert parsed.rows[0].last_name == "Muñoz" and parsed.rows[0].first_name == "José"


@pytest.mark.django_db
def test_advisor_email_column(section):
    parsed = rosters.parse_roster(b"Student ID,Name,Advisor Email\n7,A B,Adviser@Example.edu\n8,C D,not an email\n")
    assert [r.advisor_email for r in parsed.rows] == ["adviser@example.edu", ""]
    rosters.apply(section, parsed.rows, complete=True)
    assert Student.objects.get(campus_id="7").advisor_email == "adviser@example.edu"


def test_parse_without_id_column():
    parsed = rosters.parse_roster(b"Name,Email\nA B,a@b.edu\n")
    assert not parsed.rows and "student ID" in parsed.errors[0]


@pytest.mark.django_db
def test_upload_preview_then_confirm_keeps_past_marks(client, section, users, students):
    m = Meeting.objects.create(section=section, date=date(2027, 8, 16), taken=True)
    dropped = students[2]
    Mark.objects.create(meeting=m, enrollment=dropped.enrollments.get(), status="P")
    c = client_for(client, users["instructor"])
    from django.core.files.uploadedfile import SimpleUploadedFile

    r = c.post(
        f"/sections/{section.pk}/roster/upload/",
        {"file": SimpleUploadedFile("roster.csv", D2L_EXPORT), "complete": "on"},
    )
    assert r.status_code == 200
    html = r.content.decode()
    assert "Nguyen, Kai" in html and "Castillo, Riley" in html  # added, dropped
    assert not Student.objects.filter(campus_id="900000009").exists()  # nothing saved yet
    c.post(f"/sections/{section.pk}/roster/confirm/")
    assert Enrollment.objects.get(section=section, student__campus_id="900000009").active
    e = dropped.enrollments.get()
    assert e.status == "dropped" and e.dropped_on
    assert Mark.objects.filter(enrollment=e).count() == 1


@pytest.mark.django_db
def test_partial_file_drops_nobody(section, students):
    rows = rosters.parse_roster(D2L_EXPORT).rows
    changes = rosters.apply(section, rows, complete=False)
    assert not changes.dropped
    assert section.enrollments.filter(status="active").count() == 4


@pytest.mark.django_db
def test_sync_files_creates_everything(users):
    files = {
        "terms.csv": "term_code,term_name,start_date,end_date\n202702,Spring 2027,2027-01-11,2027-05-07\n",
        "sections.csv": "term_code,section_id,subject,course_number,section_number,title,meeting_days,start_time,end_time\n"
        "202702,20001,MATH,1111,01,College Algebra,TR,9:30 AM,10:45 AM\n",
        "enrollments.csv": "term_code,section_id,student_id,first_name,last_name,email\n"
        "202702,20001,111,Ana,Lopez,ana@students.example.edu\n"
        "202702,20001,222,Ben,Ode,ben@students.example.edu\n",
        "staff.csv": "term_code,section_id,email,role\n202702,20001,inst@example.edu,instructor\n"
        "202702,20001,newta@example.edu,ta\n",
    }
    result = rosters.sync_files(files)
    assert not result.errors
    section = Section.objects.get(external_id="20001")
    assert section.meeting_days == "TR" and section.start_time.hour == 9
    assert section.enrollments.count() == 2
    assert SectionStaff.objects.get(section=section, user=users["instructor"]).role == "instructor"
    assert not SectionStaff.objects.get(section=section, user__email="newta@example.edu").can_export
    # The next night Ben is gone: dropped, not deleted.
    files["enrollments.csv"] = "term_code,section_id,student_id,first_name,last_name\n202702,20001,111,Ana,Lopez\n"
    result = rosters.sync_files(files)
    assert result.enrollments_dropped == 1
    assert section.enrollments.get(student__campus_id="222").status == "dropped"
