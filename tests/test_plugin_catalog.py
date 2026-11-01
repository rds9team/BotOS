"""Plugin catalog API tests."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from botos_api.auth.jwt_tokens import create_access_token
from botos_api.db.models import User
from botos_api.db.session import get_engine
from botos_api.main import create_app


def test_plugin_catalog_requires_auth() -> None:
    with TestClient(create_app()) as client:
        res = client.get("/api/plugins")
        assert res.status_code == 401


def test_plugin_catalog_lists_standard_plugins() -> None:
    async def seed_user() -> None:
        factory = async_sessionmaker(get_engine(), expire_on_commit=False)
        async with factory() as session:
            session.add(User(id="user-1", discord_id="123", username="tester", avatar_url=None))
            await session.commit()

    with TestClient(create_app()) as client:
        asyncio.run(seed_user())
        token = create_access_token(user_id="user-1", discord_id="123")
        res = client.get("/api/plugins", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        payload = res.json()
        ids = {p["id"] for p in payload["plugins"]}
        assert "botos.standard.ping" in ids
