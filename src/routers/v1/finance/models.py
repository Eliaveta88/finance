"""SQLAlchemy ORM models for finance service."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DECIMAL,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import mapped_column

from src.database.core import Base


class Account(Base):
    """Client account database model."""

    __tablename__ = "accounts"

    id: int = mapped_column(Integer, primary_key=True)
    client_id: int = mapped_column(Integer, nullable=False, unique=True, index=True)
    balance: Decimal = mapped_column(DECIMAL(15, 2), default=0, nullable=False)
    credit_limit: Decimal = mapped_column(DECIMAL(15, 2), default=100000, nullable=False)
    status: str = mapped_column(
        String(50), default="active", nullable=False, index=True
    )  # active, suspended, closed
    created_at: datetime = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: datetime = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def to_dict(self) -> dict:
        """Convert model to dictionary."""
        return {
            "client_id": self.client_id,
            "balance": float(self.balance),
            "credit_limit": float(self.credit_limit),
            "status": self.status,
        }


class Invoice(Base):
    """Generated invoice (lines aggregated from orders service)."""

    __tablename__ = "invoices"

    id: int = mapped_column(Integer, primary_key=True)
    client_id: int = mapped_column(
        Integer,
        ForeignKey("accounts.client_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    total_amount: Decimal = mapped_column(DECIMAL(15, 2), nullable=False)
    order_ids: list = mapped_column(JSONB, nullable=False)
    status: str = mapped_column(
        String(50), default="generated", nullable=False, index=True
    )
    created_at: datetime = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def to_dict(self) -> dict:
        """Convert model to dictionary."""
        return {
            "id": self.id,
            "client_id": self.client_id,
            "total_amount": float(self.total_amount),
            "order_ids": list(self.order_ids) if self.order_ids is not None else [],
            "status": self.status,
            "created_at": self.created_at,
        }


class Transaction(Base):
    """Transaction database model."""

    __tablename__ = "transactions"

    id: int = mapped_column(Integer, primary_key=True)
    client_id: int = mapped_column(
        Integer,
        ForeignKey("accounts.client_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amount: Decimal = mapped_column(DECIMAL(15, 2), nullable=False)
    description: str = mapped_column(String(500), nullable=False)
    transaction_type: str = mapped_column(
        String(50), nullable=False, index=True
    )  # payment, invoice, refund
    status: str = mapped_column(
        String(50), default="pending", nullable=False, index=True
    )  # pending, completed, failed, cancelled
    idempotency_key: str = mapped_column(String(255), unique=True, nullable=False, index=True)
    created_at: datetime = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    updated_at: datetime = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def to_dict(self) -> dict:
        """Convert model to dictionary."""
        return {
            "id": self.id,
            "client_id": self.client_id,
            "amount": float(self.amount),
            "description": self.description,
            "transaction_type": self.transaction_type,
            "status": self.status,
            "created_at": self.created_at,
        }
