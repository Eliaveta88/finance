"""Finance v1 HTTP endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from src.routers.v1.finance.actions import TransactionActions
from src.routers.v1.finance.dal import TransactionDAL
from src.routers.v1.finance.schemas import TransactionCreate, TransactionResponse

finance_router = APIRouter(prefix="/finance", tags=["finance"])


async def get_actions() -> TransactionActions:
    """Get TransactionActions instance."""
    dal = TransactionDAL(session=None)  # type: ignore
    return TransactionActions(dal)


@finance_router.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=201,
    summary="Create transaction",
    description="Register new transaction with idempotency. Action: CREATE.",
)
async def create_transaction(
    tx_in: TransactionCreate,
    actions: Annotated[TransactionActions, Depends(get_actions)],
) -> TransactionResponse:
    """Record payment transaction."""
    return await actions.create_transaction(tx_in)


@finance_router.get(
    "/accounts/{client_id}/balance",
    response_model=dict,
    summary="Get client balance",
    description="Retrieve current account balance. Action: GET_BALANCE.",
)
async def get_balance(
    client_id: int,
    actions: Annotated[TransactionActions, Depends(get_actions)],
) -> dict:
    """Retrieve account balance."""
    balance = await actions.get_balance(client_id)
    return {"client_id": client_id, "balance": float(balance), "currency": "RUB"}


@finance_router.get(
    "/transactions",
    response_model=list[TransactionResponse],
    summary="List transactions",
    description="Retrieve transaction history. Action: LIST.",
)
async def list_transactions(
    client_id: int = Query(...),
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    actions: Annotated[TransactionActions, Depends(get_actions)] = Depends(
        get_actions
    ),
) -> list[TransactionResponse]:
    """Retrieve transaction list."""
    return await actions.list_transactions(client_id, skip, limit)
