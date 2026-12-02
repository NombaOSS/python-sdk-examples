from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

from global_example.collections.router import router as collections_router
from global_example.payout.router import router as payout_router
from global_example.request_logger import request_logger_middleware
from global_example.responses import register_exception_handlers
from global_example.webhooks.router import router as webhooks_router

API_PREFIX = "/v1"

# Placeholder allow-list, same as the Node example -- swap for your own storefront origins.
_ALLOWED_ORIGINS = ["https://allowed1.com", "https://allowed2.com"]

# Kept as a plain list (not introspected from the router) so we can both register the routers
# and log their routes at boot from the same source of truth.
_ROUTES = [
    # global collections
    "GET /global-collections/providers",
    "POST /global-collections/inflows",
    "GET /global-collections/transactions/{transaction_id}",
    # global payout
    "GET /global-payout/accounts",
    "GET /global-payout/accounts/{account_id}",
    "GET /global-payout/sandbox/accounts",
    "GET /global-payout/sandbox/accounts/{account_id}",
    "GET /global-payout/exchange-rates",
    "POST /global-payout/convert",
    "GET /global-payout/institution-providers",
    "GET /global-payout/payment-methods",
    "POST /global-payout/transfer",
    "POST /global-payout/exchange",
    "GET /global-payout/transactions/{transaction_id}",
    # webhooks
    "POST /webhooks/nomba",
    "POST /webhooks/global-collections",
]


def create_app() -> FastAPI:
    app = FastAPI(title="global example")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_ALLOWED_ORIGINS,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.middleware("http")(request_logger_middleware)
    register_exception_handlers(app)

    v1_router = APIRouter(prefix=API_PREFIX)
    v1_router.include_router(collections_router)
    v1_router.include_router(payout_router)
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
