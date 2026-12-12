from django.test import override_settings

from django_dishka.checks import check_middleware_installed
from django_dishka.constants import MIDDLEWARE_PATH

from .conftest import DishkaSettingsFactory


def test_reports_missing_middleware(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.sync_container"), override_settings(MIDDLEWARE=[]):
        errors = check_middleware_installed()

    assert [error.id for error in errors] == ["django_dishka.E001"]


def test_passes_with_middleware(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.sync_container"), override_settings(MIDDLEWARE=[MIDDLEWARE_PATH]):
        errors = check_middleware_installed()

    assert not errors
