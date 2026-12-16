"""Tell Hicsum what the update job did, so the Site check page and health alerts know.

hicsum.sh update runs this for you after every update, and the weekly
automatic update (update --auto) uses it to report what it installed or
rolled back.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from hicsum.models import Heartbeat


class Command(BaseCommand):
    help = "Record the result of an update (hicsum.sh update runs this for you)."

    def add_arguments(self, parser):
        parser.add_argument("result", choices=["updated", "up-to-date", "rolled-back", "failed"])
        parser.add_argument("--note", default="", help="A short sentence shown on the Site check page.")
        parser.add_argument(
            "--email", action="store_true", help="Also email administrators when something happened or went wrong."
        )

    def handle(self, *args, **options):
        notes = {
            "updated": "Updated.",
            "up-to-date": "Already up to date.",
            "rolled-back": "The update failed and was rolled back.",
            "failed": "The update failed.",
        }
        result = options["result"]
        note = options["note"] or notes[result]
        Heartbeat.beat(Heartbeat.UPDATE, ok=result != "failed", detail=note)
        self.stdout.write(f"Recorded: {note}")
        # "up-to-date" weeks are quiet; everything else is worth an email.
        if options["email"] and result != "up-to-date":
            from django.conf import settings
            from django.core.mail import send_mail

            from hicsum import sitecheck

            recipients = sitecheck.alert_recipients()
            if not recipients or not sitecheck.mail_configured():
                self.stdout.write("Not emailed: email isn't set up (EMAIL_HOST), or nobody is in ALERT_EMAILS.")
                return
            titles = {
                "updated": "Updated automatically",
                "rolled-back": "An update failed and was rolled back",
                "failed": "An update failed",
            }
            subject = f"[{settings.SITE_NAME}] {titles[result]}"
            body = (
                f"{note}\n\n"
                f"Reported at {timezone.localtime():%Y-%m-%d %H:%M} ({settings.TIME_ZONE}).\n"
                "You get this email because your address is in ALERT_EMAILS, or you are a superuser."
            )
            try:
                send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
                self.stdout.write(f"Emailed {len(recipients)} address(es).")
            except Exception as exc:  # noqa: BLE001 - the update itself still counts
                self.stdout.write(f"The report email failed: {exc}")
