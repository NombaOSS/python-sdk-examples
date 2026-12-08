from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

from webhooks_example.config import settings
from webhooks_example.request_logger import request_logger_middleware
from webhooks_example.responses import register_exception_handlers
from webhooks_example.transfers.router import router as transfers_router
from webhooks_example.webhooks.router import router as webhooks_router

API_PREFIX = "/v1"

# Kept as a plain list (not introspected from the router) so we can both register the routers
# and log their routes at boot from the same source of truth.
_ROUTES = [
    "GET /transfers/banks",
    "POST /transfers/lookup-bank-account",
    "POST /transfers",
    "GET /transfers/{transfer_id}",
    "POST /webhooks/nomba",
    "POST /webhooks/repush",
]


def create_app() -> FastAPI:
    app = FastAPI(title="webhooks example")

    app.add_middleware(
        CORSMiddleware,
        # No Origin header (non-browser clients) is unaffected by CORS entirely; this only
        # restricts cross-origin browser requests to the configured list.
        allow_origins=settings.cors_allowed_origins_list,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.middleware("http")(request_logger_middleware)
    register_exception_handlers(app)

    v1_router = APIRouter(prefix=API_PREFIX)
    v1_router.include_router(transfers_router)
    v1_router.include_router(webhooks_router)
    app.include_router(v1_router)

    @app.get("/health")
    def health() -> object:
        return {"status": "ok"}

    return app


def list_routes() -> list[str]:
    method_and_path = [route.split(" ", 1) for route in _ROUTES]
    return [f"{method} {API_PREFIX}{path}" for method, path in method_and_path] + [
        "GET /health"
    ]


app = create_app()
