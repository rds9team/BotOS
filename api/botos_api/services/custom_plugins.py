"""Build and validate user-authored plugin manifests."""

from __future__ import annotations

import uuid
from typing import Any

from botos_core.sandbox.runner import SandboxRunner
from botos_core.validation import is_valid_slash_command_name, validate_plugin_manifest_data


def validate_custom_generated_code(generated_code: str) -> None:
    result = SandboxRunner().validate_python_source(generated_code)
    if not result.ok:
        raise ValueError(result.error or "Invalid generated_code")


def build_custom_plugin_manifest(
    *,
    name: str,
    command_name: str,
    command_description: str,
    generated_code: str,
    workspace: dict[str, Any] | None = None,
    author_id: str | None = None,
) -> dict[str, Any]:
    if not is_valid_slash_command_name(command_name):
        msg = f"Invalid command name: {command_name!r}"
        raise ValueError(msg)
    if not generated_code.strip():
        msg = "generated_code must not be empty"
        raise ValueError(msg)
    validate_custom_generated_code(generated_code)
    handler = "on_command_" + command_name.replace("-", "_")
    if f"async def {handler}" not in generated_code:
        msg = f"generated_code must define async def {handler}(ctx)"
        raise ValueError(msg)

    plugin_id = f"custom.{uuid.uuid4().hex[:12]}"
    manifest: dict[str, Any] = {
        "id": plugin_id,
        "name": name[:100],
        "version": "0.0.1",
        "description": command_description[:500],
        "type": "blockly",
        "is_public": False,
        "author_id": author_id,
        "entrypoint": {
            "engine": "blockly",
            "workspace": workspace or {},
            "generated_code": generated_code,
        },
        "permissions": [],
        "commands": [
            {
                "name": command_name,
                "description": command_description[:100] or command_name,
            }
        ],
        "events": [],
        "config_schema": {},
    }
    errors = validate_plugin_manifest_data(manifest)
    if errors:
        raise ValueError("; ".join(errors))
    return manifest
