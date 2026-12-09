from unittest.mock import patch

from dishka import make_container
import pytest

from django_dishka import setup_dishka

from . import ioc


def test_rejects_empty_source() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        setup_dishka("  ")


def test_factory_is_called_lazily_and_once() -> None:
    with make_container() as container, patch.object(ioc, "make_sync_root", return_value=container) as factory:
        config = setup_dishka("tests.ioc.make_sync_root")
        factory.assert_not_called()

        assert config.root_container is container
        factory.assert_called_once_with()
