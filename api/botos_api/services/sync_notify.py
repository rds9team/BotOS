"""Optional Redis pub/sub to wake Core sync worker immediately."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

GUILD_SYNC_CHANNEL = "botos:guild_sync"


def redis_url() -> str | None:
    url = os.getenv("BOTOS_REDIS_URL", "").strip()
    return url or None


async def publish_guild_sync(guild_id: str) -> None:
    from botos_api.services.redis_client import publish_guild_sync_message

    await publish_guild_sync_message(guild_id)
