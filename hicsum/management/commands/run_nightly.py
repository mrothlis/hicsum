"""Run the nightly jobs once, or every night at NIGHTLY_AT with --forever.

Hosts with their own scheduler (cron, Windows Task Scheduler, Azure Container
Apps jobs, AWS scheduled tasks, Google Cloud Scheduler) run this without
--forever once a night instead. See docs/admin-reference.md.
"""

import os
import time
from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from hicsum.models import DeviceCheckin, Heartbeat


class Command(BaseCommand):
    help = (
        "Nightly jobs: roster sync (if ROSTER_CSV_DIR is set), absence alert emails (if turned on), "
        "clearing check-in device records, and the retention purge."
    )

    def add_arguments(self, parser):
        parser.add_argument("--forever", action="store_true", help="Keep running, once a night at NIGHTLY_AT.")

    def run_once(self):
        problems = []
        if settings.ROSTER_CSV_DIR:
            try:
                call_command("sync_rosters")
            except Exception as exc:  # noqa: BLE001 - log and carry on to the purge
                self.stderr.write(f"Roster sync failed: {exc}")
                problems.append(f"roster sync: {exc}")
        try:
            call_command("send_absence_alerts")
        except Exception as exc:  # noqa: BLE001 - log and carry on to the purge
            self.stderr.write(f"Absence alerts failed: {exc}")
            problems.append(f"absence alerts: {exc}")
        self.clear_device_records()
        call_command("purge_expired_terms")
        # Tell the Site check page and health alerts the nightly job ran.
        Heartbeat.beat(Heartbeat.NIGHTLY, ok=not problems, detail="; ".join(problems)[:500])

    def clear_device_records(self):
        """Device records only matter while check-in is open."""
        cutoff = timezone.now() - timedelta(minutes=settings.CHECKIN_EXTENDED_MINUTES)
        DeviceCheckin.objects.filter(meeting__checkin_closes_at__lt=cutoff).delete()

    def handle(self, *args, **options):
        if not options["forever"]:
            self.run_once()
            return
        at = os.environ.get("NIGHTLY_AT", "02:30")
        hour, minute = (int(x) for x in at.split(":"))
        while True:
            now = timezone.localtime()  # TIME_ZONE, not the server clock's zone
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            self.stdout.write(f"Next nightly run at {target:%Y-%m-%d %H:%M}.")
            time.sleep((target - now).total_seconds())
            self.run_once()
