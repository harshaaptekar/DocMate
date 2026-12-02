"""Shared base for pure-ASGI HTTP middleware."""

from abc import ABC, abstractmethod

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class HttpMiddleware(ABC):
    """Template: pass non-HTTP traffic (WebSocket, lifespan) straight through."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        await self.handle(scope, receive, send)

    @abstractmethod
    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None: ...


def add_headers(message: Message, headers: dict[str, str]) -> None:
    """Add headers to an `http.response.start` message without overwriting existing ones."""
    mutable = MutableHeaders(scope=message)
    for name, value in headers.items():
        if name not in mutable:
            mutable[name] = value
