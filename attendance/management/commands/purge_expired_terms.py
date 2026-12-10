from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from attendance import audit
from attendance.models import Enrollment, Mark, Meeting, Student, Term


class Command(BaseCommand):
    help = (
        "Delete the attendance records of terms that ended more than RETENTION_DAYS_AFTER_TERM days ago. "
        "Does nothing when that setting is 0. Use --dry-run to see what would go."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        days = settings.RETENTION_DAYS_AFTER_TERM
        if not days:
            self.stdout.write("RETENTION_DAYS_AFTER_TERM is 0, so everything is kept.")
            return
        today = timezone.localdate()
        expired = [t for t in Term.objects.all() if t.purge_after() and t.purge_after() < today]
        for term in expired:
            marks = Mark.objects.filter(meeting__section__term=term).count()
            enrollments = Enrollment.objects.filter(section__term=term).count()
            self.stdout.write(f"{term.name}: {marks} marks, {enrollments} enrollments")
            if options["dry_run"]:
                continue
            Mark.objects.filter(meeting__section__term=term).delete()
            Meeting.objects.filter(section__term=term).delete()
            Enrollment.objects.filter(section__term=term).delete()
            audit.record("retention.purged", None, term=term.code, marks=marks, enrollments=enrollments)
        if not options["dry_run"]:
            orphans = Student.objects.filter(enrollments__isnull=True)
            count = orphans.count()
            orphans.delete()
            if count:
                audit.record("retention.students_removed", None, count=count)
                self.stdout.write(f"Removed {count} students with no remaining enrollments.")
