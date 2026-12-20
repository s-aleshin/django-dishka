from __future__ import annotations


__all__ = (
    "DishkaMiddleware",
    "DjangoProvider",
    "_get_dishka_settings",
    "inject",
    "inject_sync",
    "setup_dishka",
)

import atexit
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from functools import cache, cached_property
from inspect import iscoroutinefunction, markcoroutinefunction
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

from asgiref.sync import async_to_sync, sync_to_async
from dishka import AsyncContainer, Container, Provider, Scope, from_context
from dishka.integrations.base import wrap_injection
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponseBase, StreamingHttpResponse
from django.utils.module_loading import import_string

from .constants import REQUEST_CONTAINER_ATTR, SETTINGS_NAME


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

type ResponseT = HttpResponseBase | Awaitable[HttpResponseBase]
type ContainerT = Container | AsyncContainer
type ContainerSourceT = str | ContainerT

_REQUEST_EXCEPTION_ATTR = "_dishka_request_exception"


class DjangoProvider(Provider):
    request = from_context(HttpRequest, scope=Scope.REQUEST)


def inject_sync[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    return wrap_injection(func=func, is_async=False, container_getter=_get_sync_container)


def inject[**P, T](func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    return wrap_injection(func=func, is_async=True, container_getter=_get_async_container)


def setup_dishka(source: ContainerSourceT) -> _DishkaSettings:
    if not isinstance(source, (str, Container, AsyncContainer)):
        msg = (
            "Expected a dotted path to a container or a container factory, "
            f"or a Container/AsyncContainer instance. Got {type(source).__name__!r}."
        )
        raise ImproperlyConfigured(msg)

    if isinstance(source, str):
        source = source.strip()
        if not source:
            msg = "setup_dishka() requires a non-empty dotted path."
            raise ValueError(msg)

    return _DishkaSettings(container_source=source)


class DishkaMiddleware:
    sync_capable = True
    async_capable = True

    def __init__(self, get_response: Callable[[HttpRequest], ResponseT]) -> None:
        self.get_response = get_response
        self.async_mode = iscoroutinefunction(self.get_response)
        if self.async_mode:
            markcoroutinefunction(self)

        dishka_settings = _get_dishka_settings()

        expected_type = AsyncContainer if self.async_mode else Container
        if not isinstance(dishka_settings.root_container, expected_type):
            msg = (
                f"{dishka_settings.container_source!r} resolved to {type(dishka_settings.root_container).__name__}, "
                f"but {expected_type.__name__} is required in {'async' if self.async_mode else 'sync'} mode."
            )
            raise ImproperlyConfigured(msg)

        self.root_container = dishka_settings.root_container

        if isinstance(self.root_container, Container):
            _close_at_exit(self.root_container)

    def __call__(self, request: HttpRequest) -> ResponseT:  # noqa: C901
        if self.async_mode:
            return self.__acall__(request)

        root = cast("Container", self.root_container)
        container = root({HttpRequest: request}, scope=Scope.REQUEST)
        setattr(request, REQUEST_CONTAINER_ATTR, container)

        streaming = False
        try:
            response = self.get_response(request)
            if isinstance(response, StreamingHttpResponse):
                # The body is sent after get_response() returns, so the scope must outlive it.
                # Sync chain: the server always calls response.close() when the response is finished
                # (https://peps.python.org/pep-3333/#the-application-framework-side),
                # so the scope is closed there and streaming_content is left untouched.
                # Wrapping it in a generator would stop FileResponse from using wsgi.file_wrapper (sendfile).
                # Trade-off: errors raised while the body is being sent do not reach finalizers.
                _close_scope_with_response(response, container)
                streaming = True
        except BaseException as exc:
            # Save exceptions that escape get_response() so Dishka's finalizers
            # receive the original error when the request scope closes.
            setattr(request, _REQUEST_EXCEPTION_ATTR, exc)
            raise
        else:
            return response
        finally:
            try:  # noqa: WPS505
                if not streaming:
                    container.close(_pop_exception(request))
            finally:
                # Detach the container from the request even if a finalizer raises.
                delattr(request, REQUEST_CONTAINER_ATTR)

    async def __acall__(self, request: HttpRequest) -> HttpResponseBase:
        root = cast("AsyncContainer", self.root_container)
        container = root({HttpRequest: request}, scope=Scope.REQUEST)
        setattr(request, REQUEST_CONTAINER_ATTR, container)

        streaming = False
        try:
            response = await cast("Awaitable[HttpResponseBase]", self.get_response(request))
            if isinstance(response, StreamingHttpResponse):
                # Async chain: response.close() is synchronous, so it cannot await AsyncContainer.close().
                # Instead the scope is closed when the async body iterator finishes.
                # The wrapper adds a little iteration overhead, but wsgi.file_wrapper is not used here anyway,
                # and it lets us pass body errors to finalizers.
                response.streaming_content = _aclose_after_stream(response.streaming_content, container)
                streaming = True
        except BaseException as exc:
            # Save exceptions that escape get_response() so Dishka's finalizers
            # receive the original error when the request scope closes.
            setattr(request, _REQUEST_EXCEPTION_ATTR, exc)
            raise
        else:
            return response
        finally:
            try:  # noqa: WPS505
                if not streaming:
                    await container.close(_pop_exception(request))
            finally:
                # Detach the container from the request even if a finalizer raises.
                delattr(request, REQUEST_CONTAINER_ATTR)

    def process_exception(self, request: HttpRequest, exception: BaseException) -> None:
        # Django converts view errors into HTTP responses before get_response() returns.
        # We need to save it so Dishka providers can react to the failure.
        # https://docs.djangoproject.com/en/6.1/topics/http/middleware/#exception-handling
        setattr(request, _REQUEST_EXCEPTION_ATTR, exception)


def _get_dishka_settings() -> _DishkaSettings:
    dishka_settings = getattr(settings, SETTINGS_NAME, None)
    if not isinstance(dishka_settings, _DishkaSettings):
        msg = f"settings.{SETTINGS_NAME} must be set to the result of setup_dishka()."
        raise ImproperlyConfigured(msg)
    return dishka_settings


@cache
def _close_at_exit(container: Container) -> None:
    # WSGI has no shutdown event, so the sync root is closed when the process exits.
    # Under ASGI the root is async and DishkaLifespan closes it.
    # Cached so each root is registered once, however many times the middleware is built.
    atexit.register(container.close)


def _close_scope_with_response(response: StreamingHttpResponse, container: Container) -> None:
    original_close = response.close
    closed = False

    def close() -> None:
        nonlocal closed  # noqa: WPS420
        try:
            # Close the scope before original_close(), which fires request_finished
            # and may close resources that finalizers still use.
            if not closed:
                closed = True
                container.close()
        finally:
            original_close()

    response.close = close  # type: ignore[method-assign]


async def _aiter_chunks(chunks: Iterator[bytes] | AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    if isinstance(chunks, AsyncIterator):
        async for chunk in chunks:
            yield chunk
        return
    # Django also reads a sync stream fully via sync_to_async before sending it under ASGI,
    # so a body error surfaces before the first chunk. Use an async generator for real streaming.
    for chunk in await sync_to_async(list)(chunks):  # type: ignore[call-arg]
        yield chunk


async def _aclose_after_stream(
    chunks: Iterator[bytes] | AsyncIterator[bytes],
    container: AsyncContainer,
) -> AsyncIterator[bytes]:
    error = None
    try:
        async for chunk in _aiter_chunks(chunks):
            yield chunk
    except BaseException as exc:
        error = exc
        raise
    finally:
        await container.close(error)


def _pop_exception(request: HttpRequest) -> BaseException | None:
    exception = getattr(request, _REQUEST_EXCEPTION_ATTR, None)
    if exception is not None:
        delattr(request, _REQUEST_EXCEPTION_ATTR)
    return exception


def _get_sync_container(
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> Container:
    container = _get_request_container(args, kwargs)

    if isinstance(container, AsyncContainer):
        # Django runs sync views in a worker thread under ASGI.
        # Resolve dependencies on the event loop through a sync adapter.
        adapter = SimpleNamespace(get=async_to_sync(container.get))
        return cast("Container", adapter)
    return container


def _get_async_container(
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> AsyncContainer:
    container = _get_request_container(args, kwargs)

    if isinstance(container, AsyncContainer):
        return container

    msg = "@inject needs an AsyncContainer (ASGI). Use @inject_sync for sync views under WSGI."
    raise ImproperlyConfigured(msg)


def _get_request_container(
    args: tuple[Any, ...],
    _kwargs: dict[str, Any],
) -> ContainerT:
    request = getattr(args[0], "request", args[0]) if args else None
    container: ContainerT | None = getattr(request, REQUEST_CONTAINER_ATTR, None)
    if container is None:
        msg = "No active Dishka request scope. Add DishkaMiddleware to settings.MIDDLEWARE."
        raise ImproperlyConfigured(msg)
    return container


@dataclass(frozen=True)
class _DishkaSettings:
    container_source: ContainerSourceT

    @cached_property
    def root_container(self) -> ContainerT:
        container = (
            import_string(self.container_source) if isinstance(self.container_source, str) else self.container_source
        )

        if not isinstance(container, (Container, AsyncContainer)) and callable(container):
            container = container()

        if not isinstance(container, (Container, AsyncContainer)):
            msg = f"{self.container_source!r} must resolve to a Container or AsyncContainer."
            raise ImproperlyConfigured(msg)

        if container.scope is not Scope.APP:
            msg = f"{self.container_source!r} must be a container at Scope.APP."
            raise ImproperlyConfigured(msg)

        return container
