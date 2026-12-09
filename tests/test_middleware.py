from http import HTTPStatus

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import AsyncRequestFactory, RequestFactory, override_settings
import pytest

from django_dishka import DishkaMiddleware, setup_dishka
from django_dishka.checks import check_middleware_installed
from django_dishka.integration import _REQUEST_CONTAINER_ATTR


def sync_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse("ok")


async def async_view(request: HttpRequest) -> HttpResponse:
    assert hasattr(request, _REQUEST_CONTAINER_ATTR)
    return HttpResponse("ok")


def test_sync_container() -> None:
    request = RequestFactory().get("/")
    with override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.sync_container")):
        response = DishkaMiddleware(sync_view)(request)

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(request, _REQUEST_CONTAINER_ATTR)


def test_sync_factory() -> None:
    request = RequestFactory().get("/")
    with override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.make_sync_root")):
        response = DishkaMiddleware(sync_view)(request)

    assert response.status_code == HTTPStatus.OK


async def test_async_container() -> None:
    request = AsyncRequestFactory().get("/")
    with override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.async_container")):
        middleware = DishkaMiddleware(async_view)
    response = await middleware(request)

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(request, _REQUEST_CONTAINER_ATTR)


async def test_async_factory() -> None:
    request = AsyncRequestFactory().get("/")
    with override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.make_async_root")):
        middleware = DishkaMiddleware(async_view)
    response = await middleware(request)

    assert response.status_code == HTTPStatus.OK


def test_factory_is_called_once() -> None:
    config = setup_dishka("tests.ioc.make_sync_root")
    assert config.root_container is config.root_container


def test_setting_is_required() -> None:
    with override_settings(DJANGO_DISHKA=None), pytest.raises(ImproperlyConfigured, match="DJANGO_DISHKA"):
        DishkaMiddleware(sync_view)


def test_sync_mode_requires_sync_container() -> None:
    with (
        override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.async_container")),
        pytest.raises(ImproperlyConfigured, match="Container is required in sync mode"),
    ):
        DishkaMiddleware(sync_view)


def test_async_mode_requires_async_container() -> None:
    with (
        override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.sync_container")),
        pytest.raises(ImproperlyConfigured, match="AsyncContainer is required in async mode"),
    ):
        DishkaMiddleware(async_view)


def test_container_must_have_app_scope() -> None:
    with (
        override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.request_scope_container")),
        pytest.raises(ImproperlyConfigured, match=r"Scope\.APP"),
    ):
        DishkaMiddleware(sync_view)


def test_source_must_be_a_container() -> None:
    with (
        override_settings(DJANGO_DISHKA=setup_dishka("tests.ioc.make_int")),
        pytest.raises(ImproperlyConfigured, match="must resolve to a Container"),
    ):
        DishkaMiddleware(sync_view)


def test_setup_rejects_empty_source() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        setup_dishka("  ")


def test_check_reports_missing_middleware() -> None:
    with override_settings(MIDDLEWARE=[]):
        errors = check_middleware_installed()

    assert [error.id for error in errors] == ["django_dishka.E001"]


def test_check_passes_with_middleware() -> None:
    with override_settings(MIDDLEWARE=["django_dishka.DishkaMiddleware"]):
        assert not check_middleware_installed()
