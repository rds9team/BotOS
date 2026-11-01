"""Guild plugin install/list and sync queue."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from botos_api.db.models import Guild, GuildPlugin, GuildSyncRequest, Plugin
from botos_api.db.session import get_engine


async def ensure_guild(session: AsyncSession, guild_id: str, *, name: str = "Unknown") -> Guild:
    guild = await session.get(Guild, guild_id)
    if guild is None:
        guild = Guild(id=guild_id, name=name[:100])
        session.add(guild)
        await session.flush()
    return guild


async def upsert_plugin_record(
    session: AsyncSession,
    *,
    plugin_id: str,
    manifest: dict[str, Any],
) -> Plugin:
    plugin = await session.get(Plugin, plugin_id)
    if plugin is None:
        plugin = Plugin(
            id=plugin_id,
            name=str(manifest.get("name", plugin_id))[:100],
            description=str(manifest.get("description", ""))[:500] or None,
            type=str(manifest.get("type", "blockly")),
            is_public=bool(manifest.get("is_public", False)),
            manifest=manifest,
            content={
                "entrypoint": manifest.get("entrypoint", {}),
            },
        )
        session.add(plugin)
    else:
        plugin.manifest = manifest
        plugin.content = {"entrypoint": manifest.get("entrypoint", {})}
    await session.flush()
    return plugin


async def install_guild_plugin(
    session: AsyncSession,
    *,
    guild_id: str,
    plugin_id: str,
    manifest: dict[str, Any],
    guild_name: str = "Unknown",
) -> GuildPlugin:
    collision = await check_install_command_collisions(
        session,
        guild_id,
        manifest,
        exclude_plugin_id=plugin_id,
    )
    if collision:
        raise ValueError(collision)
    await ensure_guild(session, guild_id, name=guild_name)
    await upsert_plugin_record(session, plugin_id=plugin_id, manifest=manifest)
    row = await session.scalar(
        select(GuildPlugin).where(
            GuildPlugin.guild_id == guild_id,
            GuildPlugin.plugin_id == plugin_id,
        )
    )
    if row is None:
        row = GuildPlugin(
            id=str(uuid.uuid4()),
            guild_id=guild_id,
            plugin_id=plugin_id,
            is_enabled=True,
            config={},
        )
        session.add(row)
    else:
        row.is_enabled = True
    await request_guild_sync(session, guild_id)
    await session.flush()
    return row


async def list_guild_plugins(session: AsyncSession, guild_id: str) -> list[dict[str, Any]]:
    by_guild = await list_plugins_by_guild_ids(session, [guild_id])
    return by_guild.get(guild_id, [])


def _guild_plugin_payload(row: GuildPlugin, plugin: Plugin | None) -> dict[str, Any]:
    return {
        "plugin_id": row.plugin_id,
        "is_enabled": row.is_enabled,
        "name": plugin.name if plugin else row.plugin_id,
    }


async def list_plugins_by_guild_ids(
    session: AsyncSession,
    guild_ids: list[str],
) -> dict[str, list[dict[str, Any]]]:
    if not guild_ids:
        return {}
    result = await session.execute(
        select(GuildPlugin, Plugin)
        .join(Plugin, Plugin.id == GuildPlugin.plugin_id, isouter=True)
        .where(GuildPlugin.guild_id.in_(guild_ids))
    )
    grouped: dict[str, list[dict[str, Any]]] = {gid: [] for gid in guild_ids}
    for row, plugin in result.all():
        grouped.setdefault(row.guild_id, []).append(_guild_plugin_payload(row, plugin))
    return grouped


async def set_guild_plugin_enabled(
    session: AsyncSession,
    *,
    guild_id: str,
    plugin_id: str,
    enabled: bool,
) -> GuildPlugin:
    row = await session.scalar(
        select(GuildPlugin).where(
            GuildPlugin.guild_id == guild_id,
            GuildPlugin.plugin_id == plugin_id,
        )
    )
    if row is None:
        raise LookupError("Plugin not installed for guild")
    if enabled:
        plugin = await session.get(Plugin, plugin_id)
        if plugin is None:
            raise LookupError("Plugin record missing")
        collision = await check_install_command_collisions(
            session,
            guild_id,
            dict(plugin.manifest or {}),
            exclude_plugin_id=plugin_id,
        )
        if collision:
            raise ValueError(collision)
    row.is_enabled = enabled
    await request_guild_sync(session, guild_id)
    await session.flush()
    return row


async def uninstall_guild_plugin(
    session: AsyncSession,
    *,
    guild_id: str,
    plugin_id: str,
) -> None:
    row = await session.scalar(
        select(GuildPlugin).where(
            GuildPlugin.guild_id == guild_id,
            GuildPlugin.plugin_id == plugin_id,
        )
    )
    if row is None:
        raise LookupError("Plugin not installed for guild")
    await session.delete(row)
    await request_guild_sync(session, guild_id)
    await session.flush()


async def request_guild_sync(session: AsyncSession, guild_id: str) -> None:
    existing = await session.get(GuildSyncRequest, guild_id)
    if existing is None:
        session.add(GuildSyncRequest(guild_id=guild_id))
    else:
        existing.next_attempt_at = None
        existing.retry_count = 0
    await session.flush()


async def notify_sync_queue(guild_id: str) -> None:
    from botos_api.services.sync_notify import publish_guild_sync

    await publish_guild_sync(guild_id)


async def enqueue_guild_sync_standalone(guild_id: str) -> None:
    """Enqueue sync outside an API request transaction (legacy alias)."""
    engine = get_engine()
    from sqlalchemy.ext.asyncio import async_sessionmaker

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        await request_guild_sync(session, guild_id)
        await session.commit()


def _command_collision_detail(
    new_manifest: dict[str, Any],
    occupied: dict[str, str],
) -> str | None:
    from botos_core.validation import iter_command_names

    conflicts: list[str] = []
    for name in iter_command_names(new_manifest):
        owner = occupied.get(name)
        if owner:
            conflicts.append(f"/{name} (already used by {owner})")
    if not conflicts:
        return None
    return "Command name collision: " + ", ".join(conflicts)


async def guild_command_owners(
    session: AsyncSession,
    guild_id: str,
    *,
    exclude_plugin_id: str | None = None,
) -> dict[str, str]:
    """Map slash command name -> plugin_id for enabled plugins in a guild."""
    from botos_core.validation import iter_command_names

    rows = await session.scalars(
        select(GuildPlugin).where(
            GuildPlugin.guild_id == guild_id,
            GuildPlugin.is_enabled.is_(True),
        )
    )
    owners: dict[str, str] = {}
    for row in rows:
        if exclude_plugin_id and row.plugin_id == exclude_plugin_id:
            continue
        plugin = await session.get(Plugin, row.plugin_id)
        if plugin is None:
            continue
        manifest = dict(plugin.manifest or {})
        for name in iter_command_names(manifest):
            owners[name] = row.plugin_id
    return owners


async def check_install_command_collisions(
    session: AsyncSession,
    guild_id: str,
    manifest: dict[str, Any],
    *,
    exclude_plugin_id: str | None = None,
) -> str | None:
    occupied = await guild_command_owners(
        session,
        guild_id,
        exclude_plugin_id=exclude_plugin_id,
    )
    return _command_collision_detail(manifest, occupied)
