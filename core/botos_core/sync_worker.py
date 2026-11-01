"""Background worker processing guild sync requests from API."""

from __future__ import annotations

import asyncio
import logging

from discord.ext import commands

from botos_core.command_router import PluginCommandRouter
from botos_core.guild_state import (
    get_enabled_plugin_manifests,
    pop_pending_sync_jobs,
    requeue_sync_with_backoff,
)
from botos_core.guild_sync import sync_guild_commands
from botos_core.redis_listener import redis_sync_listener

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 2.0


async def guild_sync_worker(bot: commands.Bot, router: PluginCommandRouter) -> None:
    wake = asyncio.Event()
    listener_task = asyncio.create_task(redis_sync_listener(wake))

    try:
        while not bot.is_closed():
            try:
                if not bot.is_ready():
                    await asyncio.sleep(1)
                    continue

                try:
                    await asyncio.wait_for(wake.wait(), timeout=POLL_INTERVAL_SECONDS)
                except TimeoutError:
                    pass
                wake.clear()

                jobs = await pop_pending_sync_jobs()
                for guild_id, retries in jobs:
                    try:
                        manifests = await get_enabled_plugin_manifests(guild_id)
                        await sync_guild_commands(
                            bot,
                            int(guild_id),
                            manifests,
                            router=router,
                        )
                    except Exception as exc:
                        logger.exception("Guild sync failed for %s: %s", guild_id, exc)
                        await requeue_sync_with_backoff(guild_id, previous_retries=retries)
            except Exception as exc:
                logger.exception("Guild sync worker error: %s", exc)
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
    finally:
        listener_task.cancel()
