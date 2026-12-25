from django.apps import AppConfig


class AccessConfig(AppConfig):
    name = "modules.access"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from modules.access import signals  # noqa: F401
