"""Finance v1 endpoints."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.core import get_async_session
from src.routers.v1.finance.actions import (
    _create_transaction,
    _generate_invoice,
    _get_account_balance,
    _get_revenue_summary,
    _list_transactions,
)
from src.routers.v1.finance.dal import TransactionDAL
from src.routers.v1.finance.description import (
    CREATE_TRANSACTION_DESC,
    GENERATE_INVOICE_DESC,
    GET_BALANCE_DESC,
    GET_REVENUE_DESC,
    LIST_TRANSACTIONS_DESC,
)
from src.routers.v1.finance.schemas import (
    AccountBalanceResponse,
    InvoiceRequest,
    InvoiceResponse,
    RevenueSummaryResponse,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
)
from src.routers.v1.finance.summary import (
    CREATE_TRANSACTION_SUMMARY,
    GENERATE_INVOICE_SUMMARY,
    GET_BALANCE_SUMMARY,
    GET_REVENUE_SUMMARY,
    LIST_TRANSACTIONS_SUMMARY,
)

finance_router = APIRouter(prefix="/finance", tags=["finance"])


async def get_dal(
    session: AsyncSession = Depends(get_async_session),
) -> TransactionDAL:
    """Dependency: get TransactionDAL instance."""
    return TransactionDAL(session=session)


@finance_router.get(
    "/transactions",
    response_model=TransactionListResponse,
    status_code=status.HTTP_200_OK,
    summary=LIST_TRANSACTIONS_SUMMARY,
    description=LIST_TRANSACTIONS_DESC,
)
async def list_transactions(
    client_id: Annotated[int, Query(..., gt=0, description="Filter by client ID")],
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    dal: TransactionDAL = Depends(get_dal),
) -> TransactionListResponse:
    """Get transaction history."""
    return await _list_transactions(dal, client_id, skip, limit)


@finance_router.get(
    "/accounts/{client_id}/balance",
    response_model=AccountBalanceResponse,
    status_code=status.HTTP_200_OK,
    summary=GET_BALANCE_SUMMARY,
    description=GET_BALANCE_DESC,
)
async def get_balance(
    client_id: Annotated[int, Path(..., gt=0)],
    dal: TransactionDAL = Depends(get_dal),
) -> AccountBalanceResponse:
    """Get account balance."""
    return await _get_account_balance(client_id, dal)


@finance_router.get(
    "/accounts/{client_id}/revenue",
    response_model=RevenueSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary=GET_REVENUE_SUMMARY,
    description=GET_REVENUE_DESC,
)
async def get_revenue(
    client_id: Annotated[int, Path(..., gt=0)],
    revenue_from: Annotated[
        datetime,
        Query(alias="from", description="Inclusive interval start (ISO 8601)"),
    ],
    revenue_to: Annotated[
        datetime,
        Query(alias="to", description="Exclusive interval end (ISO 8601)"),
    ],
    dal: TransactionDAL = Depends(get_dal),
) -> RevenueSummaryResponse:
    """Aggregated revenue for completed positive-amount transactions in the window."""
    return await _get_revenue_summary(client_id, revenue_from, revenue_to, dal)


@finance_router.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary=CREATE_TRANSACTION_SUMMARY,
    description=CREATE_TRANSACTION_DESC,
)
async def create_transaction(
    tx_in: TransactionCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    dal: TransactionDAL = Depends(get_dal),
) -> TransactionResponse:
    """Create transaction."""
    return await _create_transaction(tx_in, dal, idempotency_key=idempotency_key)


@finance_router.post(
    "/invoices/generate",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary=GENERATE_INVOICE_SUMMARY,
    description=GENERATE_INVOICE_DESC,
)
async def generate_invoice(
    invoice_req: InvoiceRequest,
    dal: TransactionDAL = Depends(get_dal),
) -> InvoiceResponse:
    """Generate invoice."""
    result = await _generate_invoice(invoice_req.client_id, invoice_req.order_ids, dal)
    return InvoiceResponse(**result)


@finance_router.get(
    "/invoices/{invoice_id}/pdf",
    status_code=status.HTTP_501_NOT_IMPLEMENTED,
    summary="Download invoice PDF",
    description="Reserved for PDF export; binary generation is not implemented yet.",
)
async def get_invoice_pdf(
    invoice_id: Annotated[int, Path(..., gt=0)],
) -> None:
    """Placeholder until PDF pipeline exists."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="PDF export is not implemented yet",
    )
