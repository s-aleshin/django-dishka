from __future__ import annotations

from typing import TYPE_CHECKING

from asgiref.sync import sync_to_async
from dishka import FromDishka
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.views import View
import pytest

from django_dishka import inject, inject_sync


if TYPE_CHECKING:
    from dishka import AsyncContainer, Container

    from tests.conftest import RequestFactoryMaker


@inject_sync
def sync_view(
    _request: HttpRequest,
    greeting: FromDishka[str],
) -> HttpResponse:
    return HttpResponse(greeting)


@inject
async def async_view(
    _request: HttpRequest,
    greeting: FromDishka[str],
) -> HttpResponse:
    return HttpResponse(greeting)


class SyncClassView(View):
    @inject_sync
    def get(
        self,
        _request: HttpRequest,
        greeting: FromDishka[str],
    ) -> HttpResponse:
        return HttpResponse(greeting)


class AsyncClassView(View):
    @inject
    async def get(
        self,
        _request: HttpRequest,
        greeting: FromDishka[str],
    ) -> HttpResponse:
        return HttpResponse(greeting)


_HELLO = b"hello"


def test_injection_to_sync_view_function(
    container: Container,
    request_factory: RequestFactoryMaker,
) -> None:
    with container() as request_container:
        response = sync_view(request_factory(request_container))  # type: ignore[call-arg]

    assert response.content == _HELLO


async def test_injection_to_async_view_function(
    async_container: AsyncContainer,
    request_factory: RequestFactoryMaker,
) -> None:
    async with async_container() as request_container:
        response = await async_view(request_factory(request_container))  # type: ignore[call-arg]

    assert response.content == _HELLO


def test_injection_to_sync_view_method(
    container: Container,
    request_factory: RequestFactoryMaker,
) -> None:
    with container() as request_container:
        request = request_factory(request_container)
        response = SyncClassView(request=request).get(request)  # type: ignore[call-arg]

    assert response.content == _HELLO


async def test_injection_to_async_view_method(
    async_container: AsyncContainer,
    request_factory: RequestFactoryMaker,
) -> None:
    async with async_container() as request_container:
        request = request_factory(request_container)
        response = await AsyncClassView(request=request).get(request)  # type: ignore[call-arg]

    assert response.content == _HELLO


def test_request_without_container() -> None:
    with pytest.raises(ImproperlyConfigured, match="No active Dishka request scope"):
        sync_view(RequestFactory().get("/"))  # type: ignore[call-arg]


def test_call_without_request() -> None:
    with pytest.raises(ImproperlyConfigured, match="No active Dishka request scope"):
        sync_view()  # type: ignore[call-arg]


async def test_sync_view_with_async_container(
    async_container: AsyncContainer,
    request_factory: RequestFactoryMaker,
) -> None:
    async with async_container() as request_container:
        response = await sync_to_async(sync_view)(request_factory(request_container))  # type: ignore[call-arg]

    assert response.content == _HELLO


async def test_async_view_with_sync_container(
    container: Container,
    request_factory: RequestFactoryMaker,
) -> None:
    with container() as request_container, pytest.raises(ImproperlyConfigured, match="needs an AsyncContainer"):
        await async_view(request_factory(request_container))  # type: ignore[call-arg]
