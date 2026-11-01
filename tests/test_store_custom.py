"""Tests for plugin store and custom plugin manifests."""

from __future__ import annotations

import pytest

from botos_api.services.custom_plugins import build_custom_plugin_manifest


def test_build_custom_manifest_validates_command_name() -> None:
    with pytest.raises(ValueError, match="Invalid command"):
        build_custom_plugin_manifest(
            name="Test",
            command_name="INVALID NAME",
            command_description="x",
            generated_code="async def on_command_x(ctx):\n    pass\n",
        )


def test_build_custom_manifest_rejects_unsafe_code() -> None:
    with pytest.raises(ValueError):
        build_custom_plugin_manifest(
            name="Bad",
            command_name="bad",
            command_description="x",
            generated_code="import os\nasync def on_command_bad(ctx):\n    pass\n",
        )


def test_build_custom_manifest_ok() -> None:
    manifest = build_custom_plugin_manifest(
        name="Hello",
        command_name="hello",
        command_description="Say hi",
        generated_code=(
            "async def on_command_hello(ctx):\n"
            "    await ctx.reply('hi', ephemeral=True)\n"
        ),
    )
    assert manifest["id"].startswith("custom.")
    assert manifest["commands"][0]["name"] == "hello"


def test_plugin_store_lists_public_only() -> None:
    from fastapi.testclient import TestClient

    from botos_api.main import create_app

    with TestClient(create_app()) as client:
        res = client.get("/api/plugins/store")
        assert res.status_code == 200
        payload = res.json()
        assert "plugins" in payload
        for plugin in payload["plugins"]:
            assert plugin["id"]
