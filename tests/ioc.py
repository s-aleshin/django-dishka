from collections.abc import AsyncIterator, Iterator
from unittest.mock import Mock

from dishka import (
    AsyncContainer,
    Container,
    Provider,
    Scope,
    make_async_container,
    make_container,
    provide,
)

from django_dishka import DjangoProvider


sync_container = make_container(DjangoProvider())
async_container = make_async_container(DjangoProvider())
request_scope_container = sync_container()


def make_sync_root() -> Container:
    return make_container(DjangoProvider())


def make_async_root() -> AsyncContainer:
    return make_async_container(DjangoProvider())


def make_int() -> int:
    return 1


class Resource:
    """An empty class that is used to test the finalizer error handling."""


# Called by the Resource finalizer with the error Dishka passed to it.
released = Mock()


class ResourceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def resource(self) -> Iterator[Resource]:
        released((yield Resource()))


class AsyncResourceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    async def resource(self) -> AsyncIterator[Resource]:
        released((yield Resource()))


resource_container = make_container(DjangoProvider(), ResourceProvider())
async_resource_container = make_async_container(DjangoProvider(), AsyncResourceProvider())
