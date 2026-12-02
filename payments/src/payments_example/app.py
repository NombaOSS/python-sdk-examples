from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

from payments_example.checkout.router import router as checkout_router
from payments_example.direct_debits.router import router as direct_debits_router
from payments_example.payment_methods.router import router as payment_methods_router
from payments_example.request_logger import request_logger_middleware
from payments_example.responses import register_exception_handlers
from payments_example.virtual_accounts.router import router as virtual_accounts_router
from payments_example.webhooks.router import router as webhooks_router

API_PREFIX = "/v1"

# Placeholder allow-list, same as the Node example -- swap for your own storefront origins.
_ALLOWED_ORIGINS = ["https://allowed1.com", "https://allowed2.com"]

# Kept as a plain list (not introspected from the router) so we can both register the routers
# and log their routes at boot from the same source of truth.
_ROUTES = [
    # virtual accounts
    "POST /virtual-accounts",
    "GET /virtual-accounts/{identifier}",
    "PUT /virtual-accounts/{identifier}",
    "DELETE /virtual-accounts/{identifier}",
    "POST /virtual-accounts/list",
    # checkout
    "POST /checkout/orders",
    "GET /checkout/transaction",
    "POST /checkout/orders/cancel",
    "POST /checkout/refund",
    "POST /checkout/charge-tokenized-card",
    # direct debits
    "POST /direct-debits",
    "GET /direct-debits/{mandate_id}",
    "POST /direct-debits/debit",
    "PUT /direct-debits/status",
    "GET /direct-debits",
    # payment methods
    "GET /payment-methods",
    "PUT /payment-methods",
    "DELETE /payment-methods",
    # webhooks
    "POST /webhooks/nomba",
]


def create_app() -> FastAPI:
    app = FastAPI(title="payments example")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_ALLOWED_ORIGINS,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.middleware("http")(request_logger_middleware)
    register_exception_handlers(app)

    v1_router = APIRouter(prefix=API_PREFIX)
    v1_router.include_router(virtual_accounts_router)
    v1_router.include_router(checkout_router)
    v1_router.include_router(direct_debits_router)
    v1_router.include_router(payment_methods_router)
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
