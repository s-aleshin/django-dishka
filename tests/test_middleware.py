from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, cast

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import AsyncRequestFactory, RequestFactory
import pytest

from django_dishka import ROOT_CONTAINER_KEY, DishkaMiddleware
from django_dishka.integration import _REQUEST_CONTAINER_ATTR


if TYPE_CHECKING:
    from collections.abc import Awaitable

    from dishka import AsyncContainer, Container


def test_sync_request_scope(container: Container) -> None:
    def get_response(request: HttpRequest) -> HttpResponse:
        assert hasattr(request, _REQUEST_CONTAINER_ATTR)
        return HttpResponse("success")

    request = RequestFactory().get("/")
    request.META[ROOT_CONTAINER_KEY] = container
    response = cast("HttpResponse", DishkaMiddleware(get_response)(request))

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(request, _REQUEST_CONTAINER_ATTR)


def test_sync_missing_root_container() -> None:
    def get_response(_: HttpRequest) -> HttpResponse:
        return HttpResponse()

    with pytest.raises(ImproperlyConfigured):
        request = RequestFactory().get("/")
        DishkaMiddleware(get_response)(request)


async def test_async_request_scope(async_container: AsyncContainer) -> None:
    async def get_response(request: HttpRequest) -> HttpResponse:
        assert hasattr(request, _REQUEST_CONTAINER_ATTR)
        return HttpResponse("success")

    request = AsyncRequestFactory().get("/")
    cast("dict[str, object]", request.scope)[ROOT_CONTAINER_KEY] = async_container
    response = await cast("Awaitable[HttpResponse]", DishkaMiddleware(get_response)(request))

    assert response.status_code == HTTPStatus.OK
    assert not hasattr(request, _REQUEST_CONTAINER_ATTR)


async def test_async_missing_root_container() -> None:
    async def get_response(_: HttpRequest) -> HttpResponse:
        return HttpResponse()

    with pytest.raises(ImproperlyConfigured):
        request = AsyncRequestFactory().get("/")
        await cast("Awaitable[HttpResponse]", DishkaMiddleware(get_response)(request))
