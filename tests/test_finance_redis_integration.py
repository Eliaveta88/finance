import unittest
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from src.routers.v1.finance.actions import _create_transaction, _get_account_balance
from src.routers.v1.finance.schemas import TransactionCreate


class FinanceRedisIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_get_balance_cache_hit_returns_cached_response(self) -> None:
        dal = AsyncMock()
        cached = {
            "client_id": 10,
            "balance": "150.00",
            "credit_limit": "100000.00",
            "currency": "RUB",
            "status": "active",
        }
        with patch(
            "src.routers.v1.finance.actions.get_cached_balance",
            new=AsyncMock(return_value=cached),
        ):
            result = await _get_account_balance(10, dal)
        self.assertEqual(result.client_id, 10)
        dal.get_client_balance.assert_not_called()

    async def test_create_transaction_duplicate_processing_returns_409(self) -> None:
        dal = AsyncMock()
        tx_in = TransactionCreate(
            client_id=10,
            amount=Decimal("99.90"),
            description="payment",
            idempotency_key="idem-1",
            transaction_type="payment",
        )
        with (
            patch(
                "src.routers.v1.finance.actions.try_acquire_idempotency",
                new=AsyncMock(return_value=False),
            ),
            patch(
                "src.routers.v1.finance.actions.get_idempotency_result",
                new=AsyncMock(return_value=None),
            ),
        ):
            with self.assertRaises(HTTPException) as ctx:
                await _create_transaction(tx_in, dal)
        self.assertEqual(ctx.exception.status_code, 409)
