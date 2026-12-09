__all__ = (
    "make_async_app_container",
    "make_sync_container",
)

from dishka import AsyncContainer, Container, make_async_container, make_container

from django_dishka import DjangoProvider

from .providers import GreetingProvider


def make_sync_container() -> Container:
    return make_container(GreetingProvider(), DjangoProvider())


def make_async_app_container() -> AsyncContainer:
    return make_async_container(GreetingProvider(), DjangoProvider())
