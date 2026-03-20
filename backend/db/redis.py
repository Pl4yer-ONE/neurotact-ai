"""Redis client wrapper — sync + async interfaces."""
import redis
import redis.asyncio as aioredis
from ..config import get_settings

_sync_client: redis.Redis | None = None
_async_client: aioredis.Redis | None = None


def get_redis() -> redis.Redis:
    """Get synchronous Redis client (for coaching rules, quick lookups)."""
    global _sync_client
    if _sync_client is None:
        settings = get_settings()
        _sync_client = redis.from_url(
            settings.redis_url,
            decode_responses=True
        )
    return _sync_client


async def get_async_redis() -> aioredis.Redis:
    """Get async Redis client (for FastAPI endpoints, pub/sub)."""
    global _async_client
    if _async_client is None:
        settings = get_settings()
        _async_client = aioredis.from_url(
            settings.redis_url,
            decode_responses=True
        )
    return _async_client


async def close_redis():
    """Cleanup on shutdown."""
    global _sync_client, _async_client
    if _sync_client:
        _sync_client.close()
        _sync_client = None
    if _async_client:
        await _async_client.close()
        _async_client = None


# ── Convenience helpers ──────────────────────────────────────────────

async def publish_alert(channel: str, message: str):
    """Publish a coaching alert to Redis pub/sub."""
    r = await get_async_redis()
    await r.publish(channel, message)


async def get_latest_gsi() -> str | None:
    """Get the most recent GSI state from Redis."""
    r = await get_async_redis()
    return await r.get("gsi:latest")


async def set_gsi_state(data: str, ttl: int = 60):
    """Store the latest GSI state with TTL."""
    r = await get_async_redis()
    await r.set("gsi:latest", data, ex=ttl)
