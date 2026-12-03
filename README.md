# Django integration for Dishka

[![CI](https://github.com/s-aleshin/django-dishka/actions/workflows/ci.yml/badge.svg?event=push)](https://github.com/s-aleshin/django-dishka/actions/workflows/ci.yml)
![Python Version](https://img.shields.io/pypi/pyversions/django-dishka)
[![License](https://img.shields.io/github/license/s-aleshin/django-dishka)](https://github.com/s-aleshin/django-dishka/blob/main/LICENSE)
![Version](https://img.shields.io/pypi/v/django-dishka)

This package provides integration of [Dishka](https://github.com/reagento/dishka) DI framework and [Django](https://github.com/django/django), with typing, sync and async support.

## Features

- [x] Automatic *REQUEST* scope management using middleware
- [x] `HttpRequest` available as context data in providers
- [x] Sync (WSGI) and async (ASGI) views
- [x] Function-based and class-based views
- [x] Supported frameworks:
  - [x] [Django](https://github.com/django/django)
  - [x] [Django REST Framework](https://github.com/encode/django-rest-framework)
  - [x] [Django Ninja](https://github.com/vitalik/django-ninja)
  - [x] [Django Modern REST](https://github.com/valery-barysok/django-modern-rest)

## Installation

```bash
pip install django-dishka
```

```bash
uv add django-dishka
```

## How to use

1. Import

```python
from dishka import FromDishka, Provider, Scope, provide
from django_dishka import DjangoProvider, inject, inject_sync, setup_dishka
```

2. Create provider. You can use `HttpRequest` as a factory parameter, it is available on *REQUEST* scope

```python
class YourProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def create_x(self, request: HttpRequest) -> X: ...
```

3. Mark handler parameters which are to be injected with `FromDishka[]` and decorate the handler with `@inject_sync` (sync) or `@inject` (async)

```python
@inject_sync
def view(request: HttpRequest, x: FromDishka[X]) -> HttpResponse: ...


@inject
async def async_view(request: HttpRequest, x: FromDishka[X]) -> HttpResponse: ...
```

For class-based views decorate the methods (`get`, `post`, etc.).

4. *(optional)* Add `DishkaMiddleware` **to the end** of `MIDDLEWARE`. If you don't, `setup_dishka` will add it automatically

```python
MIDDLEWARE = [
    ...,
    "django_dishka.DishkaMiddleware",
]
```

5. Create container and setup `dishka` integration. Use `DjangoProvider()` if you are going to use `HttpRequest` in providers

```python
# wsgi.py
container = make_container(YourProvider(), DjangoProvider())
application = setup_dishka(container, get_wsgi_application())
```

```python
# asgi.py
container = make_async_container(YourProvider(), DjangoProvider())
application = setup_dishka(container, get_asgi_application())
```

## Examples

Check [src/examples](src/examples) for examples with Django, DRF, Ninja and django-modern-rest.

## Development

```bash
uv sync --locked
uvx pre-commit install
uv run ruff check . && uv run ruff format --check .
uv run mypy src/django_dishka
uv run pytest  # with coverage
uv build
```
