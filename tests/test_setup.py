from unittest.mock import patch

from dishka import make_container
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
