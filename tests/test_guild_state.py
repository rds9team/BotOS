"""Tests for guild_state DB helpers."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from botos_api.db.session import get_engine
from botos_api.main import create_app
from botos_api.services.guild_plugins import (
    install_guild_plugin,
    request_guild_sync,
    set_guild_plugin_enabled,
)
from botos_core.guild_state import get_enabled_plugin_manifests, pop_pending_sync_guild_ids
from botos_core.plugin_manager import PluginManager

GUILD_ID = "223456789012345678"


@pytest.mark.asyncio
async def test_enabled_manifests_and_sync_pop() -> None:
    with TestClient(create_app()):
        manager = PluginManager()
        manager.discover_standard_plugins()
        ping = manager.get("botos.standard.ping")
        assert ping is not None

        factory = async_sessionmaker(get_engine(), expire_on_commit=False)
        async with factory() as session:
            await install_guild_plugin(
                session,
                guild_id=GUILD_ID,
                plugin_id=ping.id,
                manifest=ping.raw,
                guild_name="State Test",
            )
            await request_guild_sync(session, GUILD_ID)
            await session.commit()

        manifests = await get_enabled_plugin_manifests(GUILD_ID)
        assert len(manifests) == 1
        assert manifests[0]["id"] == ping.id

        pending = await pop_pending_sync_guild_ids()
        assert GUILD_ID in pending
        assert await pop_pending_sync_guild_ids() == []

        async with factory() as session:
            await set_guild_plugin_enabled(
                session,
                guild_id=GUILD_ID,
                plugin_id=ping.id,
                enabled=False,
            )
            await session.commit()

        disabled_manifests = await get_enabled_plugin_manifests(GUILD_ID)
        assert disabled_manifests == []
