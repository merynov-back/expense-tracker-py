from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.log import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code = 403
    code = "FORBIDDEN"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"


class UnprocessableError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "SERVICE_UNAVAILABLE"


DATABASE_UNAVAILABLE = (OperationalError, InterfaceError, ConnectionError)

SPEC_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def _response(status: int, code: str, message: str, details: Any) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "details": details}}
    return JSONResponse(status_code=status, content=body)


async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    """The single global error handler."""
    if isinstance(exc, AppError):
        logger.info("error %s %s: %s", exc.status_code, exc.code, exc.message)
        return _response(exc.status_code, exc.code, exc.message, exc.details)
    if isinstance(exc, RequestValidationError):
        errors = jsonable_encoder(exc.errors())
        if any(error.get("type") == "json_invalid" for error in errors):
            logger.info("error 400 BAD_REQUEST: malformed JSON")
            return _response(400, "BAD_REQUEST", "Malformed JSON body", None)
        logger.info("error 422 VALIDATION_ERROR")
        return _response(422, "VALIDATION_ERROR", "Validation failed", errors)
    if isinstance(exc, StarletteHTTPException):
        status = exc.status_code
        code = SPEC_CODES.get(status, HTTPStatus(status).name)
        logger.info("error %s %s", status, code)
        return _response(status, code, str(exc.detail), None)
    if isinstance(exc, DATABASE_UNAVAILABLE):
        logger.error("database is unavailable: %s", exc)
        return _response(503, "SERVICE_UNAVAILABLE", "Database is unavailable", None)
    logger.exception("unhandled error")
    return _response(500, "INTERNAL_ERROR", "Internal server error", None)


def register_error_handler(app: FastAPI) -> None:
    for exc_type in (
        AppError,
        RequestValidationError,
        StarletteHTTPException,
        *DATABASE_UNAVAILABLE,
        Exception,
    ):
        app.add_exception_handler(exc_type, handle_error)
