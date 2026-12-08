from __future__ import annotations


__all__ = (
    "ROOT_CONTAINER_KEY",
    "DishkaMiddleware",
    "DjangoProvider",
    "inject",
    "inject_sync",
    "setup_dishka",
)

from inspect import iscoroutinefunction, markcoroutinefunction
from typing import (
    TYPE_CHECKING,
    Any,
    cast,
    overload,
)

from dishka import AsyncContainer, Container, Provider, Scope, from_context
from dishka.integrations.base import wrap_injection
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.handlers.asgi import ASGIHandler, ASGIRequest
from django.core.handlers.wsgi import WSGIHandler
from django.http import HttpRequest, HttpResponseBase
from django.views import View


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable

    from _typeshed.wsgi import StartResponse, WSGIApplication, WSGIEnvironment
    from asgiref.typing import (
        ASGI3Application,
        ASGIReceiveCallable,
        ASGISendCallable,
        HTTPScope,
        Scope as ASGIScope,
    )


type AnyContainerT = Container | AsyncContainer
type ApplicationT = WSGIApplication | ASGI3Application
type ResponseT = HttpResponseBase | Awaitable[HttpResponseBase]

ROOT_CONTAINER_KEY = "dishka_container"
_MIDDLEWARE_PATH = "django_dishka.DishkaMiddleware"
_REQUEST_CONTAINER_ATTR = "_dishka_request_container"


class DjangoProvider(Provider):
    request = from_context(HttpRequest, scope=Scope.REQUEST)


def inject_sync[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    return wrap_injection(
        func=func,
        is_async=False,
        container_getter=lambda args, __: _get_request_container(args, Container),
    )


def inject[**P, T](func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    return wrap_injection(
        func=func,
        is_async=True,
        container_getter=lambda args, __: _get_request_container(args, AsyncContainer),
    )


class DishkaMiddleware:
    sync_capable = True
    async_capable = True

    def __init__(self, get_response: Callable[[HttpRequest], ResponseT]) -> None:
        self.get_response = get_response
        self.async_mode = iscoroutinefunction(self.get_response)
        if self.async_mode:
            markcoroutinefunction(self)

    def __call__(self, request: HttpRequest) -> ResponseT:
        if self.async_mode:
            return self.__acall__(request)

        root = self._root_container(request, Container)
        with root({HttpRequest: request}, scope=Scope.REQUEST) as container:
            setattr(request, _REQUEST_CONTAINER_ATTR, container)
            try:
                return self.get_response(request)
            finally:
                delattr(request, _REQUEST_CONTAINER_ATTR)

    async def __acall__(self, request: HttpRequest) -> HttpResponseBase:
        root = self._root_container(request, AsyncContainer)
        async with root({HttpRequest: request}, scope=Scope.REQUEST) as container:
            setattr(request, _REQUEST_CONTAINER_ATTR, container)
            try:
                return await cast("Awaitable[HttpResponseBase]", self.get_response(request))
            finally:
                delattr(request, _REQUEST_CONTAINER_ATTR)

    def _root_container[ContainerT: AnyContainerT](
        self,
        request: HttpRequest,
        expected_type: type[ContainerT],
    ) -> ContainerT:
        context = request.scope if isinstance(request, ASGIRequest) else request.META
        container = cast("dict[str, Any]", context).get(ROOT_CONTAINER_KEY)
        if not isinstance(container, expected_type):
            msg = (
                f"{self.__class__.__name__} expected a root {expected_type.__name__}. "
                "Wrap the application with setup_dishka() and register "
                f"{self.__class__.__name__} last in MIDDLEWARE."
            )
            raise ImproperlyConfigured(msg)
        return container


@overload
def setup_dishka(container: Container, app: WSGIHandler) -> WSGIApplication: ...


@overload
def setup_dishka(container: AsyncContainer, app: ASGIHandler) -> ASGI3Application: ...


def setup_dishka(
    container: AnyContainerT,
    app: WSGIHandler | ASGIHandler,
) -> ApplicationT:
    if container.scope is not Scope.APP:
        msg = "setup_dishka() requires a container at Scope.APP."
        raise ValueError(msg)

    if settings.MIDDLEWARE[-1] != _MIDDLEWARE_PATH:
        settings.MIDDLEWARE.append(_MIDDLEWARE_PATH)

    match container, app:
        case Container(), WSGIHandler():
            return _wrap_wsgi(container, app)
        case AsyncContainer(), ASGIHandler():
            return _wrap_asgi(container, app)
        case _:
            msg = "Use Container with WSGIHandler or AsyncContainer with ASGIHandler."
            raise TypeError(msg)


def _wrap_wsgi(container: Container, app: WSGIApplication) -> WSGIApplication:
    def application(environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        return app({**environ, ROOT_CONTAINER_KEY: container}, start_response)

    return application


def _wrap_asgi(container: AsyncContainer, handler: ASGIHandler) -> ASGI3Application:
    async def application(scope: ASGIScope, receive: ASGIReceiveCallable, send: ASGISendCallable) -> None:
        if scope["type"] == "http":
            scope = cast("HTTPScope", {**scope, ROOT_CONTAINER_KEY: container})

        app = cast("ASGI3Application", cast("object", handler))
        await app(scope, receive, send)

    return application


def _get_request_container[ContainerT: AnyContainerT](
    args: tuple[object, ...],
    expected_type: type[ContainerT],
) -> ContainerT:
    match args:
        case (View(request=request), *_) | (request, *_):
            container = getattr(request, _REQUEST_CONTAINER_ATTR, None)
        case _:
            container = None

    if container is None:
        msg = "No active Dishka request scope. Ensure the view runs inside DishkaMiddleware."
        raise RuntimeError(msg)

    if not isinstance(container, expected_type):
        msg = f"Expected {expected_type.__name__}, got {type(container).__name__}."
        raise TypeError(msg)

    return container
