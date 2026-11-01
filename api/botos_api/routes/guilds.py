"""Guild and plugin HTTP API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from botos_api.auth.deps import AuthenticatedUser, get_current_user
from botos_api.auth.discord_oauth import fetch_user_guilds
from botos_api.db.models import UserOAuthToken
from botos_api.db.session import get_session
from botos_api.services.custom_plugins import build_custom_plugin_manifest
from botos_api.services.guild_access import manageable_guilds_for_user
from botos_api.services.guild_plugins import (
    install_guild_plugin,
    list_guild_plugins,
    list_plugins_by_guild_ids,
    notify_sync_queue,
    request_guild_sync,
    set_guild_plugin_enabled,
    uninstall_guild_plugin,
)
from botos_api.validation import validate_guild_id_param, validate_plugin_id_param
from botos_core.plugin_registry import get_standard_plugin_manager

router = APIRouter(prefix="/api/guilds", tags=["guilds"])


class InstallPluginBody(BaseModel):
    guild_name: str = Field(default="Unknown", max_length=100)


class CustomPluginBody(BaseModel):
    guild_name: str = Field(default="Unknown", max_length=100)
    name: str = Field(min_length=1, max_length=100)
    command_name: str = Field(min_length=1, max_length=32)
    command_description: str = Field(default="Custom command", max_length=100)
    generated_code: str = Field(min_length=1, max_length=8000)
    workspace: dict[str, Any] = Field(default_factory=dict)

    @field_validator("workspace")
    @classmethod
    def workspace_not_huge(cls, value: dict[str, Any]) -> dict[str, Any]:
        import json

        if len(json.dumps(value, default=str)) > 32_000:
            msg = "workspace JSON too large"
            raise ValueError(msg)
        return value


def _http_error(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


async def _user_can_manage_guild(
    session: AsyncSession,
    user: AuthenticatedUser,
    guild_id: str,
) -> bool:
    token_row = await session.get(UserOAuthToken, user.id)
    if token_row is None:
        return False
    guilds = await fetch_user_guilds(token_row.access_token)
    for guild in guilds:
        if str(guild.get("id")) != guild_id:
            continue
        permissions = int(guild.get("permissions", 0))
        return bool(permissions & 0x20)
    return False


async def _require_guild_manager(
    session: AsyncSession,
    user: AuthenticatedUser,
    guild_id: str,
) -> None:
    if err := validate_guild_id_param(guild_id):
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, err)
    if not await _user_can_manage_guild(session, user, guild_id):
        raise _http_error(status.HTTP_403_FORBIDDEN, detail="Forbidden")


@router.get("/")
async def list_guilds(
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, list]:
    manageable = await manageable_guilds_for_user(session, user.id)
    return {"guilds": manageable}


@router.get("/overview")
async def guild_overview(
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    manageable = await manageable_guilds_for_user(session, user.id)
    guild_ids = [g["id"] for g in manageable]
    plugins_by_guild = await list_plugins_by_guild_ids(session, guild_ids)
    return {"guilds": manageable, "plugins_by_guild": plugins_by_guild}


@router.get("/{guild_id}/plugins")
async def list_guild_plugins_route(
    guild_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _require_guild_manager(session, user, guild_id)
    plugins = await list_guild_plugins(session, guild_id)
    return {"guild_id": guild_id, "plugins": plugins}


@router.post("/{guild_id}/sync")
async def request_sync_route(
    guild_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    await request_guild_sync(session, guild_id)
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "queued", "guild_id": guild_id}


@router.post("/{guild_id}/plugins/custom")
async def create_custom_guild_plugin(
    guild_id: str,
    body: CustomPluginBody,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    try:
        manifest = build_custom_plugin_manifest(
            name=body.name,
            command_name=body.command_name,
            command_description=body.command_description,
            generated_code=body.generated_code,
            workspace=body.workspace,
            author_id=user.id,
        )
    except ValueError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    plugin_id = str(manifest["id"])
    try:
        await install_guild_plugin(
            session,
            guild_id=guild_id,
            plugin_id=plugin_id,
            manifest=manifest,
            guild_name=body.guild_name,
        )
    except ValueError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "installed", "guild_id": guild_id, "plugin_id": plugin_id}


@router.post("/{guild_id}/plugins/{plugin_id}")
async def upsert_guild_plugin(
    guild_id: str,
    plugin_id: str,
    body: InstallPluginBody,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    if err := validate_plugin_id_param(plugin_id):
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, err)

    manager = get_standard_plugin_manager()
    found = manager.get(plugin_id)
    if found is None:
        raise _http_error(status.HTTP_404_NOT_FOUND, detail="Plugin not found in catalog")
    manifest = found.raw

    try:
        await install_guild_plugin(
            session,
            guild_id=guild_id,
            plugin_id=plugin_id,
            manifest=manifest,
            guild_name=body.guild_name,
        )
    except ValueError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "installed", "guild_id": guild_id, "plugin_id": plugin_id}


@router.post("/{guild_id}/plugins/{plugin_id}/enable")
async def enable_guild_plugin(
    guild_id: str,
    plugin_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    if err := validate_plugin_id_param(plugin_id):
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, err)
    try:
        await set_guild_plugin_enabled(
            session,
            guild_id=guild_id,
            plugin_id=plugin_id,
            enabled=True,
        )
    except LookupError:
        raise _http_error(status.HTTP_404_NOT_FOUND, detail="Plugin not installed") from None
    except ValueError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "enabled", "guild_id": guild_id, "plugin_id": plugin_id}


@router.post("/{guild_id}/plugins/{plugin_id}/disable")
async def disable_guild_plugin(
    guild_id: str,
    plugin_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    if err := validate_plugin_id_param(plugin_id):
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, err)
    try:
        await set_guild_plugin_enabled(
            session,
            guild_id=guild_id,
            plugin_id=plugin_id,
            enabled=False,
        )
    except LookupError:
        raise _http_error(status.HTTP_404_NOT_FOUND, detail="Plugin not installed") from None
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "disabled", "guild_id": guild_id, "plugin_id": plugin_id}


@router.delete("/{guild_id}/plugins/{plugin_id}")
async def remove_guild_plugin(
    guild_id: str,
    plugin_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await _require_guild_manager(session, user, guild_id)
    if err := validate_plugin_id_param(plugin_id):
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, err)
    try:
        await uninstall_guild_plugin(session, guild_id=guild_id, plugin_id=plugin_id)
    except LookupError:
        raise _http_error(status.HTTP_404_NOT_FOUND, detail="Plugin not installed") from None
    await session.commit()
    await notify_sync_queue(guild_id)
    return {"status": "removed", "guild_id": guild_id, "plugin_id": plugin_id}
