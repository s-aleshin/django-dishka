from asyncio import CancelledError
from collections.abc import Iterator
from http import HTTPStatus

from dishka import FromDishka
from dishka.exceptions import ExitError
from django.http import HttpRequest, HttpResponse
from django.test import AsyncRequestFactory, Client, RequestFactory
from django.urls import path
import pytest

from django_dishka import DishkaMiddleware, inject, inject_sync
from django_dishka.integration import _REQUEST_CONTAINER_ATTR

from .conftest import DishkaSettings
from .ioc import Resource, released


@inject_sync
def resource_view(
    _request: HttpRequest,
    _resource: FromDishka[Resource],
) -> HttpResponse:
    return HttpResponse()


@inject_sync
def failing_resource_view(
    _request: HttpRequest,
    _resource: FromDishka[Resource],
) -> HttpResponse:
    msg = "failed"
    raise ValueError(msg)


@inject
async def cancelled_resource_view(
    _request: HttpRequest,
    _resource: FromDishka[Resource],
) -> HttpResponse:
    raise CancelledError


urlpatterns = [
    path("resource/", resource_view),
    path("failing-resource/", failing_resource_view),
]

pytestmark = pytest.mark.usefixtures("middleware_settings")


@pytest.fixture
def sync_resource_container(dishka_settings: DishkaSettings) -> Iterator[None]:
    with dishka_settings("tests.ioc.resource_container"):
        yield


@pytest.fixture
def async_resource_container(dishka_settings: DishkaSettings) -> Iterator[None]:
    with dishka_settings("tests.ioc.async_resource_container"):
        yield


@pytest.mark.usefixtures("sync_resource_container")
def test_finalizer_receives_none_when_request_succeeds() -> None:
    response = Client().get("/resource/")

    assert response.status_code == HTTPStatus.OK
    released.assert_called_once_with(None)


@pytest.mark.usefixtures("sync_resource_container")
def test_finalizer_receives_view_error_handled_by_django() -> None:
    response = Client(raise_request_exception=False).get("/failing-resource/")

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    released.assert_called_once_with(response.exc_info[1])  # type: ignore[attr-defined]


@pytest.mark.usefixtures("sync_resource_container")
def test_finalizer_receives_error_escaping_get_response() -> None:
    with pytest.raises(ValueError, match="failed") as error:
        DishkaMiddleware(failing_resource_view)(RequestFactory().get("/"))  # type: ignore[arg-type]

        released.assert_called_once_with(error.value)


@pytest.mark.usefixtures("async_resource_container")
async def test_finalizer_receives_cancellation_in_async_mode() -> None:
    with pytest.raises(CancelledError) as error:
        await DishkaMiddleware(cancelled_resource_view)(AsyncRequestFactory().get("/"))  # type: ignore[arg-type,misc]

        released.assert_called_once_with(error.value)


@pytest.mark.usefixtures("sync_resource_container")
def test_request_container_is_removed_when_finalizer_fails() -> None:
    released.side_effect = RuntimeError
    request = RequestFactory().get("/")

    with pytest.raises(ExitError):
        DishkaMiddleware(resource_view)(request)  # type: ignore[arg-type]

        assert not hasattr(request, _REQUEST_CONTAINER_ATTR)
