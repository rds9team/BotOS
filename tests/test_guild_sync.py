"""Unit tests for guild slash sync logic."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from botos_core.command_router import PluginCommandRouter
from botos_core.guild_sync import sync_guild_commands


@pytest.mark.asyncio
async def test_sync_guild_commands_respects_limit() -> None:
    bot = MagicMock()
    bot.tree.clear_commands = MagicMock()
    bot.tree.add_command = MagicMock()
    bot.tree.sync = AsyncMock(return_value=[])

    manifests = [
        {
            "id": "test.big",
            "commands": [{"name": f"cmd{i}", "description": f"c{i}"} for i in range(31)],
        }
    ]
    router = PluginCommandRouter()
    with pytest.raises(ValueError, match="exceeds command limit"):
        await sync_guild_commands(bot, 123456789012345678, manifests, router=router)
