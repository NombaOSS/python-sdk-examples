from fastapi import APIRouter

from global_example.collections import service
from global_example.collections.schemas import InitiateInflowRequest
from global_example.responses import success_response

router = APIRouter(prefix="/global-collections", tags=["global-collections"])


@router.get("/providers")
def list_providers() -> object:
    return success_response(service.list_providers())


@router.post("/inflows")
def initiate_inflow(payload: InitiateInflowRequest) -> object:
    return success_response(service.initiate_inflow(payload))


@router.get("/transactions/{transaction_id}")
def get_inflow_transaction(transaction_id: str) -> object:
    return success_response(service.get_inflow_transaction(transaction_id))
