"""Discord guild helpers shared by guild routes."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from botos_api.auth.discord_oauth import fetch_user_guilds
from botos_api.db.models import UserOAuthToken


def filter_manageable_guilds(raw_guilds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    manageable: list[dict[str, Any]] = []
    for guild in raw_guilds:
        permissions = int(guild.get("permissions", 0))
        if permissions & 0x20:
            manageable.append(
                {
                    "id": str(guild.get("id")),
                    "name": str(guild.get("name", "")),
                    "icon": guild.get("icon"),
                }
            )
    return manageable


async def manageable_guilds_for_user(session: AsyncSession, user_id: str) -> list[dict[str, Any]]:
    token_row = await session.get(UserOAuthToken, user_id)
    if token_row is None:
        return []
    raw = await fetch_user_guilds(token_row.access_token)
    return filter_manageable_guilds(raw)
