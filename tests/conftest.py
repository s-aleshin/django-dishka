from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Iterator

from dishka import AsyncContainer, Container, Provider, Scope, make_async_container, make_container, provide
from django.http import HttpRequest
from django.test import RequestFactory
import pytest

from django_dishka import DjangoProvider
from django_dishka.integration import _REQUEST_CONTAINER_ATTR


RequestFactoryMaker = Callable[[Container | AsyncContainer], HttpRequest]


class GreetingProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def greeting(self) -> str:
        return "hello"


@pytest.fixture
def container() -> Iterator[Container]:
    container = make_container(DjangoProvider(), GreetingProvider())
    yield container
    container.close()


@pytest.fixture
async def async_container() -> AsyncIterator[AsyncContainer]:
    container = make_async_container(DjangoProvider(), GreetingProvider())
    yield container
    await container.close()


@pytest.fixture
def request_factory() -> RequestFactoryMaker:
    def make(request_container: Container | AsyncContainer) -> HttpRequest:
        request = RequestFactory().get("/")
        setattr(request, _REQUEST_CONTAINER_ATTR, request_container)
        return request

    return make
