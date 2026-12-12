__all__ = ("check_middleware_installed",)

from django.conf import settings
from django.core.checks import CheckMessage, Error, register

from .constants import MIDDLEWARE_PATH, SETTINGS_NAME


@register("django_dishka")
def check_middleware_installed(**_: object) -> list[CheckMessage]:
    if getattr(settings, SETTINGS_NAME, None) is None or MIDDLEWARE_PATH in settings.MIDDLEWARE:
        return []

    return [
        Error(
            f"{MIDDLEWARE_PATH} must be added to MIDDLEWARE.",
            id="django_dishka.E001",
        ),
    ]
