from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, MagicMock

from django.core.handlers.asgi import ASGIHandler
from django.core.handlers.wsgi import WSGIHandler
import pytest

from django_dishka.integration import ROOT_CONTAINER_KEY, DishkaMiddleware, setup_dishka


if TYPE_CHECKING:
    from asgiref.typing import Scope as ASGIScope
    from dishka import AsyncContainer, Container
    from pytest_django.fixtures import Settings

DISHKA_MIDDLEWARE_PATH = f"{DishkaMiddleware.__module__}.{DishkaMiddleware.__name__}"


def test_rejects_non_app_scope_container(container: Container) -> None:
    with container() as request_container, pytest.raises(ValueError, match=r"Scope\.APP"):
        setup_dishka(request_container, MagicMock(spec=WSGIHandler))


def test_rejects_sync_container_for_asgi_app(container: Container) -> None:
    with pytest.raises(TypeError):
        setup_dishka(container, MagicMock(spec=ASGIHandler))


def test_adds_middleware_only_once(container: Container, settings: Settings) -> None:
    settings.MIDDLEWARE = ["existing.Middleware"]
    app = MagicMock(spec=WSGIHandler)

    setup_dishka(container, app)
    setup_dishka(container, app)

    assert settings.MIDDLEWARE == ["existing.Middleware", DISHKA_MIDDLEWARE_PATH]


def test_wsgi_puts_container_into_environ(container: Container) -> None:
    app = MagicMock(spec=WSGIHandler)
    wrapped = setup_dishka(container, app)

    wrapped({}, MagicMock())

    environ = app.call_args.args[0]
    assert environ[ROOT_CONTAINER_KEY] is container


async def test_asgi_puts_container_into_http_scope(async_container: AsyncContainer) -> None:
    app = AsyncMock(spec=ASGIHandler)
    wrapped = setup_dishka(async_container, app)

    await wrapped(cast("ASGIScope", {"type": "http"}), AsyncMock(), AsyncMock())

    scope = app.call_args.args[0]
    assert scope[ROOT_CONTAINER_KEY] is async_container


async def test_asgi_leaves_non_http_scope_untouched(async_container: AsyncContainer) -> None:
    app = AsyncMock(spec=ASGIHandler)
    wrapped = setup_dishka(async_container, app)

    await wrapped(cast("ASGIScope", {"type": "lifespan"}), AsyncMock(), AsyncMock())

    scope = app.call_args.args[0]
    assert ROOT_CONTAINER_KEY not in scope
