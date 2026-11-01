"""Sync queue backoff behavior."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from botos_api.db.models import GuildSyncRequest
from botos_api.db.session import get_engine
from botos_api.main import create_app
from botos_core.guild_state import (
    MAX_SYNC_ATTEMPTS,
    pop_pending_sync_jobs,
    requeue_sync_with_backoff,
)


@pytest.mark.asyncio
async def test_backoff_delays_retry_until_due() -> None:
    with TestClient(create_app()):
        factory = async_sessionmaker(get_engine(), expire_on_commit=False)
        async with factory() as session:
            session.add(GuildSyncRequest(guild_id="333456789012345678"))
            await session.commit()

        assert await pop_pending_sync_jobs() == [("333456789012345678", 0)]

        ok = await requeue_sync_with_backoff("333456789012345678", previous_retries=0)
        assert ok is True
        assert await pop_pending_sync_jobs() == []

        async with factory() as session:
            row = await session.get(GuildSyncRequest, "333456789012345678")
            assert row is not None
            assert row.retry_count == 1
            assert row.next_attempt_at is not None


@pytest.mark.asyncio
async def test_backoff_upserts_when_sync_row_already_exists() -> None:
    with TestClient(create_app()):
        factory = async_sessionmaker(get_engine(), expire_on_commit=False)
        async with factory() as session:
            session.add(
                GuildSyncRequest(
                    guild_id="555456789012345678",
                    retry_count=0,
                    next_attempt_at=None,
                )
            )
            await session.commit()

        ok = await requeue_sync_with_backoff("555456789012345678", previous_retries=0)
        assert ok is True

        async with factory() as session:
            rows = (
                await session.scalars(
                    select(GuildSyncRequest).where(
                        GuildSyncRequest.guild_id == "555456789012345678"
                    )
                )
            ).all()
            assert len(rows) == 1
            assert rows[0].retry_count == 1
            assert rows[0].next_attempt_at is not None


@pytest.mark.asyncio
async def test_backoff_abandons_after_max_attempts() -> None:
    with TestClient(create_app()):
        ok = await requeue_sync_with_backoff(
            "444456789012345678",
            previous_retries=MAX_SYNC_ATTEMPTS - 1,
        )
        assert ok is False
        assert await pop_pending_sync_jobs() == []
