import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the first administrator from DJANGO_SUPERUSER_USERNAME, _EMAIL and _PASSWORD, if missing."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        if not username or not password:
            return
        if password.startswith("change-me"):
            # The example value from .env.example: never make an administrator with it.
            self.stderr.write("DJANGO_SUPERUSER_PASSWORD is still the example value; no administrator was created.")
            return
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            return
        User.objects.create_superuser(username, os.environ.get("DJANGO_SUPERUSER_EMAIL", ""), password)
        self.stdout.write(f"Created administrator {username}.")
