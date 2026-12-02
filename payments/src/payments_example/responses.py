from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from payments_example.logger import get_logger

logger = get_logger("ExceptionHandler")


def success_response(data: Any, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "message": "Request successful",
            "timestamp": datetime.now(UTC).isoformat(),
            "status": "success",
            # jsonable_encoder: `data` is often a dataclass the SDK returned (e.g. Transaction),
            # not already a plain dict.
            "data": jsonable_encoder(data),
        },
    )


def _error_body(status_code: int, message: Any) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "message": message,
        "error": HTTPStatus(status_code).phrase,
    }


# class-validator style: one message per failed field, e.g. "amount Field required".
def _validation_messages(exc: RequestValidationError) -> list[str]:
    messages = []
    for error in exc.errors():
        field = ".".join(str(p) for p in error["loc"] if p != "body") or "body"
        messages.append(f"{field} {error['msg']}")
    return messages


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400, content=_error_body(400, _validation_messages(exc))
        )

    @app.exception_handler(HTTPException)
    async def _handle_http_exception(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.status_code, exc.detail),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected_error(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error(f"{request.method} {request.url.path} - {exc}", exc_info=exc)
        return JSONResponse(status_code=500, content=_error_body(500, str(exc)))
