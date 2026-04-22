"""Business logic actions for finance endpoints."""

import logging
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from fastapi import HTTPException, status

from src.routers.v1.finance.dal import TransactionDAL
from src.services.orders_client import fetch_order
from src.routers.v1.finance.schemas import (
    AccountBalanceResponse,
    RevenueSummaryResponse,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
)
from src.services.redis import (
    cache_balance,
    get_cached_balance,
    get_idempotency_result,
    invalidate_balance,
    set_idempotency_result,
    try_acquire_idempotency,
)

logger = logging.getLogger(__name__)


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


async def _get_revenue_summary(
    client_id: int,
    revenue_from: datetime,
    revenue_to: datetime,
    dal: TransactionDAL,
) -> RevenueSummaryResponse:
    """Sum completed positive transactions in ``[revenue_from, revenue_to)``."""
    if revenue_from >= revenue_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Query 'from' must be strictly before 'to'",
        )
    total = await dal.sum_completed_revenue(client_id, revenue_from, revenue_to)
    return RevenueSummaryResponse(
        client_id=client_id,
        total_amount=total,
        currency="RUB",
        period_from=revenue_from,
        period_to=revenue_to,
    )


async def _get_account_balance(
    client_id: int,
    dal: TransactionDAL,
) -> AccountBalanceResponse:
    """Get client account balance and credit limits."""
    try:
        cached = await get_cached_balance(client_id)
        if cached:
            logger.info("cache_hit balance client_id=%s", client_id)
            return AccountBalanceResponse(**cached)
    except Exception as exc:
        logger.warning("redis_get_balance_failed client_id=%s err=%s", client_id, exc)

    snapshot = await dal.get_client_account_snapshot(client_id)
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )
    response = AccountBalanceResponse(
        client_id=client_id,
        balance=snapshot["balance"],
        credit_limit=snapshot["credit_limit"],
        currency="RUB",
        status=snapshot["status"],
    )
    try:
        await cache_balance(client_id, response.model_dump())
    except Exception as exc:
        logger.warning("redis_cache_balance_failed client_id=%s err=%s", client_id, exc)
    return response


async def _create_transaction(
    tx_in: TransactionCreate,
    dal: TransactionDAL,
    idempotency_key: str | None = None,
) -> TransactionResponse:
    """Create new transaction with idempotency."""
    idem_key = idempotency_key or tx_in.idempotency_key
    try:
        acquired = await try_acquire_idempotency(idem_key)
        if not acquired:
            cached = await get_idempotency_result(idem_key)
            if cached:
                return TransactionResponse(**cached)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Transaction is already being processed",
            )

        transaction = await dal.create(tx_in)
        try:
            await set_idempotency_result(idem_key, transaction)
        except Exception as exc:
            logger.warning("redis_set_idem_failed key=%s err=%s", idem_key, exc)
        try:
            await invalidate_balance(tx_in.client_id)
        except Exception as exc:
            logger.warning(
                "redis_invalidate_balance_failed client_id=%s err=%s",
                tx_in.client_id,
                exc,
            )
        return TransactionResponse(**transaction)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning(
            "redis_idempotency_failed key=%s err=%s; fallback_to_dal=true",
            idem_key,
            exc,
        )

    # Fallback: DAL-level deduplication if Redis is unavailable
    existing = await dal.get_by_idempotency_key(idem_key)
    if existing:
        return TransactionResponse(**existing)

    transaction = await dal.create(tx_in)
    return TransactionResponse(**transaction)


async def _generate_invoice(
    client_id: int,
    order_ids: list[int],
    dal: TransactionDAL,
) -> dict:
    """Load orders via HTTP, validate client, persist invoice row."""
    snapshot = await dal.get_client_account_snapshot(client_id)
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    unique_order_ids = list(dict.fromkeys(order_ids))
    total = Decimal("0")
    for oid in unique_order_ids:
        try:
            order = await fetch_order(oid)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Orders service unavailable: {exc}",
            ) from exc
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Order {oid} not found",
            )
        if int(order["client_id"]) != client_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Order {oid} does not belong to client {client_id}",
            )
        total += Decimal(str(order["total_amount"]))

    if total <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invoice total must be positive",
        )

    row = await dal.create_invoice(client_id, total, unique_order_ids)
    invoice_id = row["id"]

    # Post an accounting entry so the invoice is reflected in revenue and the
    # client's running balance. Uses a deterministic idempotency key so repeated
    # invoice generation (e.g. retries from the UI) does not double-post.
    idem_key = f"invoice:{invoice_id}"
    existing = await dal.get_by_idempotency_key(idem_key)
    if existing is None:
        order_ids_str = ",".join(str(x) for x in unique_order_ids)
        await dal.create_completed_transaction(
            client_id=client_id,
            amount=total,
            description=f"Invoice #{invoice_id} for orders [{order_ids_str}]",
            transaction_type="invoice",
            idempotency_key=idem_key,
        )
        # Invoice reduces the client's prepaid balance (debt model: balance ↓ on invoice).
        await dal.adjust_account_balance(client_id=client_id, delta=-total)
        try:
            await invalidate_balance(client_id)
        except Exception as exc:
            logger.warning(
                "redis_invalidate_balance_failed client_id=%s err=%s",
                client_id,
                exc,
            )

    return {
        "invoice_id": invoice_id,
        "client_id": client_id,
        "pdf_url": f"/finance/api/v1/finance/invoices/{invoice_id}/pdf",
        "status": "generated",
        "created_at": row["created_at"],
    }
