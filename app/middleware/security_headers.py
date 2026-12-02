"""Browser security headers on every response (OWASP secure-headers baseline for an API)."""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.middleware.base import HttpMiddleware, add_headers

_BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
_HSTS = {"Strict-Transport-Security": "max-age=63072000; includeSubDomains"}

# FastAPI's interactive docs load scripts/styles, so they get a relaxed CSP.
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


class SecurityHeadersMiddleware(HttpMiddleware):
    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        super().__init__(app)
        self._headers = _BASE_HEADERS | (_HSTS if hsts else {})
        self._docs_headers = {
            k: v for k, v in self._headers.items() if k != "Content-Security-Policy"
        }

    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_docs = scope["path"].startswith(_DOCS_PATHS)
        headers = self._docs_headers if is_docs else self._headers

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                add_headers(message, headers)
            await send(message)

        await self.app(scope, receive, send_with_headers)
