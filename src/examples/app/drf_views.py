__all__ = (
    "greeting",
    "GreetingAPIView",
    "GreetingViewSet",
)

from dishka import FromDishka
from rest_framework.decorators import action, api_view
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from django_dishka.integration import inject_sync


@api_view(["GET"])
@inject_sync
def greeting(
    _: Request,
    greeting_msg: FromDishka[str],
) -> Response:
    return Response({"greeting": greeting_msg})


class GreetingAPIView(APIView):
    @inject_sync
    def get(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting": greeting_msg})


class GreetingViewSet(ViewSet):
    @inject_sync
    def list(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting": greeting_msg})

    @action(detail=False, methods=["GET"])
    @inject_sync
    def get_via_action(
        self,
        _: Request,
        greeting_msg: FromDishka[str],
    ) -> Response:
        return Response({"greeting": greeting_msg})
