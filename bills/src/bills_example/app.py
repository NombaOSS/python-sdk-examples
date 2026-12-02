from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

from bills_example.bills.router import router as bills_router
from bills_example.config import settings
from bills_example.request_logger import request_logger_middleware
from bills_example.responses import register_exception_handlers
from bills_example.webhooks.router import router as webhooks_router

API_PREFIX = "/v1"

# Kept as a plain list (not introspected from the router) so we can both register the routers
# and log their routes at boot from the same source of truth.
_ROUTES = [
    # electricity
    "GET /bills/electricity/providers",
    "POST /bills/electricity/lookup-meter",
    "POST /bills/electricity",
    "GET /bills/electricity/{bill_id}",
    # cable TV
    "GET /bills/cable/plans",
    "POST /bills/cable/lookup-customer",
    "POST /bills/cable",
    # betting
    "GET /bills/betting/providers",
    "POST /bills/betting/lookup-customer",
    "POST /bills/betting",
    # airtime
    "POST /bills/airtime",
    # data
    "GET /bills/data/plans/{network}",
    "POST /bills/data",
    # shared across billers
    "GET /bills/customers/{customer_id}/subscriptions",
    # webhooks
    "POST /webhooks/nomba",
]


def create_app() -> FastAPI:
    app = FastAPI(title="bills example")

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
    v1_router.include_router(bills_router)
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
