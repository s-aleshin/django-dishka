from unittest.mock import patch

from dishka import AsyncContainer, make_container
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings
import pytest

from django_dishka import DishkaMiddleware, setup_dishka

from . import ioc
from .test_middleware import sync_view


def test_rejects_empty_source() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        setup_dishka("  ")


def test_returns_settings_dict() -> None:
    assert setup_dishka(" tests.ioc.sync_container ").container_source == "tests.ioc.sync_container"


def test_factory_is_called_once_per_middleware() -> None:
    with make_container() as container, patch.object(ioc, "make_sync_root", return_value=container) as factory:
        with override_settings(DISHKA=setup_dishka("tests.ioc.make_sync_root")):
            assert DishkaMiddleware(sync_view).root_container is container
        factory.assert_called_once_with()


def test_rejects_invalid_source_type() -> None:
    with pytest.raises(ImproperlyConfigured):
        setup_dishka(1)  # type: ignore[arg-type]


def test_accepts_container_instance() -> None:
    assert setup_dishka(ioc.sync_container).container_source is ioc.sync_container


@pytest.mark.parametrize("source", [ioc.sync_container, "tests.ioc.sync_container"])
def test_root_container_returns_container(source: object) -> None:
    assert setup_dishka(source).root_container is ioc.sync_container  # type: ignore[arg-type]


def test_root_container_calls_factory() -> None:
    assert isinstance(setup_dishka("tests.ioc.make_async_root").root_container, AsyncContainer)


def test_root_container_rejects_non_container() -> None:
    with pytest.raises(ImproperlyConfigured):
        setup_dishka("tests.ioc.make_int").root_container  # noqa: B018


def test_root_container_rejects_non_app_scope() -> None:
    with pytest.raises(ImproperlyConfigured):
        setup_dishka(ioc.request_scope_container).root_container  # noqa: B018
