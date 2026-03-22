import unittest
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from src.routers.v1.finance.actions import (
    _create_transaction,
    _generate_invoice,
    _get_account_balance,
)
from src.routers.v1.finance.schemas import TransactionCreate
from src.config import redis_cfg
from src.services import redis as redis_service


class FinanceRedisIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def test_redis_cfg_hardening_fields_present(self) -> None:
        self.assertGreater(redis_cfg.socket_timeout_seconds, 0)
        self.assertGreater(redis_cfg.socket_connect_timeout_seconds, 0)
        self.assertGreater(redis_cfg.health_check_interval_seconds, 0)
        self.assertGreater(redis_cfg.max_connections, 0)

    async def test_get_redis_uses_from_url_with_hardening_kwargs(self) -> None:
        redis_service._pool = None
        fake_client = AsyncMock()
        with patch(
            "src.services.redis.aioredis.from_url",
            return_value=fake_client,
        ) as from_url_mock:
            client = await redis_service.get_redis()
        self.assertIs(client, fake_client)
        from_url_mock.assert_called_once_with(
            redis_cfg.url,
            decode_responses=redis_cfg.decode_responses,
            socket_timeout=redis_cfg.socket_timeout_seconds,
            socket_connect_timeout=redis_cfg.socket_connect_timeout_seconds,
            health_check_interval=redis_cfg.health_check_interval_seconds,
            max_connections=redis_cfg.max_connections,
        )
        redis_service._pool = None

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

    async def test_generate_invoice_persists_after_fetching_orders(self) -> None:
        dal = AsyncMock()
        dal.get_client_account_snapshot.return_value = {
            "balance": Decimal("0"),
            "credit_limit": Decimal("100000"),
            "status": "active",
        }
        dal.create_invoice.return_value = {
            "id": 7,
            "client_id": 1,
            "total_amount": 150.0,
            "order_ids": [10, 11],
            "status": "generated",
            "created_at": datetime(2030, 1, 1, tzinfo=UTC),
        }
        with patch(
            "src.routers.v1.finance.actions.fetch_order",
            new=AsyncMock(
                side_effect=[
                    {
                        "id": 10,
                        "client_id": 1,
                        "total_amount": 100.0,
                    },
                    {
                        "id": 11,
                        "client_id": 1,
                        "total_amount": 50.0,
                    },
                ]
            ),
        ):
            result = await _generate_invoice(1, [10, 11], dal)
        self.assertEqual(result["invoice_id"], 7)
        self.assertEqual(result["client_id"], 1)
        dal.create_invoice.assert_awaited_once()
        args, kwargs = dal.create_invoice.await_args
        self.assertEqual(args[0], 1)
        self.assertEqual(args[1], Decimal("150.0"))
        self.assertEqual(args[2], [10, 11])
