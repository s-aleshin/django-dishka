from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

from dishka import AsyncContainer, Container, Provider, Scope, make_async_container, make_container, provide
from django.test import override_settings
import pytest

from django_dishka import DishkaLifespan, DishkaMiddleware, setup_dishka

from . import ioc


class ReleasingProvider(Provider):
    scope = Scope.APP

    @provide
    def resource(self) -> Iterator[int]:
        yield 1
        ioc.released()


class FailingProvider(Provider):
    scope = Scope.APP

    @provide
    def resource(self) -> Iterator[int]:
        yield 1
        msg = "boom"
        raise RuntimeError(msg)


async def make_lifespan(provider: Provider) -> DishkaLifespan:
    root = make_async_container(provider)
    await root.get(int)
    with (
        override_settings(DISHKA=setup_dishka("tests.ioc.make_async_root")),
        patch.object(ioc, "make_async_root", return_value=root),
    ):
        return DishkaLifespan(AsyncMock())


async def run_lifespan(lifespan: DishkaLifespan, *received: str) -> list[dict[str, Any]]:
    incoming = iter(received)
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": next(incoming)}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await lifespan({"type": "lifespan"}, receive, send)  # type: ignore[arg-type]
    return sent


async def test_startup_is_acknowledged_and_shutdown_closes_root() -> None:
    lifespan = await make_lifespan(ReleasingProvider())

    sent = await run_lifespan(lifespan, "lifespan.startup", "lifespan.shutdown")

    assert [message["type"] for message in sent] == ["lifespan.startup.complete", "lifespan.shutdown.complete"]
    ioc.released.assert_called_once_with()


async def test_close_error_is_reported_as_shutdown_failed() -> None:
    lifespan = await make_lifespan(FailingProvider())

    sent = await run_lifespan(lifespan, "lifespan.startup", "lifespan.shutdown")

    assert sent[-1]["type"] == "lifespan.shutdown.failed"
    assert "boom" in sent[-1]["message"]


async def test_other_scopes_are_passed_to_the_app() -> None:
    app = AsyncMock()
    scope, receive, send = {"type": "http"}, AsyncMock(), AsyncMock()

    with (
        override_settings(DISHKA=setup_dishka("tests.ioc.make_async_root")),
        patch.object(ioc, "make_async_root", return_value=make_async_container()),
    ):
        await DishkaLifespan(app)(scope, receive, send)  # type: ignore[arg-type]

    app.assert_awaited_once_with(scope, receive, send)


def test_sync_root_is_rejected() -> None:
    with override_settings(DISHKA=setup_dishka("tests.ioc.make_sync_root")), pytest.raises(TypeError):
        DishkaLifespan(AsyncMock())


def build_middleware(source: str, root: Container | AsyncContainer, get_response: Any) -> None:  # noqa: ANN401
    with (
        override_settings(DISHKA=setup_dishka(source)),
        patch.object(ioc, source.rsplit(".", 1)[1], return_value=root),
    ):
        DishkaMiddleware(get_response)


def test_sync_root_is_closed_at_exit(atexit_register: Mock) -> None:
    root = make_container()

    build_middleware("tests.ioc.make_sync_root", root, lambda _: None)
    build_middleware("tests.ioc.make_sync_root", root, lambda _: None)

    atexit_register.assert_called_once_with(root.close)


def test_async_root_is_not_registered_at_exit(atexit_register: Mock) -> None:
    mock = AsyncMock()

    build_middleware("tests.ioc.make_async_root", make_async_container(), mock)

    atexit_register.assert_not_called()
