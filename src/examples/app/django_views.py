__all__ = (
    "AsyncGreetingView",
    "GreetingView",
    "greeting",
    "greeting_async",
)


from dishka import FromDishka  # noqa: TC002
from django.http import HttpRequest, JsonResponse
from django.views import View
from django.views.decorators.http import require_GET

from django_dishka.integration import inject, inject_sync


@require_GET
@inject_sync
def greeting(
    _: HttpRequest,
    greeting_msg: FromDishka[str],
) -> JsonResponse:
    return JsonResponse({"greeting_msg": greeting_msg})  # noqa: WPS226


@require_GET
@inject
async def greeting_async(
    _: HttpRequest,
    greeting_msg: FromDishka[str],
) -> JsonResponse:
    return JsonResponse({"greeting_msg": greeting_msg})  # noqa: WPS226


class GreetingView(View):
    http_method_names = ("get",)

    @inject_sync
    def get(
        self,
        _: HttpRequest,
        greeting_msg: FromDishka[str],
    ) -> JsonResponse:
        return JsonResponse({"greeting_msg": greeting_msg})  # noqa: WPS226


class AsyncGreetingView(View):
    http_method_names = ("get",)

    @inject
    async def get(
        self,
        _: HttpRequest,
        greeting_msg: FromDishka[str],
    ) -> JsonResponse:
        return JsonResponse({"greeting_msg": greeting_msg})  # noqa: WPS226
