"""Domain errors and the single JSON error format used by every endpoint."""

from collections.abc import Mapping
from typing import Any

from starlette.responses import JSONResponse

from app.shared.context import get_request_id


class AppError(Exception):
    """Base class for errors the API is allowed to show to clients."""

    status_code: int = 500
    code: str = "internal_error"
    default_message: str = "Something went wrong"

    def __init__(self, message: str | None = None, *, details: dict[str, Any] | None = None):
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)

    def headers(self) -> dict[str, str]:
        return {}


class ValidationFailedError(AppError):
    status_code, code, default_message = 422, "validation_error", "Request is not valid"


class UnauthorizedError(AppError):
    status_code, code, default_message = 401, "unauthorized", "Sign in required"


class ForbiddenError(AppError):
    status_code, code, default_message = 403, "forbidden", "You don't have access"


class NotFoundError(AppError):
    status_code, code, default_message = 404, "not_found", "Not found"


class ConflictError(AppError):
    status_code, code, default_message = 409, "conflict", "Conflicts with the current state"


class RateLimitedError(AppError):
    status_code, code, default_message = 429, "rate_limited", "Too many requests"

    def __init__(self, retry_after_seconds: int, message: str | None = None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds

    def headers(self) -> dict[str, str]:
        return {"Retry-After": str(self.retry_after_seconds)}


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build the one error body shape: {"error": {code, message, request_id, details?}}."""
    body: dict[str, Any] = {"code": code, "message": message, "request_id": get_request_id()}
    if details:
        body["details"] = details
    return JSONResponse({"error": body}, status_code=status_code, headers=headers)


def app_error_response(error: AppError) -> JSONResponse:
    return error_response(
        error.status_code,
        error.code,
        error.message,
        details=error.details,
        headers=error.headers(),
    )
