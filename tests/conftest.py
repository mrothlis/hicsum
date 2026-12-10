from datetime import date, time

import pytest
from django.contrib.auth import get_user_model

from attendance.models import Enrollment, Section, SectionStaff, Student, Term


@pytest.fixture
def term(db):
    return Term.objects.create(
        code="202708", name="Fall 2027", start_date=date(2027, 8, 16), end_date=date(2027, 12, 10)
    )


@pytest.fixture
def users(db):
    User = get_user_model()
    make = lambda name, **kw: User.objects.create_user(name, f"{name}@example.edu", "pw-123456!", **kw)  # noqa: E731
    return {
        "instructor": make("inst"),
        "ta": make("ta"),
        "other": make("other"),
        "admin": make("admin", is_staff=True),
        "student": make("stu"),
    }


@pytest.fixture
def section(term, users):
    s = Section.objects.create(
        term=term,
        external_id="12345",
        subject="BIOL",
        course_number="1107",
        section_number="01",
        meeting_days="MWF",
        start_time=time(9),
        checkin_enabled=True,
    )
    SectionStaff.objects.create(section=s, user=users["instructor"], role="instructor")
    SectionStaff.objects.create(section=s, user=users["ta"], role="ta", can_export=False)
    return s


@pytest.fixture
def students(section, users):
    out = []
    for i, (first, last) in enumerate([("Avery", "Abernathy"), ("Jordan", "Baptiste"), ("Riley", "Castillo")]):
        st = Student.objects.create(
            campus_id=f"90000000{i}",
            first_name=first,
            last_name=last,
            email=f"{first.lower()}@students.example.edu",
            lms_username=first.lower(),
        )
        Enrollment.objects.create(section=section, student=st)
        out.append(st)
    out[0].user = users["student"]
    out[0].save()
    return out


def client_for(client, user):
    client.force_login(user)
    return client
