"""Guild plugin lifecycle: install, enable/disable, uninstall, sync queue, collisions."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from botos_api.auth.jwt_tokens import create_access_token
from botos_api.db.models import User, UserOAuthToken
from botos_api.db.session import get_engine
from botos_api.main import create_app
from botos_api.services.guild_plugins import install_guild_plugin
from botos_core.guild_state import pop_pending_sync_guild_ids
from botos_core.plugin_manager import PluginManager

GUILD_ID = "123456789012345678"
USER_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


async def _seed_user() -> str:
    factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    async with factory() as session:
        session.add(
            User(
                id=USER_ID,
                discord_id="987654321098765432",
                username="guild-admin",
                avatar_url=None,
            )
        )
        session.add(UserOAuthToken(user_id=USER_ID, access_token="test-discord-token"))
        await session.commit()
    return create_access_token(user_id=USER_ID, discord_id="987654321098765432")


def _manageable_guilds(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
    return [{"id": GUILD_ID, "name": "Test Guild", "icon": None, "permissions": 0x20}]


@pytest.fixture
def authed_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "botos_api.routes.guilds.fetch_user_guilds",
        AsyncMock(side_effect=_manageable_guilds),
    )
    with TestClient(create_app()) as client:
        token = asyncio.run(_seed_user())
        client.headers.update({"Authorization": f"Bearer {token}"})
        yield client


def test_install_and_sync_queue(authed_client: TestClient) -> None:
    res = authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping",
        json={"guild_name": "Test Guild"},
    )
    assert res.status_code == 200, res.text
    pending = asyncio.run(pop_pending_sync_guild_ids())
    assert GUILD_ID in pending


def test_manual_sync_queues(authed_client: TestClient) -> None:
    authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping",
        json={"guild_name": "Test Guild"},
    )
    asyncio.run(pop_pending_sync_guild_ids())
    res = authed_client.post(f"/api/guilds/{GUILD_ID}/sync")
    assert res.status_code == 200
    assert res.json()["status"] == "queued"
    pending = asyncio.run(pop_pending_sync_guild_ids())
    assert GUILD_ID in pending


def test_disable_and_enable(authed_client: TestClient) -> None:
    authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping",
        json={"guild_name": "Test Guild"},
    )
    asyncio.run(pop_pending_sync_guild_ids())
    disable = authed_client.post(f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping/disable")
    assert disable.status_code == 200
    listing = authed_client.get(f"/api/guilds/{GUILD_ID}/plugins")
    assert listing.json()["plugins"][0]["is_enabled"] is False
    enable = authed_client.post(f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping/enable")
    assert enable.status_code == 200
    listing2 = authed_client.get(f"/api/guilds/{GUILD_ID}/plugins")
    assert listing2.json()["plugins"][0]["is_enabled"] is True


def test_uninstall_removes_plugin(authed_client: TestClient) -> None:
    authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping",
        json={"guild_name": "Test Guild"},
    )
    asyncio.run(pop_pending_sync_guild_ids())
    res = authed_client.delete(f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping")
    assert res.status_code == 200
    listing = authed_client.get(f"/api/guilds/{GUILD_ID}/plugins")
    assert listing.json()["plugins"] == []


def test_command_collision_on_install(authed_client: TestClient) -> None:
    authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.ping",
        json={"guild_name": "Test Guild"},
    )
    asyncio.run(pop_pending_sync_guild_ids())
    duplicate = {
        "id": "test.duplicate.ping",
        "name": "Dup",
        "version": "1.0.0",
        "type": "blockly",
        "commands": [{"name": "ping", "description": "dup"}],
        "events": [],
        "permissions": [],
        "entrypoint": {"generated_code": ""},
    }

    async def install_dup() -> None:
        factory = async_sessionmaker(get_engine(), expire_on_commit=False)
        async with factory() as session:
            await install_guild_plugin(
                session,
                guild_id=GUILD_ID,
                plugin_id="test.duplicate.ping",
                manifest=duplicate,
                guild_name="Test Guild",
            )
            await session.commit()

    with pytest.raises(ValueError, match="collision"):
        asyncio.run(install_dup())

    manager = PluginManager()
    manager.discover_standard_plugins()
    dice = manager.get("botos.standard.dice")
    assert dice is not None
    res = authed_client.post(
        f"/api/guilds/{GUILD_ID}/plugins/botos.standard.dice",
        json={"guild_name": "Test Guild"},
    )
    assert res.status_code == 200
