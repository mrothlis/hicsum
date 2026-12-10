import random
import secrets
from datetime import time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from hicsum.models import Enrollment, Mark, Meeting, Section, SectionStaff, Student, Term

FIRST = [
    "Avery",
    "Jordan",
    "Riley",
    "Morgan",
    "Casey",
    "Quinn",
    "Rowan",
    "Sage",
    "Emerson",
    "Hayden",
    "Kai",
    "Logan",
    "Parker",
    "Reese",
    "Skyler",
    "Taylor",
    "Amari",
    "Dakota",
    "Ellis",
    "Finley",
    "Harper",
    "Jules",
    "Lennox",
    "Marlow",
    "Noor",
    "Oakley",
    "Peyton",
    "River",
    "Shiloh",
    "Toby",
]
LAST = [
    "Abernathy",
    "Baptiste",
    "Castillo",
    "Delacroix",
    "Eriksen",
    "Fairweather",
    "Goldberg",
    "Haddad",
    "Ishikawa",
    "Jovanovic",
    "Kowalczyk",
    "Lindqvist",
    "Mbeki",
    "Nakamura",
    "Okafor",
    "Petrov",
    "Quintero",
    "Rahman",
    "Silva",
    "Tanaka",
    "Underwood",
    "Varga",
    "Whitfield",
    "Xu",
    "Yilmaz",
    "Zielinski",
    "Brennan",
    "Coleman",
    "Duarte",
    "Esposito",
]


class Command(BaseCommand):
    help = "Load a fictional term, two sections, students and some attendance, for trying the site out."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Password for the demo accounts. Default: a random one, printed.")
        parser.add_argument("--yes", action="store_true", help="Allow loading when DJANGO_DEBUG is off.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["yes"]:
            raise CommandError("This adds fictional people. On a real site, add --yes only for a trial copy.")
        rng = random.Random(42)  # noqa: S311 - fictional data, not security
        password = options.get("password") or secrets.token_urlsafe(9)
        today = timezone.localdate()
        term, _ = Term.objects.update_or_create(
            code="DEMO",
            defaults={
                "name": "Demo term",
                "start_date": today - timedelta(days=35),
                "end_date": today + timedelta(days=70),
            },
        )
        User = get_user_model()

        def account(username, first, last, staff=False):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": f"{username}@example.edu",
                    "is_staff": staff,
                },
            )
            user.set_password(password)
            user.save()
            return user

        instructor = account("demo.instructor", "Dana", "Rivers")
        ta = account("demo.ta", "Sam", "Okoro")
        admin = account("demo.admin", "Alex", "Admin", staff=True)
        admin.is_superuser = True
        admin.save()
        names = list(zip(FIRST, LAST, strict=True))
        students = []
        for i, (first, last) in enumerate(names, start=1):
            s, _ = Student.objects.update_or_create(
                campus_id=f"900{i:06d}",
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": f"{first.lower()}.{last.lower()}@students.example.edu",
                    "lms_username": f"{first.lower()}{last.lower()[:3]}",
                    "advisor_email": f"advisor{i % 3 + 1}@example.edu",
                },
            )
            students.append(s)
        student_user = account("demo.student", students[0].first_name, students[0].last_name)
        students[0].user = student_user
        students[0].save(update_fields=["user"])

        specs = [
            ("10001", "BIOL", "1107", "01", "Principles of Biology I", "MWF", time(9, 0), time(9, 50), True),
            ("10002", "HIST", "2111", "03", "United States History I", "TR", time(11, 0), time(12, 15), False),
        ]
        for ext, subj, num, sec, title, days, start, end, checkin in specs:
            section, _ = Section.objects.update_or_create(
                term=term,
                external_id=ext,
                defaults={
                    "subject": subj,
                    "course_number": num,
                    "section_number": sec,
                    "title": title,
                    "meeting_days": days,
                    "start_time": start,
                    "end_time": end,
                    "checkin_enabled": checkin,
                    "late_after_minutes": 10 if checkin else None,
                },
            )
            SectionStaff.objects.get_or_create(section=section, user=instructor, defaults={"role": "instructor"})
            if checkin:
                SectionStaff.objects.get_or_create(
                    section=section, user=ta, defaults={"role": "ta", "can_export": False}
                )
            group = students[:24] if checkin else students[6:]
            for s in group:
                Enrollment.objects.get_or_create(section=section, student=s)
            last = section.enrollments.order_by("-student__campus_id").first()
            last.status, last.dropped_on = Enrollment.DROPPED, today - timedelta(days=10)
            last.save()
            for d in section.scheduled_dates():
                Meeting.objects.get_or_create(section=section, date=d)
            for meeting in section.meetings.filter(date__lt=today):
                meeting.taken = True
                meeting.save(update_fields=["taken"])
                for e in section.enrollments.all():
                    if e.dropped_on and meeting.date > e.dropped_on:
                        continue
                    roll = rng.random()
                    status = "P" if roll < 0.82 else "A" if roll < 0.92 else "L" if roll < 0.97 else "E"
                    Mark.objects.get_or_create(
                        meeting=meeting, enrollment=e, defaults={"status": status, "updated_by": instructor}
                    )
        # A course whose instructor doesn't use Hicsum (use is voluntary): on the
        # roster, but attendance never taken, so reports show it as not using Hicsum.
        other_instructor = account("demo.colleague", "Sam", "Okonkwo")
        section, _ = Section.objects.update_or_create(
            term=term,
            external_id="10003",
            defaults={"subject": "MATH", "course_number": "1111", "section_number": "02", "title": "College Algebra"},
        )
        SectionStaff.objects.get_or_create(section=section, user=other_instructor, defaults={"role": "instructor"})
        for s in students[::3]:
            Enrollment.objects.get_or_create(section=section, student=s)
        self.stdout.write(self.style.SUCCESS("Demo data loaded. Everyone in it is fictional."))
        self.stdout.write(f"Sign in as demo.instructor, demo.ta, demo.student or demo.admin with password: {password}")
