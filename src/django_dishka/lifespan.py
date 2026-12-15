# flake8: noqa: WPS226
__all__ = ("DishkaLifespan",)

from collections.abc import Awaitable, Callable

from asgiref.typing import (
    ASGIReceiveCallable,
    ASGISendCallable,
    ASGISendEvent,
    Scope as ASGIScope,
)
from dishka import AsyncContainer

from .integration import _get_dishka_settings


class DishkaLifespan:
    """Close the root AsyncContainer on ASGI shutdown.

    Django's ``ASGIHandler`` does not support the lifespan protocol, so this wrapper answers
    lifespan events itself and passes every other scope to Django:
    ``application = DishkaLifespan(get_asgi_application())``.
    """

    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self._app = app
        root = _get_dishka_settings().root_container

        if not isinstance(root, AsyncContainer):
            msg = "DishkaLifespan requires an AsyncContainer as the root container"
            raise TypeError(msg)

        self._root = root

    async def __call__(self, scope: ASGIScope, receive: ASGIReceiveCallable, send: ASGISendCallable) -> None:
        if scope["type"] != "lifespan":
            await self._app(scope, receive, send)
            return

        while True:
            message = await receive()
            match message["type"]:
                case "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                case "lifespan.shutdown":
                    event = await self._shutdown()
                    await send(event)
                    return

    async def _shutdown(self) -> ASGISendEvent:
        try:
            await self._root.close()
        except Exception as exc:  # noqa: BLE001
            return {
                "type": "lifespan.shutdown.failed",
                "message": f"Failed to close the Dishka root container: {exc!r}",
            }
        return {"type": "lifespan.shutdown.complete"}
