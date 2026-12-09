from __future__ import annotations


__all__ = (
    "DishkaConfig",
    "DishkaMiddleware",
    "DjangoProvider",
    "inject",
    "inject_sync",
    "setup_dishka",
)

from dataclasses import dataclass
from functools import cached_property
from inspect import iscoroutinefunction, markcoroutinefunction
from typing import TYPE_CHECKING, cast

from dishka import AsyncContainer, Container, Provider, Scope, from_context
from dishka.integrations.base import wrap_injection
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponseBase
from django.utils.module_loading import import_string
from django.views import View

from .constants import DJANGO_DISHKA


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable


type AnyContainerT = Container | AsyncContainer
type ResponseT = HttpResponseBase | Awaitable[HttpResponseBase]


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

        config = getattr(settings, DJANGO_DISHKA, None)
        if not isinstance(config, DishkaConfig):
            msg = f"settings.{DJANGO_DISHKA} must be set to the result of setup_dishka()."
            raise ImproperlyConfigured(msg)

        expected_type = AsyncContainer if self.async_mode else Container
        if not isinstance(config.root_container, expected_type):
            msg = (
                f"{config.container_source!r} resolved to {type(config.root_container).__name__}, "
                f"but {expected_type.__name__} is required in {'async' if self.async_mode else 'sync'} mode."
            )
            raise ImproperlyConfigured(msg)
        self.root_container = config.root_container

    def __call__(self, request: HttpRequest) -> ResponseT:
        if self.async_mode:
            return self.__acall__(request)

        root = cast("Container", self.root_container)
        with root({HttpRequest: request}, scope=Scope.REQUEST) as container:
            setattr(request, _REQUEST_CONTAINER_ATTR, container)
            try:
                return self.get_response(request)
            finally:
                delattr(request, _REQUEST_CONTAINER_ATTR)

    async def __acall__(self, request: HttpRequest) -> HttpResponseBase:
        root = cast("AsyncContainer", self.root_container)
        async with root({HttpRequest: request}, scope=Scope.REQUEST) as container:
            setattr(request, _REQUEST_CONTAINER_ATTR, container)
            try:
                return await cast("Awaitable[HttpResponseBase]", self.get_response(request))
            finally:
                delattr(request, _REQUEST_CONTAINER_ATTR)


@dataclass(frozen=True)
class DishkaConfig:
    container_source: str

    @cached_property
    def root_container(self) -> AnyContainerT:
        source = import_string(self.container_source)
        container = source if isinstance(source, Container | AsyncContainer) else source()
        if not isinstance(container, Container | AsyncContainer):
            msg = f"{self.container_source!r} must resolve to a Container or AsyncContainer."
            raise ImproperlyConfigured(msg)
        if container.scope is not Scope.APP:
            msg = f"{self.container_source!r} must be a container at Scope.APP."
            raise ImproperlyConfigured(msg)
        return container


def setup_dishka(source: str) -> DishkaConfig:
    normalized_source = source.strip()
    if not normalized_source:
        msg = "setup_dishka() requires a non-empty dotted path to a container or a container factory."
        raise ValueError(msg)
    return DishkaConfig(container_source=source)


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
