"""Redis service for finance: idempotency keys for transaction deduplication."""

from __future__ import annotations

import json

import redis.asyncio as aioredis

from src.config import redis_cfg

_KEY_PREFIX = "finance"
_IDEMPOTENCY = f"{_KEY_PREFIX}:idem:"
_BALANCE_CACHE = f"{_KEY_PREFIX}:balance:"

_IDEMPOTENCY_TTL = 86_400  # 24 hours
_BALANCE_CACHE_TTL = 60  # 1 min

_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """Return the shared async Redis connection (lazy-init)."""
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            redis_cfg.url,
            decode_responses=redis_cfg.decode_responses,
            socket_timeout=redis_cfg.socket_timeout_seconds,
            socket_connect_timeout=redis_cfg.socket_connect_timeout_seconds,
            health_check_interval=redis_cfg.health_check_interval_seconds,
            max_connections=redis_cfg.max_connections,
        )
    return _pool


async def close_redis() -> None:
    """Gracefully close the Redis connection pool."""
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


# ---------------------------------------------------------------------------
# Idempotency keys  (SET NX with 24h TTL)
# ---------------------------------------------------------------------------


async def try_acquire_idempotency(key: str) -> bool:
    """Try to claim *key*.

    Returns ``True`` if this is the first time the key is seen (proceed with
    creating the transaction).  Returns ``False`` if the key already exists
    (duplicate request — return the cached result instead).
    """
    r = await get_redis()
    acquired = await r.set(
        f"{_IDEMPOTENCY}{key}",
        "pending",
        nx=True,
        ex=_IDEMPOTENCY_TTL,
    )
    return acquired is not None


async def set_idempotency_result(key: str, result: dict) -> None:
    """Persist the transaction result against *key* so subsequent retries
    can return the same response."""
    r = await get_redis()
    await r.set(
        f"{_IDEMPOTENCY}{key}",
        json.dumps(result, default=str),
        ex=_IDEMPOTENCY_TTL,
    )


async def get_idempotency_result(key: str) -> dict | None:
    """Return the cached result for *key*, or None if not found / still pending."""
    r = await get_redis()
    raw = await r.get(f"{_IDEMPOTENCY}{key}")
    if raw is None or raw == "pending":
        return None
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Balance cache  (short-lived, avoids heavy aggregation queries)
# ---------------------------------------------------------------------------


async def cache_balance(client_id: int, data: dict) -> None:
    """Cache account balance for a client."""
    r = await get_redis()
    await r.set(
        f"{_BALANCE_CACHE}{client_id}",
        json.dumps(data, default=str),
        ex=_BALANCE_CACHE_TTL,
    )


async def get_cached_balance(client_id: int) -> dict | None:
    """Return cached balance or None."""
    r = await get_redis()
    raw = await r.get(f"{_BALANCE_CACHE}{client_id}")
    return json.loads(raw) if raw else None


async def invalidate_balance(client_id: int) -> None:
    """Invalidate cached balance after transaction."""
    r = await get_redis()
    await r.delete(f"{_BALANCE_CACHE}{client_id}")
