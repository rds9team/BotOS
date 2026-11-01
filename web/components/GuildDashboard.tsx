"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { RotateCw, LogIn, Puzzle, Plus } from "lucide-react";
import {
  BotOSApiError,
  fetchGuildOverview,
  installGuildPlugin,
  requestGuildSync,
  type GuildPluginRow,
  type GuildSummary,
} from "@/lib/botos-api";
import { useBotOSAuth } from "@/components/BotOSAuthProvider";

function guildIconUrl(guild: GuildSummary): string | null {
  if (!guild.icon) return null;
  return `https://cdn.discordapp.com/icons/${guild.id}/${guild.icon}.png?size=64`;
}

export function GuildDashboard() {
  const { user, loading: authLoading, needsLogin, login, error: authError } = useBotOSAuth();
  const [guilds, setGuilds] = useState<GuildSummary[]>([]);
  const [pluginsByGuild, setPluginsByGuild] = useState<Map<string, GuildPluginRow[]>>(new Map());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const overview = await fetchGuildOverview();
    setGuilds(overview.guilds);
    setPluginsByGuild(new Map(Object.entries(overview.plugins_by_guild ?? {})));
  }, []);

  const syncAllGuilds = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const overview = await fetchGuildOverview();
      setGuilds(overview.guilds);
      setPluginsByGuild(new Map(Object.entries(overview.plugins_by_guild ?? {})));
      await Promise.all(overview.guilds.map((g) => requestGuildSync(g.id)));
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "同期キュー投入に失敗しました");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (authLoading || needsLogin) return;
    load().catch((e) => {
      setError(e instanceof Error ? e.message : "読み込みに失敗しました");
    });
  }, [authLoading, needsLogin, load]);

  async function installPing(guild: GuildSummary) {
    setBusy(true);
    setError(null);
    try {
      await installGuildPlugin(guild.id, "botos.standard.ping", guild.name);
      const overview = await fetchGuildOverview();
      setGuilds(overview.guilds);
      setPluginsByGuild(new Map(Object.entries(overview.plugins_by_guild ?? {})));
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "導入に失敗しました");
    } finally {
      setBusy(false);
    }
  }

  if (authLoading) {
    return (
      <p className="text-sm text-neutral-500" role="status">
        認証状態を確認しています…
      </p>
    );
  }

  if (needsLogin) {
    return (
      <div className="max-w-lg space-y-4">
        <h1 className="text-base font-medium text-neutral-900 dark:text-neutral-100">Discord でログイン</h1>
        <p className="text-sm text-neutral-600 dark:text-neutral-400">
          管理しているサーバー一覧と Bot の導入状況を表示するには Discord アカウントが必要です。
        </p>
        {(authError || error) && (
          <p className="text-sm text-red-600 dark:text-red-400">{authError || error}</p>
        )}
        <button
          type="button"
          onClick={() => login().catch((e) => setError(e.message))}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-[#5865f2] hover:bg-[#4752c4] text-white text-sm font-medium"
        >
          <LogIn className="w-4 h-4" />
          Discord でログイン
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-neutral-200 dark:border-neutral-800">
        <div>
          <h1 className="text-base font-medium tracking-tight text-neutral-900 dark:text-neutral-100">
            あなたのサーバー
          </h1>
          {user && (
            <p className="text-xs text-neutral-500 mt-1">ログイン中: {user.username}</p>
          )}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => syncAllGuilds().catch((e) => setError(e.message))}
            className="flex items-center gap-1 px-2.5 py-1 rounded border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-xs text-neutral-600 dark:text-neutral-300 hover:bg-neutral-50 dark:hover:bg-neutral-700"
          >
            <RotateCw className="w-3 h-3" />
            Discord 同期
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => load().catch((e) => setError(e.message))}
            className="flex items-center gap-1 px-2.5 py-1 rounded border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-xs text-neutral-600 dark:text-neutral-300 hover:bg-neutral-50 dark:hover:bg-neutral-700"
          >
            <RotateCw className="w-3 h-3" />
            再読み込み
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      {!guilds.length ? (
        <p className="text-sm text-neutral-500">管理権限のあるサーバーが見つかりませんでした。</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {guilds.map((guild) => {
            const plugins = pluginsByGuild.get(guild.id) ?? [];
            const installed = plugins.length > 0;
            const iconUrl = guildIconUrl(guild);
            return (
              <article
                key={guild.id}
                className="rounded-lg border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-[#111215] p-4 flex flex-col gap-3"
              >
                <div className="flex items-center gap-3">
                  {iconUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={iconUrl} alt="" className="w-10 h-10 rounded-full" loading="lazy" decoding="async" />
                  ) : (
                    <div className="w-10 h-10 rounded-full bg-[#5865f2]/20 flex items-center justify-center text-sm font-semibold text-[#5865f2]">
                      {(guild.name || "?").slice(0, 1)}
                    </div>
                  )}
                  <div className="min-w-0">
                    <div className="text-sm font-medium truncate">{guild.name || "(名称未設定)"}</div>
                    <div className="text-[11px] font-mono text-neutral-500 truncate">{guild.id}</div>
                  </div>
                </div>
                <div className="text-xs text-neutral-600 dark:text-neutral-400">
                  {installed
                    ? `Bot 導入済み · プラグイン ${plugins.length} 件`
                    : "Bot 未導入 · まず Ping プラグインを登録してください"}
                </div>
                <div className="flex flex-wrap gap-2 mt-auto">
                  {installed ? (
                    <Link
                      href={`/plugins?guild=${encodeURIComponent(guild.id)}`}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#5865f2] hover:bg-[#4752c4] text-white text-xs font-medium"
                    >
                      <Puzzle className="w-3 h-3" />
                      管理する
                    </Link>
                  ) : (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => installPing(guild)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#5865f2] hover:bg-[#4752c4] text-white text-xs font-medium disabled:opacity-50"
                    >
                      <Plus className="w-3 h-3" />
                      導入する
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
