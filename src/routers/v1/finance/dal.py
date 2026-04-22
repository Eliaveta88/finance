"""Data Access Layer for finance operations."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.routers.v1.finance.models import Account, Invoice, Transaction
from src.routers.v1.finance.schemas import TransactionCreate


class TransactionDAL:
    """Data Access Layer for transaction management."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, tx_in: TransactionCreate) -> dict:
        """Create new transaction with database insert."""
        new_tx = Transaction(
            client_id=tx_in.client_id,
            amount=tx_in.amount,
            description=tx_in.description,
            transaction_type=tx_in.transaction_type,
            idempotency_key=tx_in.idempotency_key,
            status="pending",
        )
        self.session.add(new_tx)
        await self.session.flush()
        return new_tx.to_dict() | {"id": new_tx.id}

    async def get_by_id(self, tx_id: int) -> dict | None:
        """Get transaction by ID."""
        stmt = select(Transaction).where(Transaction.id == tx_id)
        result = await self.session.execute(stmt)
        tx = result.scalar_one_or_none()
        return tx.to_dict() | {"id": tx.id} if tx else None

    async def get_by_idempotency_key(self, idempotency_key: str) -> dict | None:
        """Get existing transaction by idempotency key (for deduplication)."""
        stmt = select(Transaction).where(Transaction.idempotency_key == idempotency_key)
        result = await self.session.execute(stmt)
        tx = result.scalar_one_or_none()
        return tx.to_dict() | {"id": tx.id} if tx else None

    async def get_client_balance(self, client_id: int) -> Decimal | None:
        """Get client account balance."""
        stmt = select(Account).where(Account.client_id == client_id)
        result = await self.session.execute(stmt)
        account = result.scalar_one_or_none()
        return account.balance if account else None

    async def get_client_account_snapshot(self, client_id: int) -> dict | None:
        """Balance, credit limit and status from ``accounts`` (single row per client)."""
        stmt = select(Account).where(Account.client_id == client_id)
        result = await self.session.execute(stmt)
        account = result.scalar_one_or_none()
        if account is None:
            return None
        return {
            "balance": account.balance,
            "credit_limit": account.credit_limit,
            "status": account.status,
        }

    async def list_client_transactions(
        self, client_id: int, skip: int = 0, limit: int = 100
    ) -> list[dict]:
        """List client transactions with pagination."""
        stmt = (
            select(Transaction)
            .where(Transaction.client_id == client_id)
            .order_by(Transaction.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        transactions = result.scalars().all()
        return [tx.to_dict() | {"id": tx.id} for tx in transactions]

    async def count_client_transactions(self, client_id: int) -> int:
        """Get total count of client transactions."""
        stmt = select(func.count(Transaction.id)).where(Transaction.client_id == client_id)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def sum_completed_revenue(
        self,
        client_id: int,
        created_from: datetime,
        created_to: datetime,
    ) -> Decimal:
        """Sum of positive completed transaction amounts in ``[created_from, created_to)``."""
        stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.client_id == client_id,
            Transaction.status == "completed",
            Transaction.amount > 0,
            Transaction.created_at >= created_from,
            Transaction.created_at < created_to,
        )
        result = await self.session.execute(stmt)
        total = result.scalar_one()
        if total is None:
            return Decimal("0")
        return Decimal(str(total))

    async def create_invoice(
        self,
        client_id: int,
        total_amount: Decimal,
        order_ids: list[int],
    ) -> dict:
        """Persist generated invoice row."""
        inv = Invoice(
            client_id=client_id,
            total_amount=total_amount,
            order_ids=order_ids,
            status="generated",
        )
        self.session.add(inv)
        await self.session.flush()
        return inv.to_dict()

    async def create_completed_transaction(
        self,
        client_id: int,
        amount: Decimal,
        description: str,
        transaction_type: str,
        idempotency_key: str,
    ) -> dict:
        """Create a fully-posted transaction (``status='completed'``).

        Used by automated postings (invoice generation) where we know the operation
        is committed by the business rule and should immediately count towards revenue.
        """
        new_tx = Transaction(
            client_id=client_id,
            amount=amount,
            description=description,
            transaction_type=transaction_type,
            idempotency_key=idempotency_key,
            status="completed",
        )
        self.session.add(new_tx)
        await self.session.flush()
        return new_tx.to_dict() | {"id": new_tx.id}

    async def adjust_account_balance(
        self,
        client_id: int,
        delta: Decimal,
    ) -> Decimal | None:
        """Atomically add ``delta`` (may be negative) to ``accounts.balance``. Returns new balance."""
        result = await self.session.execute(
            update(Account)
            .where(Account.client_id == client_id)
            .values(balance=Account.balance + delta)
            .returning(Account.balance)
        )
        row = result.first()
        return Decimal(str(row[0])) if row else None
