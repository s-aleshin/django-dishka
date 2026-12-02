__all__ = (
    "GreetingController",
    "AsyncGreetingController",
)

from dishka import FromDishka
from dmr import Controller
from dmr.plugins.msgspec import MsgspecSerializer
import msgspec

from django_dishka.integration import inject, inject_sync


class GreetingResponse(msgspec.Struct):
    greeting: str


class GreetingController(Controller[MsgspecSerializer]):
    @inject_sync
    def get(
        self,
        greeting_msg: FromDishka[str],
    ) -> GreetingResponse:
        return GreetingResponse(greeting=greeting_msg)


class AsyncGreetingController(Controller[MsgspecSerializer]):
    @inject
    async def get(
        self,
        greeting_msg: FromDishka[str],
    ) -> GreetingResponse:
        return GreetingResponse(greeting=greeting_msg)
