from typing import TYPE_CHECKING

from dishka import FromDishka  # noqa: TC002
from ninja import NinjaAPI, Schema

from django_dishka.integration import inject, inject_sync


if TYPE_CHECKING:
    from django.http import HttpRequest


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
