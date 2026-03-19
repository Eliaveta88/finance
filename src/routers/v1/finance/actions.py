"""Finance business logic and actions."""

from decimal import Decimal

from src.routers.v1.finance.dal import TransactionDAL
from src.routers.v1.finance.schemas import TransactionCreate, TransactionResponse


class TransactionActions:
    """Business logic for transaction management."""

    def __init__(self, dal: TransactionDAL):
        self.dal = dal

    async def create_transaction(
        self, tx_in: TransactionCreate
    ) -> TransactionResponse:
        """Create new transaction with idempotency check."""
        tx = await self.dal.create(tx_in)
        return TransactionResponse(**tx)

    async def get_transaction(self, tx_id: int) -> TransactionResponse | None:
        """Get transaction details."""
        tx = await self.dal.get_by_id(tx_id)
        return TransactionResponse(**tx) if tx else None

    async def get_balance(self, client_id: int) -> Decimal:
        """Get client balance."""
        return await self.dal.get_client_balance(client_id)

    async def list_transactions(
        self, client_id: int, skip: int = 0, limit: int = 100
    ) -> list[TransactionResponse]:
        """List client transactions."""
        txs = await self.dal.list_client_transactions(client_id, skip, limit)
        return [TransactionResponse(**tx) for tx in txs]
