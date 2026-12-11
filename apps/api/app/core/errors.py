"""Application domain exceptions and FastAPI error handlers."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import redact_secrets, request_id_ctx


class AppError(Exception):
    """Base structured API error."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = redact_secrets(message)
        self.status_code = status_code


class ProviderNotConfiguredError(AppError):
    """Raised when live mode is requested without required provider credentials."""

    def __init__(self, provider: str, missing_key: str) -> None:
        super().__init__(
            code="PROVIDER_NOT_CONFIGURED",
            message=(
                f"Live {provider} provider is not configured (missing {missing_key}). "
                "Switch RESEARCH_PROVIDER_MODE=mock for demo mode or configure the server-side key."
            ),
            status_code=503,
        )


class RunNotFoundError(AppError):
    """Raised when a research run ID does not exist."""

    def __init__(self, run_id: str) -> None:
        super().__init__(
            code="RUN_NOT_FOUND",
            message=f"Research run '{run_id}' was not found.",
            status_code=404,
        )


class UnsupportedTickerError(AppError):
    """Raised when a ticker fails format or market-boundary validation."""

    def __init__(self, ticker: str, reason: str) -> None:
        super().__init__(
            code="UNSUPPORTED_TICKER",
            message=f"Ticker '{ticker}' cannot be researched: {reason}",
            status_code=422,
        )


class InvalidStateTransitionError(AppError):
    """Raised when an invalid run status transition is attempted."""

    def __init__(self, current_status: str, target_status: str) -> None:
        super().__init__(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot transition run from '{current_status}' to '{target_status}'.",
            status_code=409,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register unified JSON error handlers on the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": request_id_ctx.get(),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first_err.get("loc", []))
        msg = first_err.get("msg", "Invalid request payload.")
        detail = f"{loc}: {msg}" if loc else msg
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": redact_secrets(detail),
                    "request_id": request_id_ctx.get(),
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected internal error occurred.",
                    "request_id": request_id_ctx.get(),
                }
            },
        )
