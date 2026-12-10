"""Send any absence alert emails that are due. Part of the nightly job."""

from django.conf import settings
from django.core.management.base import BaseCommand

from hicsum import alerts


class Command(BaseCommand):
    help = "Email absence alerts that are due (only when ABSENCE_EMAILS=true and a section set a threshold)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Count the alerts due without sending them.")

    def handle(self, *args, **options):
        if not settings.ABSENCE_EMAILS:
            self.stdout.write("Absence alert emails are off (ABSENCE_EMAILS=false).")
            return
        count = alerts.send_all(dry_run=options["dry_run"])
        verb = "due" if options["dry_run"] else "sent"
        self.stdout.write(f"{count} absence alert{'s' if count != 1 else ''} {verb}.")
