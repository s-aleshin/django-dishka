__all__ = (
    "GreetingAPIView",
    "GreetingViewSet",
    "greeting",
)

from typing import TYPE_CHECKING

from dishka import FromDishka  # noqa: TC002
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from django_dishka.integration import inject_sync


if TYPE_CHECKING:
    from rest_framework.request import Request


@api_view(["GET"])
@inject_sync
def greeting(
    _: Request,
    greeting_msg: FromDishka[str],
) -> Response:
    return Response({"greeting_msg": greeting_msg})  # noqa: WPS226


class GreetingAPIView(APIView):
    @inject_sync
    def get(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting_msg": greeting_msg})  # noqa: WPS226


class GreetingViewSet(ViewSet):
    @inject_sync
    def list(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting_msg": greeting_msg})  # noqa: WPS226

    @action(detail=False, methods=["GET"])
    @inject_sync
    def get_via_action(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting_msg": greeting_msg})  # noqa: WPS226
