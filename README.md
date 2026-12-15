# Django integration for Dishka

[![CI](https://github.com/s-aleshin/django-dishka/actions/workflows/ci.yml/badge.svg?event=push)](https://github.com/s-aleshin/django-dishka/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/s-aleshin/django-dishka/graph/badge.svg)](https://codecov.io/gh/s-aleshin/django-dishka)
![Python Version](https://img.shields.io/pypi/pyversions/django-dishka.svg)
[![License](https://img.shields.io/github/license/s-aleshin/django-dishka)](https://github.com/s-aleshin/django-dishka/blob/main/LICENSE)
![Version](https://img.shields.io/pypi/v/django-dishka.svg)
![Supported Django](https://img.shields.io/badge/django%20versions-5%2B-blue.svg?logo=django&logoColor=white)
![Supported Dishka](https://img.shields.io/badge/dishka%20versions-1.10%2B-blue.svg?logo=dishka&logoColor=white)


This package provides integration of [Dishka](https://github.com/reagento/dishka) DI framework and [Django](https://github.com/django/django), with typing, sync and async support.

## Features

- [x] Automatic *REQUEST* scope management using middleware
- [x] `HttpRequest` available as context data in providers
- [x] Sync (WSGI) and async (ASGI) views
- [x] Streaming responses: the scope is closed correctly after the stream ends
- [x] Function-based and class-based views
- [x] *APP* scope closed on shutdown (`DishkaLifespan` for ASGI, `atexit` for WSGI)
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

1. Create a provider. On *REQUEST* scope you can also use `HttpRequest` as a factory parameter (requires `DjangoProvider`)

```python
from dishka import Provider, Scope, provide


class YourProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_magic_number(self) -> int:
        return 42
```

2. Mark handler parameters to inject with `FromDishka[]` and decorate the handler with `@inject_sync` (sync) or `@inject` (async)

```python
from dishka import FromDishka
from django.http import HttpRequest, HttpResponse
from django_dishka import inject, inject_sync


@inject_sync
def view(request: HttpRequest, magic_number: FromDishka[int]) -> HttpResponse:
    return HttpResponse(f"magic_number={magic_number}")


@inject
async def async_view(request: HttpRequest, magic_number: FromDishka[int]) -> HttpResponse:
    return HttpResponse(f"magic_number={magic_number}")
```

For class-based views decorate the methods (`get`, `post`, etc.).

Supported modes (the container type must match the server):

| Server | Container        | `@inject_sync` view | `@inject` view |
|--------|------------------|---------------------|----------------|
| WSGI   | `Container`      | ✅                  | ❌             |
| ASGI   | `AsyncContainer` | ✅ (via `async_to_sync`) | ✅        |

3. Add `DishkaMiddleware` to `MIDDLEWARE`.

```python
MIDDLEWARE = [
    ...,
    "django_dishka.DishkaMiddleware",
]
```

> [!IMPORTANT]
> When using ASGI, place `DishkaMiddleware` after all sync-only middleware
> in `MIDDLEWARE`. Otherwise, Django may run it in synchronous mode,
> which is incompatible with `AsyncContainer`.
4. Create a container (or a zero-argument factory) in a module of your project. `DjangoProvider()` is only needed if providers use `HttpRequest`

```python
# ioc.py
def make_app_container() -> Container:  # AsyncContainer under ASGI
    return make_container(YourProvider(), DjangoProvider())
```

5. Set `DISHKA` in `settings.py` with `setup_dishka()`, passing the dotted path of the container or factory. It is imported when the middleware loads and a factory is called once

```python
from django_dishka import setup_dishka

DISHKA = setup_dishka("myproject.ioc.make_app_container")
```

6. Close the root container properly

- **ASGI**: wrap the application with `DishkaLifespan`. Django's own handler does not support the lifespan protocol, so `DishkaLifespan` answers lifespan events itself. The `AsyncContainer` is closed on shutdown. A failed close is reported as `lifespan.shutdown.failed`. The server must have lifespan enabled (e.g. `uvicorn --lifespan on`).

```python
# asgi.py
from django.core.asgi import get_asgi_application
from django_dishka import DishkaLifespan

application = DishkaLifespan(get_asgi_application())
```

- **WSGI**: there is no shutdown event, so the `Container` is closed via `atexit` when the process exits. Nothing to configure.

## Notes

- Finalizers receive the exception that the integration can observe. This is best effort: an exception handled by DRF or another middleware, or an HTTP 500 returned without an exception, is seen as success. Do not rely on it alone for transactional logic.
- Under ASGI, if a client disconnects while a streaming response is sent, the *REQUEST* scope is closed when Django closes the response iterator, and its finalizer receives `GeneratorExit`.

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
