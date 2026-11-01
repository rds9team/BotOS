"""Load enabled plugin manifests for a guild from shared DB."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from botos_api.db.models import GuildPlugin, GuildSyncRequest, Plugin
from botos_api.db.session import get_engine

logger = logging.getLogger(__name__)

MAX_SYNC_ATTEMPTS = 8
SYNC_BACKOFF_BASE_SECONDS = 2
SYNC_BACKOFF_MAX_SECONDS = 300


async def get_enabled_plugin_manifests(guild_id: str) -> list[dict[str, Any]]:
    engine = get_engine()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        result = await session.execute(
            select(GuildPlugin, Plugin)
            .join(Plugin, Plugin.id == GuildPlugin.plugin_id)
            .where(
                GuildPlugin.guild_id == guild_id,
                GuildPlugin.is_enabled.is_(True),
            )
        )
        manifests: list[dict[str, Any]] = []
        for row, plugin in result.all():
            if plugin is None:
                continue
            manifest = dict(plugin.manifest or {})
            entrypoint = (plugin.content or {}).get("entrypoint")
            if entrypoint:
                manifest["entrypoint"] = entrypoint
            manifest["plugin_config"] = dict(row.config or {})
            manifests.append(manifest)
        return manifests


async def pop_pending_sync_jobs() -> list[tuple[str, int]]:
    """Claim due guild sync jobs. Returns (guild_id, retry_count before this attempt)."""
    now = datetime.now(tz=UTC)
    engine = get_engine()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        rows = (
            await session.scalars(
                select(GuildSyncRequest).where(
                    or_(
                        GuildSyncRequest.next_attempt_at.is_(None),
                        GuildSyncRequest.next_attempt_at <= now,
                    )
                )
            )
        ).all()
        jobs = [(row.guild_id, int(row.retry_count)) for row in rows]
        for row in rows:
            await session.delete(row)
        await session.commit()
        return jobs


async def pop_pending_sync_guild_ids() -> list[str]:
    jobs = await pop_pending_sync_jobs()
    return [guild_id for guild_id, _ in jobs]


async def requeue_sync_with_backoff(guild_id: str, *, previous_retries: int) -> bool:
    attempt = previous_retries + 1
    if attempt >= MAX_SYNC_ATTEMPTS:
        logger.error(
            "Abandoning guild sync for %s after %d failed attempts",
            guild_id,
            attempt,
        )
        return False
    delay = min(SYNC_BACKOFF_MAX_SECONDS, SYNC_BACKOFF_BASE_SECONDS**attempt)
    next_at = datetime.now(tz=UTC) + timedelta(seconds=delay)
    engine = get_engine()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        existing = await session.get(GuildSyncRequest, guild_id)
        if existing is None:
            session.add(
                GuildSyncRequest(
                    guild_id=guild_id,
                    retry_count=attempt,
                    next_attempt_at=next_at,
                )
            )
        else:
            existing.retry_count = attempt
            existing.next_attempt_at = next_at
        await session.commit()
    logger.warning(
        "Re-queued guild sync for %s in %ss (attempt %d)",
        guild_id,
        delay,
        attempt,
    )
    return True
