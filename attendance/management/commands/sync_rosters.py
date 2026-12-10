from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from attendance import audit, rosters

FILES = ["terms.csv", "sections.csv", "enrollments.csv", "staff.csv"]


class Command(BaseCommand):
    help = (
        "Read terms.csv, sections.csv, enrollments.csv and staff.csv from ROSTER_CSV_DIR (or --dir) "
        "and update terms, sections, rosters and instructors. Run it nightly. Never deletes attendance."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dir", help="Folder with the CSV files. Default: ROSTER_CSV_DIR.")

    def handle(self, *args, **options):
        folder = options.get("dir") or settings.ROSTER_CSV_DIR
        if not folder:
            raise CommandError("Set ROSTER_CSV_DIR or pass --dir.")
        path = Path(folder)
        if not path.is_dir():
            raise CommandError(f"{path} is not a folder.")
        files = {name: rosters.decode((path / name).read_bytes()) for name in FILES if (path / name).is_file()}
        if not files:
            raise CommandError(f"None of {', '.join(FILES)} is in {path}.")
        result = rosters.sync_files(files)
        audit.record(
            "roster.sync",
            None,
            terms=result.terms,
            sections=result.sections,
            added=result.enrollments_added,
            dropped=result.enrollments_dropped,
            errors=len(result.errors),
        )
        for error in result.errors[:50]:
            self.stderr.write(error)
        self.stdout.write(
            f"Terms {result.terms}, sections {result.sections}, enrollments added {result.enrollments_added}, "
            f"dropped {result.enrollments_dropped}, staff {result.staff}, problems {len(result.errors)}."
        )
