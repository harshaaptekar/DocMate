"""Last line of defence: turn any unexpected exception into a clean 500 in the standard format.

Expected errors (AppError, validation, 404) are handled by FastAPI exception handlers in
`app/api/errors.py`. This middleware only catches bugs, logs them with the request id,
and never leaks stack traces to the client.
"""

import logging

from starlette.types import Message, Receive, Scope, Send

from app.middleware.base import HttpMiddleware
from app.shared.errors import error_response

logger = logging.getLogger("docmate.errors")


class UnhandledErrorMiddleware(HttpMiddleware):
    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        response_started = False

        async def track_start(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_start)
        except Exception:
            logger.exception("unhandled error", extra={"path": scope["path"]})
            if response_started:
                raise  # headers already sent (e.g. mid-stream); the server closes the connection
            response = error_response(500, "internal_error", "Something went wrong")
            await response(scope, receive, send)
