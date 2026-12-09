from dishka import make_async_container, make_container

from django_dishka import DjangoProvider


sync_container = make_container(DjangoProvider())
async_container = make_async_container(DjangoProvider())
request_scope_container = sync_container()


def make_sync_root():
    return make_container(DjangoProvider())


def make_async_root():
    return make_async_container(DjangoProvider())


def make_int() -> int:
    return 1
