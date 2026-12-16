"""Check that the site's jobs and settings are healthy, and email administrators if not.

Run it every hour from the same scheduler as the nightly jobs. It checks the
last backup (and its offsite copy and restore test), the nightly job, pending
database updates, the SSO secret's expiry and the last automatic update. A
problem is emailed when it appears, again every 24 hours while it lasts, and
once when fixed. Without EMAIL_HOST it only writes to the log.
"""

from django.core.management.base import BaseCommand

from hicsum import healthalerts, sitecheck


class Command(BaseCommand):
    help = "Check backups, jobs, database and SSO; email administrators about problems."

    def add_arguments(self, parser):
        parser.add_argument("--no-email", action="store_true", help="Only print what is wrong; send nothing.")

    def handle(self, *args, **options):
        outcome = healthalerts.run(send=not options["no_email"])
        if not outcome.problems:
            self.stdout.write("OK: no problems found.")
        for c in outcome.problems:
            self.stdout.write(f"PROBLEM: {c.title}: {c.summary}")
        for a in outcome.fixed:
            self.stdout.write(f"FIXED: {a.title}")
        if outcome.sent:
            self.stdout.write(f"Emailed {outcome.recipients} address(es).")
        elif outcome.to_send and not options["no_email"]:
            reason = "email isn't set up (EMAIL_HOST)" if not sitecheck.mail_configured() else "see the log for why"
            self.stdout.write(f"Nothing was emailed: {reason}.")
