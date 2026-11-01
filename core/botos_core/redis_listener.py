"""Listen for Redis guild-sync notifications (optional)."""

from __future__ import annotations

import asyncio
import logging

from botos_api.services.sync_notify import GUILD_SYNC_CHANNEL, redis_url

logger = logging.getLogger(__name__)


async def redis_sync_listener(wake: asyncio.Event) -> None:
    if not redis_url():
        return
    try:
        from redis.asyncio import Redis
    except ImportError:
        logger.warning("BOTOS_REDIS_URL is set but redis package is not installed")
        return

    url = redis_url()
    if not url:
        return

    while True:
        client: Redis | None = None
        try:
            client = Redis.from_url(url, decode_responses=True)
            pubsub = client.pubsub()
            await pubsub.subscribe(GUILD_SYNC_CHANNEL)
            logger.info("Subscribed to Redis channel %s", GUILD_SYNC_CHANNEL)
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                wake.set()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Redis listener error (retry in 5s): %s", exc)
            await asyncio.sleep(5)
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass
