from collections.abc import AsyncIterator, Callable, Iterator
from unittest.mock import Mock, patch

from dishka import AsyncContainer, Container, Provider, Scope, make_async_container, make_container, provide
from django.http import HttpRequest
from django.test import RequestFactory, override_settings
import pytest

from django_dishka import MIDDLEWARE_PATH, REQUEST_CONTAINER_ATTR, DjangoProvider, setup_dishka
from django_dishka.integration import _close_at_exit

from .ioc import released


RequestFactoryMaker = Callable[[Container | AsyncContainer], HttpRequest]
DishkaSettingsFactory = Callable[[str], override_settings]


@pytest.fixture(autouse=True)
def _reset_released() -> None:
    released.reset_mock(side_effect=True)


@pytest.fixture(autouse=True)
def atexit_register() -> Iterator[Mock]:
    with patch("atexit.register") as register:
        yield register
    _close_at_exit.cache_clear()


@pytest.fixture
def middleware_settings(request: pytest.FixtureRequest) -> Iterator[None]:
    # Each test module defines its own urlpatterns, so the urlconf is the module itself.
    with override_settings(
        ROOT_URLCONF=request.module.__name__,
        MIDDLEWARE=[MIDDLEWARE_PATH],
    ):
        yield


@pytest.fixture
def dishka_settings() -> DishkaSettingsFactory:
    def configure(source: str) -> override_settings:
        return override_settings(DISHKA=setup_dishka(source))

    return configure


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
        setattr(request, REQUEST_CONTAINER_ATTR, request_container)
        return request

    return make
