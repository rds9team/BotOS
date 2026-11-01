# BotOS Core

Discord 接続・プラグイン実行・ギルド同期の本体。

## 実行

リポジトリルートから:

```bash
make core
```

`DISCORD_BOT_TOKEN` と API と同じ `DATABASE_URL` が必要。API でプラグインを入れると `guild_sync_requests` に行が入り、Core の `sync_worker` が 2 秒周期で `tree.sync(guild=...)` する。

## 主要モジュール

| ファイル | 役割 |
|----------|------|
| `main.py` | 起動・`/botos_ping`・メンバー参加イベント |
| `plugin_manager.py` | `plugins/standard` の `.botos.json` 読み込み |
| `guild_state.py` | DB から有効プラグイン manifest・同期キュー drain |
| `guild_sync.py` | ギルド単位スラッシュ登録（30 コマンド上限） |
| `sync_worker.py` | API 同期キューのポーリング（失敗時再キュー） |
| `command_router.py` | スラッシュ → サンドボックス |
| `event_dispatch.py` | `on_member_join` 等 |
| `sandbox/runner.py` | ユーザーコード実行（サブプロセス + AST） |

## 拡張時の注意

- Core と API は同一 DB を共有する（SQLite または PostgreSQL）
- プラグインから discord.py を直接触らせない（`docs/sandbox-spec.md`）
