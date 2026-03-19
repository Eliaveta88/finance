"""Business logic actions for finance endpoints."""

from fastapi import HTTPException, status

from src.routers.v1.finance.dal import TransactionDAL
from src.routers.v1.finance.schemas import (
    AccountBalanceResponse,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
)


async def _list_transactions(
    dal: TransactionDAL,
    client_id: int,
    skip: int = 0,
    limit: int = 50,
) -> TransactionListResponse:
    """Get client transactions with pagination."""
    transactions = await dal.list_client_transactions(client_id, skip, limit)
    total = await dal.count_client_transactions(client_id)
    return TransactionListResponse(
        items=[TransactionResponse(**tx) for tx in transactions],
        total=total,
        skip=skip,
        limit=limit,
    )


async def _get_account_balance(
    client_id: int,
    dal: TransactionDAL,
) -> AccountBalanceResponse:
    """Get client account balance and credit limits."""
    balance = await dal.get_client_balance(client_id)
    if balance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )
    return AccountBalanceResponse(
        client_id=client_id,
        balance=balance,
        credit_limit=100000.0,  # TODO: fetch from account settings
        currency="RUB",
    )


async def _create_transaction(
    tx_in: TransactionCreate,
    dal: TransactionDAL,
) -> TransactionResponse:
    """Create new transaction with idempotency."""
    # Check idempotency: if transaction with this key already exists, return it
    existing = await dal.get_by_idempotency_key(tx_in.idempotency_key)
    if existing:
        return TransactionResponse(**existing)
    
    transaction = await dal.create(tx_in)
    return TransactionResponse(**transaction)


async def _generate_invoice(
    client_id: int,
    order_ids: list[int],
    dal: TransactionDAL,
) -> dict:
    """Generate invoice for orders."""
    # TODO: Implement invoice generation logic
    return {
        "invoice_id": 1,
        "client_id": client_id,
        "order_ids": order_ids,
        "pdf_url": "/invoices/invoice_1.pdf",
        "status": "generated",
    }
