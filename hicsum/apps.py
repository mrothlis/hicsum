from django.apps import AppConfig


class HicsumConfig(AppConfig):
    name = "hicsum"
    verbose_name = "Hicsum"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import two_factor  # noqa: F401  (asks for a code after password sign-ins)
