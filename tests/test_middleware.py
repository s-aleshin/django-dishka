from asyncio import CancelledError
from collections.abc import Iterator
from http import HTTPStatus

from dishka import FromDishka
from dishka.exceptions import ExitError
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import AsyncClient, AsyncRequestFactory, Client, RequestFactory, override_settings
from django.urls import path
import pytest

from django_dishka import DJANGO_DISHKA, MIDDLEWARE_PATH, DishkaMiddleware, inject, inject_sync
from django_dishka.integration import _REQUEST_CONTAINER_ATTR

from .conftest import DishkaSettings
from .ioc import Resource, released


def sync_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse()


async def async_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse()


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
    msg = "view failed"
    raise ValueError(msg)


urlpatterns = [
    path("sync/", sync_view),
    path("async/", async_view),
    path("resource/", resource_view),
    path("failing-resource/", failing_resource_view),
]


@pytest.fixture(autouse=True)
def middleware_settings() -> Iterator[None]:
    with override_settings(ROOT_URLCONF=__name__, MIDDLEWARE=[MIDDLEWARE_PATH]):
        yield


class TestRequestScope:
    @pytest.mark.parametrize(
        "source",
        ["tests.ioc.sync_container", "tests.ioc.make_sync_root"],
    )
    def test_sync_request_has_container_during_view_lifecycle_only(  # noqa: WPS118
        self,
        dishka_settings: DishkaSettings,
        source: str,
    ) -> None:
        with dishka_settings(source):
            response = Client().get("/sync/")

        assert response.status_code == HTTPStatus.OK
        assert not hasattr(response.wsgi_request, _REQUEST_CONTAINER_ATTR)

    @pytest.mark.parametrize(
        "source",
        ["tests.ioc.async_container", "tests.ioc.make_async_root"],
    )
    async def test_async_request_has_container_during_view_lifecycle_only(  # noqa: WPS118
        self,
        dishka_settings: DishkaSettings,
        source: str,
    ) -> None:
        with dishka_settings(source):
            response = await AsyncClient().get("/async/")

        assert response.status_code == HTTPStatus.OK
        assert not hasattr(response.asgi_request, _REQUEST_CONTAINER_ATTR)


class TestConfiguration:
    def test_setting_is_required(self) -> None:
        with override_settings(DJANGO_DISHKA=None), pytest.raises(ImproperlyConfigured, match=DJANGO_DISHKA):
            DishkaMiddleware(sync_view)

    def test_sync_mode_requires_sync_container(self, dishka_settings: DishkaSettings) -> None:
        with (
            dishka_settings("tests.ioc.async_container"),
            pytest.raises(ImproperlyConfigured, match="Container is required in sync mode"),
        ):
            DishkaMiddleware(sync_view)

    def test_async_mode_requires_async_container(self, dishka_settings: DishkaSettings) -> None:
        with (
            dishka_settings("tests.ioc.sync_container"),
            pytest.raises(ImproperlyConfigured, match="AsyncContainer is required in async mode"),
        ):
            DishkaMiddleware(async_view)

    def test_container_must_have_app_scope(self, dishka_settings: DishkaSettings) -> None:
        with (
            dishka_settings("tests.ioc.request_scope_container"),
            pytest.raises(ImproperlyConfigured, match=r"Scope\.APP"),
        ):
            DishkaMiddleware(sync_view)

    def test_source_must_resolve_to_container(self, dishka_settings: DishkaSettings) -> None:
        with (
            dishka_settings("tests.ioc.make_int"),
            pytest.raises(ImproperlyConfigured, match="must resolve to a Container"),
        ):
            DishkaMiddleware(sync_view)


class TestFinalizerError:
    @pytest.fixture
    def sync_resource_container(self, dishka_settings: DishkaSettings) -> Iterator[None]:
        with dishka_settings("tests.ioc.resource_container"):
            yield

    @pytest.fixture
    def async_resource_container(self, dishka_settings: DishkaSettings) -> Iterator[None]:
        with dishka_settings("tests.ioc.async_resource_container"):
            yield

    @pytest.mark.usefixtures("sync_resource_container")  # noqa: WPS226
    def test_none_on_success(self) -> None:
        response = Client().get("/resource/")

        assert response.status_code == HTTPStatus.OK
        released.assert_called_once_with(None)

    @pytest.mark.usefixtures("sync_resource_container")
    def test_error_reported_by_django(self) -> None:
        response = Client(raise_request_exception=False).get("/failing-resource/")

        assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
        released.assert_called_once_with(response.exc_info[1])  # type: ignore[attr-defined]

    @pytest.mark.usefixtures("sync_resource_container")
    def test_error_escaping_get_response(self) -> None:
        with pytest.raises(ValueError, match="view failed") as error:
            DishkaMiddleware(failing_resource_view)(RequestFactory().get("/"))  # type: ignore[arg-type]

            released.assert_called_once_with(error.value)

    @pytest.mark.usefixtures("async_resource_container")
    async def test_cancellation_in_async_mode(self) -> None:
        @inject
        async def cancelled_view(
            _request: HttpRequest,
            _resource: FromDishka[Resource],
        ) -> HttpResponse:
            raise CancelledError

        with pytest.raises(CancelledError) as error:
            await DishkaMiddleware(cancelled_view)(AsyncRequestFactory().get("/"))  # type: ignore[arg-type,misc]

            released.assert_called_once_with(error.value)

    @pytest.mark.usefixtures("sync_resource_container")
    def test_request_container_removed_when_finalizer_fails(self) -> None:  # noqa: WPS118
        released.side_effect = RuntimeError
        request = RequestFactory().get("/")

        with pytest.raises(ExitError):
            DishkaMiddleware(resource_view)(request)  # type: ignore[arg-type]

        assert not hasattr(request, _REQUEST_CONTAINER_ATTR)
