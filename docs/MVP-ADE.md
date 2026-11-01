## OAuth (A)

1. `GET /api/auth/discord/login` → `{authorize_url}`
2. Browser → Discord → callback `GET /api/auth/discord/callback?code=&state=`
3. Response JSON: `{access_token, token_type, guilds, user}`
4. API calls: `Authorization: Bearer <jwt>`

## Install plugin + sync (E)

```http
POST /api/guilds/{guild_id}/plugins/botos.standard.ping
Authorization: Bearer <jwt>
Content-Type: application/json

{"guild_name": "My Server"}
```

```http
POST /api/guilds/{guild_id}/plugins/{plugin_id}/enable
POST /api/guilds/{guild_id}/plugins/{plugin_id}/disable
DELETE /api/guilds/{guild_id}/plugins/{plugin_id}
POST /api/guilds/{guild_id}/sync
```

Core worker polls `guild_sync_requests`, loads enabled manifests from DB, runs `bot.tree.sync(guild=...)`. Failures use exponential backoff (max 8 attempts); optional `BOTOS_REDIS_URL` pub/sub wakes the worker immediately.

```http
POST /api/guilds/{guild_id}/plugins/custom
```

Body: `name`, `command_name`, `generated_code`, optional `workspace` (Blockly JSON placeholder).

Public store: `GET /api/plugins/store` (no auth).

## Ping plugin (D)

`plugins/standard/ping/ping.botos.json` includes `generated_code` with `on_command_ping`.
