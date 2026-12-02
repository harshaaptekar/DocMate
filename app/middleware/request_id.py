"""Give every request an id, reuse a safe incoming `X-Request-ID`, echo it in the response."""

import re
import uuid

from starlette.datastructures import Headers
from starlette.types import Message, Receive, Scope, Send

from app.middleware.base import HttpMiddleware, add_headers
from app.shared.context import set_request_id

HEADER = "X-Request-ID"
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,128}$")  # never trust arbitrary client text in logs


class RequestIdMiddleware(HttpMiddleware):
    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        incoming = Headers(scope=scope).get(HEADER, "")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        set_request_id(request_id)
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                add_headers(message, {HEADER: request_id})
            await send(message)

        await self.app(scope, receive, send_with_id)
