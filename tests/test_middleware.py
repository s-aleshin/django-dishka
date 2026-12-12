from http import HTTPStatus

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import AsyncClient, Client, override_settings
from django.urls import path
import pytest

from django_dishka import DJANGO_DISHKA, DishkaMiddleware
from django_dishka.integration import _REQUEST_CONTAINER_ATTR

from .conftest import DishkaSettings


def sync_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse()


async def async_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse()


urlpatterns = [
    path("sync/", sync_view),
    path("async/", async_view),
]

pytestmark = pytest.mark.usefixtures("middleware_settings")


@pytest.mark.parametrize(
    "source",
    [
        "tests.ioc.sync_container",
        "tests.ioc.make_sync_root",
    ],
)
def test_sync_request_container_exists_only_during_request(  # noqa: WPS118
    dishka_settings: DishkaSettings,
    source: str,
) -> None:
    with dishka_settings(source):
        response = Client().get("/sync/")

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(response.wsgi_request, _REQUEST_CONTAINER_ATTR)


@pytest.mark.parametrize(
    "source",
    [
        "tests.ioc.async_container",
        "tests.ioc.make_async_root",
    ],
)
async def test_async_request_container_exists_only_during_request(  # noqa: WPS118
    dishka_settings: DishkaSettings,
    source: str,
) -> None:
    with dishka_settings(source):
        response = await AsyncClient().get("/async/")

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(response.asgi_request, _REQUEST_CONTAINER_ATTR)


def test_missing_setting_is_rejected() -> None:
    with override_settings(DJANGO_DISHKA=None), pytest.raises(ImproperlyConfigured, match=DJANGO_DISHKA):
        DishkaMiddleware(sync_view)


def test_async_container_is_rejected_in_sync_mode(dishka_settings: DishkaSettings) -> None:
    with (
        dishka_settings("tests.ioc.async_container"),
        pytest.raises(ImproperlyConfigured, match="Container is required in sync mode"),
    ):
        DishkaMiddleware(sync_view)


def test_sync_container_is_rejected_in_async_mode(dishka_settings: DishkaSettings) -> None:
    with (
        dishka_settings("tests.ioc.sync_container"),
        pytest.raises(ImproperlyConfigured, match="AsyncContainer is required in async mode"),
    ):
        DishkaMiddleware(async_view)


def test_container_without_app_scope_is_rejected(dishka_settings: DishkaSettings) -> None:
    with (
        dishka_settings("tests.ioc.request_scope_container"),
        pytest.raises(ImproperlyConfigured, match=r"Scope\.APP"),
    ):
        DishkaMiddleware(sync_view)


def test_source_not_resolving_to_container_is_rejected(dishka_settings: DishkaSettings) -> None:
    with (
        dishka_settings("tests.ioc.make_int"),
        pytest.raises(ImproperlyConfigured, match="must resolve to a Container"),
    ):
        DishkaMiddleware(sync_view)
