"""Finance schemas and models."""

from decimal import Decimal

from pydantic import BaseModel, Field


class TransactionBase(BaseModel):
    """Base transaction model."""

    client_id: int = Field(..., description="Client ID")
    amount: Decimal = Field(..., decimal_places=2, gt=0, description="Amount in RUB")
    description: str = Field(..., min_length=1, description="Transaction description")


class TransactionCreate(TransactionBase):
    """Schema for transaction creation."""

    idempotency_key: str = Field(..., description="Unique idempotency key")


class TransactionResponse(TransactionBase):
    """Transaction response schema."""

    id: int
    status: str = Field(default="pending", description="Transaction status")

    class Config:
        from_attributes = True
