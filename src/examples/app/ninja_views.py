from dishka import FromDishka
from django.http import HttpRequest
from ninja import NinjaAPI, Schema

from django_dishka import inject, inject_sync


class GreetingResponse(Schema):
    greeting: str


ninja_api = NinjaAPI(urls_namespace="ninja-example")


@ninja_api.get("/sync/greeting/", response=GreetingResponse)
@inject_sync
def greeting(
    request: HttpRequest,  # noqa: ARG001
    greeting_msg: FromDishka[str],
) -> GreetingResponse:
    return GreetingResponse(greeting=greeting_msg)


@ninja_api.get("/async/greeting/", response=GreetingResponse)
@inject
async def greeting_async(
    request: HttpRequest,  # noqa: ARG001
    greeting_msg: FromDishka[str],
) -> GreetingResponse:
    return GreetingResponse(greeting=greeting_msg)
