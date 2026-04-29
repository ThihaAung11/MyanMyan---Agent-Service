import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from src.infrastructure.observability.error_monitoring import error_monitor
from src.shared.errors import AppError


logger = logging.getLogger("myanmyan.errors")


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
) -> JSONResponse:
    request_id = _request_id(request)
    response = JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )
    if request_id:
        response.headers["X-Request-ID"] = request_id
    return response


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, error: AppError) -> JSONResponse:
        logger.warning("app_error", extra={"code": error.code})
        return _error_response(
            request=request,
            status_code=error.status_code,
            code=error.code,
            message=error.message,
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
        message = error.detail if isinstance(error.detail, str) else "HTTP error"
        return _error_response(
            request=request,
            status_code=error.status_code,
            code="http_error",
            message=message,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request, error: Exception
    ) -> JSONResponse:
        logger.exception("unexpected_error")
        error_monitor.capture_exception(error)
        return _error_response(
            request=request,
            status_code=500,
            code="internal_server_error",
            message="Internal server error",
        )
