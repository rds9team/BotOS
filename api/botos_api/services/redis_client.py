"""Shared Redis client for guild-sync notifications."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from botos_api.services.sync_notify import GUILD_SYNC_CHANNEL, redis_url

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = logging.getLogger(__name__)

_client: Redis | None = None


async def get_redis_client() -> Redis | None:
    global _client
    url = redis_url()
    if not url:
        return None
    if _client is not None:
        return _client
    try:
        from redis.asyncio import Redis

        _client = Redis.from_url(url, decode_responses=True)
        return _client
    except Exception as exc:
        logger.warning("Redis unavailable: %s", exc)
        return None


async def close_redis_client() -> None:
    global _client
    if _client is None:
        return
    try:
        await _client.aclose()
    except Exception:
        pass
    _client = None


async def publish_guild_sync_message(guild_id: str) -> None:
    client = await get_redis_client()
    if client is None:
        return
    try:
        await client.publish(GUILD_SYNC_CHANNEL, guild_id)
    except Exception as exc:
        logger.debug("Redis publish skipped: %s", exc)
        global _client
        _client = None
