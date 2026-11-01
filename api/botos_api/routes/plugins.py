"""Plugin catalog HTTP API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from botos_api.auth.deps import AuthenticatedUser, get_current_user
from botos_api.db.models import Plugin
from botos_api.db.session import get_session

router = APIRouter(prefix="/api/plugins", tags=["plugins"])


@router.get("/store")
async def public_plugin_store(
    session: AsyncSession = Depends(get_session),
) -> dict[str, list[dict[str, Any]]]:
    rows = await session.scalars(
        select(Plugin).where(Plugin.is_public.is_(True)).order_by(Plugin.name)
    )
    plugins: list[dict[str, Any]] = []
    for row in rows:
        manifest = row.manifest if isinstance(row.manifest, dict) else {}
        plugins.append(
            {
                "id": row.id,
                "name": row.name,
                "description": row.description or manifest.get("description"),
                "version": manifest.get("version"),
                "type": row.type,
            }
        )
    return {"plugins": plugins}


@router.get("")
async def list_plugin_catalog(
    _user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, list[dict[str, Any]]]:
    rows = await session.scalars(select(Plugin).order_by(Plugin.name))
    plugins: list[dict[str, Any]] = []
    for row in rows:
        manifest = row.manifest if isinstance(row.manifest, dict) else {}
        plugins.append(
            {
                "id": row.id,
                "name": row.name,
                "description": row.description or manifest.get("description"),
                "version": manifest.get("version"),
                "type": row.type,
                "is_public": row.is_public,
            }
        )
    return {"plugins": plugins}
