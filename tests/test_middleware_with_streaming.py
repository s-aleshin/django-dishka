from collections.abc import AsyncGenerator, AsyncIterator, Iterator
import io
from typing import cast
from unittest.mock import AsyncMock

from dishka import FromDishka
from django.core.handlers.base import BaseHandler
from django.http import FileResponse, HttpRequest, StreamingHttpResponse
from django.test import AsyncClient, Client, RequestFactory
from django.urls import path
import pytest

from django_dishka import inject, inject_sync
from django_dishka.integration import _aclose_after_stream

from .conftest import DishkaSettingsFactory
from .ioc import Resource, released


def failing_body() -> Iterator[bytes]:
    yield b"first\n"
    msg = "stream failed"
    raise ValueError(msg)


@inject_sync
def sync_stream(_request: HttpRequest, _resource: FromDishka[Resource]) -> StreamingHttpResponse:
    return StreamingHttpResponse(iter([b"first\n", b"second\n"]))


@inject_sync
def failing_sync_stream(_request: HttpRequest, _resource: FromDishka[Resource]) -> StreamingHttpResponse:
    return StreamingHttpResponse(failing_body())


@inject
async def async_stream(_request: HttpRequest, _resource: FromDishka[Resource]) -> StreamingHttpResponse:
    async def body() -> AsyncIterator[bytes]:
        yield b"first\n"
        yield b"second\n"

    return StreamingHttpResponse(body())


@inject
async def failing_async_stream(_request: HttpRequest, _resource: FromDishka[Resource]) -> StreamingHttpResponse:
    async def body() -> AsyncIterator[bytes]:
        yield b"first\n"
        msg = "stream failed"
        raise ValueError(msg)

    return StreamingHttpResponse(body())


@inject
async def failing_sync_body_in_async_view(
    _request: HttpRequest,
    _resource: FromDishka[Resource],
) -> StreamingHttpResponse:
    return StreamingHttpResponse(failing_body())


@inject
async def sync_body_in_async_view(
    _request: HttpRequest,
    _resource: FromDishka[Resource],
) -> StreamingHttpResponse:
    return StreamingHttpResponse(iter([b"a", b"b"]))


@inject_sync
def sync_file(_request: HttpRequest, _resource: FromDishka[Resource]) -> FileResponse:
    return FileResponse(io.BytesIO(b"file body"))


urlpatterns = [
    path("sync-file/", sync_file),
    path("sync/", sync_stream),
    path("sync-failing/", failing_sync_stream),
    path("async/", async_stream),  # type: ignore[arg-type]
    path("async-failing/", failing_async_stream),  # type: ignore[arg-type]
    path("async-sync-body/", sync_body_in_async_view),  # type: ignore[arg-type]
    path("async-failing-sync-body/", failing_sync_body_in_async_view),  # type: ignore[arg-type]
]

pytestmark = pytest.mark.usefixtures("middleware_settings")


def test_sync_scope_stays_open_until_stream_is_consumed(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.resource_container"):
        response = Client().get("/sync/")
        released.assert_not_called()

        assert b"".join(response.streaming_content) == b"first\nsecond\n"  # type: ignore[attr-defined]

    released.assert_called_once_with(None)


def test_sync_scope_closed_on_stream_error(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.resource_container"):
        response = Client().get("/sync-failing/")

        with pytest.raises(ValueError, match="stream failed"):
            b"".join(response.streaming_content)  # type: ignore[attr-defined]

        released.assert_called_once_with(None)


def test_sync_streaming_content_is_not_wrapped(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.resource_container"):
        handler = BaseHandler()
        handler.load_middleware()
        file_response = handler.get_response(RequestFactory().get("/sync-file/"))

        assert file_response.file_to_stream is not None  # type: ignore[attr-defined]
        released.assert_not_called()
        file_response.close()

    released.assert_called_once_with(None)


async def test_async_scope_stays_open_until_stream_is_consumed(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.async_resource_container"):
        response = await AsyncClient().get("/async/")
        released.assert_not_called()

        chunks = [chunk async for chunk in response.streaming_content]  # type: ignore[attr-defined]

        assert chunks == [b"first\n", b"second\n"]
        released.assert_called_once_with(None)


async def test_async_stream_error_reaches_finalizer(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.async_resource_container"):
        response = await AsyncClient().get("/async-failing/")

        with pytest.raises(ValueError, match="stream failed") as error:
            [chunk async for chunk in response.streaming_content]  # type: ignore[attr-defined]

            released.assert_called_once_with(error.value)


async def test_sync_body_error_in_async_mode_reaches_finalizer(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.async_resource_container"):
        response = await AsyncClient().get("/async-failing-sync-body/")

        with pytest.raises(ValueError, match="stream failed") as error:
            [chunk async for chunk in response.streaming_content]  # type: ignore[attr-defined]

            released.assert_called_once_with(error.value)


async def test_sync_body_in_async_mode_closes_scope(dishka_settings: DishkaSettingsFactory) -> None:
    with dishka_settings("tests.ioc.async_resource_container"):
        response = await AsyncClient().get("/async-sync-body/")

        assert [chunk async for chunk in response.streaming_content] == [b"a", b"b"]  # type: ignore[attr-defined]
        released.assert_called_once_with(None)


async def test_async_client_disconnect_reaches_finalizer() -> None:
    async def body() -> AsyncIterator[bytes]:
        yield b"a"
        yield b"b"

    container = AsyncMock()
    stream = _aclose_after_stream(body(), container)
    await anext(stream)
    await cast("AsyncGenerator[bytes]", stream).aclose()

    container.close.assert_awaited_once()
    assert isinstance(container.close.await_args.args[0], GeneratorExit)
