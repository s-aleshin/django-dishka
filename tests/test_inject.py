from __future__ import annotations

from typing import TYPE_CHECKING

from dishka import FromDishka
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.views import View
import pytest

from django_dishka import inject, inject_sync


if TYPE_CHECKING:
    from dishka import AsyncContainer, Container

    from tests.conftest import RequestFactoryMaker


@inject_sync
def sync_view(_: HttpRequest, greeting: FromDishka[str]) -> HttpResponse:
    return HttpResponse(greeting)


@inject
async def async_view(_: HttpRequest, greeting: FromDishka[str]) -> HttpResponse:
    return HttpResponse(greeting)


class SyncClassView(View):
    @inject_sync
    def get(self, _: HttpRequest, greeting: FromDishka[str]) -> HttpResponse:
        return HttpResponse(greeting)


class AsyncClassView(View):
    @inject
    async def get(self, _: HttpRequest, greeting: FromDishka[str]) -> HttpResponse:
        return HttpResponse(greeting)


_EXPECTED_RESULT = b"hello"


def test_inject_sync_function(container: Container, request_factory: RequestFactoryMaker) -> None:
    with container() as request_container:
        response = sync_view(request_factory(request_container))
    assert response.content == _EXPECTED_RESULT


async def test_inject_async_function(async_container: AsyncContainer, request_factory: RequestFactoryMaker) -> None:
    async with async_container() as request_container:
        response = await async_view(request_factory(request_container))
    assert response.content == _EXPECTED_RESULT


def test_inject_sync_view_method(container: Container, request_factory: RequestFactoryMaker) -> None:
    with container() as request_container:
        request = request_factory(request_container)
        response = SyncClassView(request=request).get(request)
    assert response.content == _EXPECTED_RESULT


async def test_inject_async_view_method(async_container: AsyncContainer, request_factory: RequestFactoryMaker) -> None:
    async with async_container() as request_container:
        request = request_factory(request_container)
        response = await AsyncClassView(request=request).get(request)
    assert response.content == _EXPECTED_RESULT


def test_no_request_scope() -> None:
    with pytest.raises(RuntimeError):
        sync_view(RequestFactory().get("/"))


def test_no_request_argument() -> None:
    with pytest.raises(RuntimeError):
        sync_view()


async def test_wrong_container_type(container: Container, request_factory: RequestFactoryMaker) -> None:
    with container() as request_container, pytest.raises(TypeError):
        await async_view(request_factory(request_container))
