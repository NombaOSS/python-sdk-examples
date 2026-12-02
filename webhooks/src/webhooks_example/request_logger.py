import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from webhooks_example.logger import get_logger

logger = get_logger("HTTP")


# Logs every request once it finishes, with how long it took to respond.
async def request_logger_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        f"{request.method} {request.url.path} {response.status_code} {duration_ms:.1f}ms"
    )
    return response
