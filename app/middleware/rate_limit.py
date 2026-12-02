"""Reject clients that exceed their token bucket with 429 + Retry-After."""

from collections.abc import Callable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.middleware.base import HttpMiddleware, add_headers
from app.ratelimit import RateLimiter
from app.shared.errors import RateLimitedError, app_error_response

KeyFunc = Callable[[Scope], str]


def client_ip_key(scope: Scope) -> str:
    """Until auth lands (M1), limit by client IP. Later: principal id, then API key, then IP."""
    client = scope.get("client")
    return f"ip:{client[0] if client else 'unknown'}"


class RateLimitMiddleware(HttpMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        *,
        limiter: RateLimiter,
        exempt_paths: frozenset[str] = frozenset(),
        key_func: KeyFunc = client_ip_key,
    ) -> None:
        super().__init__(app)
        self._limiter = limiter
        self._exempt = exempt_paths
        self._key_func = key_func

    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["path"] in self._exempt:
            await self.app(scope, receive, send)
            return

        decision = await self._limiter.hit(self._key_func(scope))
        limit_headers = {
            "RateLimit-Limit": str(self._limiter.policy.capacity),
            "RateLimit-Remaining": str(decision.remaining),
        }
        if not decision.allowed:
            response = app_error_response(RateLimitedError(decision.retry_after_seconds))
            response.headers.update(limit_headers)
            await response(scope, receive, send)
            return

        async def send_with_limits(message: Message) -> None:
            if message["type"] == "http.response.start":
                add_headers(message, limit_headers)
            await send(message)

        await self.app(scope, receive, send_with_limits)
