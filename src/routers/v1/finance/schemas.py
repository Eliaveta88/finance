"""Finance schemas and models."""

from datetime import datetime
from decimal import Decimal
from typing import List

from pydantic import BaseModel, Field


class TransactionBase(BaseModel):
    """Base transaction model."""

    client_id: int = Field(..., description="Client ID")
    amount: Decimal = Field(..., decimal_places=2, gt=0, description="Amount in RUB")
    description: str = Field(..., min_length=1, description="Transaction description")


class TransactionCreate(TransactionBase):
    """Schema for transaction creation."""

    idempotency_key: str = Field(
        ..., min_length=1, description="Unique idempotency key for deduplication"
    )
    transaction_type: str = Field(default="payment", description="Type: payment, invoice, refund")


class TransactionResponse(TransactionBase):
    """Transaction response schema."""

    id: int = Field(..., description="Transaction ID")
    status: str = Field(..., description="Status: pending, completed, failed, cancelled")
    transaction_type: str = Field(..., description="Transaction type")
    created_at: datetime = Field(..., description="Creation timestamp")

    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    """Paginated list of transactions."""

    items: List[TransactionResponse]
    total: int = Field(..., ge=0, description="Total transactions count")
    skip: int = Field(..., ge=0, description="Pagination offset")
    limit: int = Field(..., ge=1, le=100, description="Pagination limit")


class AccountBalanceResponse(BaseModel):
    """Account balance and credit information."""

    client_id: int = Field(..., description="Client ID")
    balance: Decimal = Field(..., decimal_places=2, description="Current balance in RUB")
    credit_limit: Decimal = Field(..., decimal_places=2, description="Credit limit in RUB")
    currency: str = Field(default="RUB", description="Currency code")
    status: str = Field(default="active", description="Account status")


class InvoiceRequest(BaseModel):
    """Request for invoice generation."""

    client_id: int = Field(..., description="Client ID")
    order_ids: List[int] = Field(..., min_items=1, description="List of order IDs")


class InvoiceResponse(BaseModel):
    """Invoice generation response."""

    invoice_id: int = Field(..., description="Generated invoice ID")
    client_id: int = Field(..., description="Client ID")
    pdf_url: str = Field(..., description="URL to generated PDF")
    status: str = Field(..., description="Generation status")
    created_at: datetime = Field(..., description="Creation timestamp")


class RevenueSummaryResponse(BaseModel):
    """Aggregated revenue from completed, positive-amount transactions in a time window."""

    client_id: int = Field(..., description="Client ID")
    total_amount: Decimal = Field(..., decimal_places=2, description="Sum in account currency")
    currency: str = Field(default="RUB", description="Currency code")
    period_from: datetime = Field(..., description="Inclusive lower bound (ISO 8601)")
    period_to: datetime = Field(..., description="Exclusive upper bound (ISO 8601)")
