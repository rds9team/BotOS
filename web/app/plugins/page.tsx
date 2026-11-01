"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Download, RotateCw, Trash2 } from "lucide-react";
import {
  BotOSApiError,
  fetchGuildPlugins,
  fetchGuilds,
  fetchPluginCatalog,
  installGuildPlugin,
  requestGuildSync,
  setGuildPluginEnabled,
  uninstallGuildPlugin,
  type CatalogPlugin,
  type GuildPluginRow,
  type GuildSummary,
} from "@/lib/botos-api";
import { useBotOSAuth } from "@/components/BotOSAuthProvider";

function PluginsPanel() {
  const params = useSearchParams();
  const guildId = params.get("guild");
  const { needsLogin, loading: authLoading, login } = useBotOSAuth();
  const [guild, setGuild] = useState<GuildSummary | null>(null);
  const [installed, setInstalled] = useState<GuildPluginRow[]>([]);
  const [catalog, setCatalog] = useState<CatalogPlugin[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!guildId) return;
    const guilds = await fetchGuilds();
    const match = guilds.find((g) => g.id === guildId) ?? null;
    setGuild(match);
    setInstalled(await fetchGuildPlugins(guildId));
    setCatalog(await fetchPluginCatalog());
  }, [guildId]);

  useEffect(() => {
    if (authLoading || needsLogin || !guildId) return;
    reload().catch((e) => setError(e instanceof Error ? e.message : "読み込み失敗"));
  }, [authLoading, needsLogin, guildId, reload]);

  async function toggleEnabled(pluginId: string, enabled: boolean) {
    if (!guild) return;
    setBusyId(pluginId);
    setError(null);
    try {
      await setGuildPluginEnabled(guild.id, pluginId, enabled);
      setInstalled(await fetchGuildPlugins(guild.id));
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "更新失敗");
    } finally {
      setBusyId(null);
    }
  }

  async function remove(pluginId: string) {
    if (!guild) return;
    setBusyId(pluginId);
    setError(null);
    try {
      await uninstallGuildPlugin(guild.id, pluginId);
      setInstalled(await fetchGuildPlugins(guild.id));
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "削除失敗");
    } finally {
      setBusyId(null);
    }
  }

  async function syncNow() {
    if (!guild) return;
    setBusyId("__sync__");
    setError(null);
    try {
      await requestGuildSync(guild.id);
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "同期キュー投入失敗");
    } finally {
      setBusyId(null);
    }
  }

  async function install(pluginId: string) {
    if (!guild) return;
    setBusyId(pluginId);
    setError(null);
    try {
      await installGuildPlugin(guild.id, pluginId, guild.name);
      setInstalled(await fetchGuildPlugins(guild.id));
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "インストール失敗");
    } finally {
      setBusyId(null);
    }
  }

  if (authLoading) {
    return <p className="text-sm text-neutral-500">読み込み中…</p>;
  }

  if (needsLogin) {
    return (
      <div className="space-y-3">
        <p className="text-sm text-neutral-600 dark:text-neutral-400">ログインが必要です。</p>
        <button
          type="button"
          onClick={() => login()}
          className="px-3 py-2 rounded-md bg-[#5865f2] text-white text-sm"
        >
          Discord でログイン
        </button>
      </div>
    );
  }

  if (!guildId) {
    return (
      <p className="text-sm text-neutral-500">
        サーバーを選んでください。{" "}
        <Link href="/" className="text-[#5865f2] hover:underline">
          サーバー一覧へ
        </Link>
      </p>
    );
  }

  const installedIds = new Set(installed.map((p) => p.plugin_id));

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center gap-2 text-sm">
        <Link href="/" className="inline-flex items-center gap-1 text-neutral-500 hover:text-neutral-800 dark:hover:text-neutral-200">
          <ArrowLeft className="w-3.5 h-3.5" />
          戻る
        </Link>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-base font-medium text-neutral-900 dark:text-neutral-100">
            {guild?.name ?? "サーバー"} のプラグイン
          </h1>
          <p className="text-xs text-neutral-500 font-mono mt-1">{guildId}</p>
        </div>
        <button
          type="button"
          disabled={busyId === "__sync__"}
          onClick={() => syncNow()}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-neutral-300 dark:border-neutral-600 text-xs"
        >
          <RotateCw className="w-3 h-3" />
          Discord 同期
        </button>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <section className="space-y-2">
        <h2 className="text-xs font-mono uppercase tracking-wider text-neutral-500">インストール済み</h2>
        {!installed.length ? (
          <p className="text-sm text-neutral-500">まだありません。</p>
        ) : (
          <ul className="divide-y divide-neutral-200 dark:divide-neutral-800 rounded border border-neutral-200 dark:border-neutral-800">
            {installed.map((p) => (
              <li key={p.plugin_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                <span>{p.name}</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={busyId === p.plugin_id}
                    onClick={() => toggleEnabled(p.plugin_id, !p.is_enabled)}
                    className="text-xs px-2 py-0.5 rounded border border-neutral-300 dark:border-neutral-600"
                  >
                    {p.is_enabled ? "無効化" : "有効化"}
                  </button>
                  <button
                    type="button"
                    disabled={busyId === p.plugin_id}
                    onClick={() => remove(p.plugin_id)}
                    className="text-xs px-2 py-0.5 rounded border border-red-300 dark:border-red-800 text-red-700 dark:text-red-400 inline-flex items-center gap-1"
                  >
                    <Trash2 className="w-3 h-3" />
                    削除
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="text-xs font-mono uppercase tracking-wider text-neutral-500">カタログ</h2>
        <ul className="divide-y divide-neutral-200 dark:divide-neutral-800 rounded border border-neutral-200 dark:border-neutral-800">
          {catalog.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
              <div className="min-w-0">
                <div className="font-medium truncate">{p.name}</div>
                {p.description && (
                  <div className="text-xs text-neutral-500 truncate">{p.description}</div>
                )}
              </div>
              {installedIds.has(p.id) ? (
                <span className="text-xs text-emerald-600 shrink-0">導入済み</span>
              ) : (
                <button
                  type="button"
                  disabled={busyId === p.id || !guild}
                  onClick={() => install(p.id)}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded border border-neutral-300 dark:border-neutral-600 text-xs shrink-0 disabled:opacity-50"
                >
                  <Download className="w-3 h-3" />
                  追加
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export default function PluginsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-neutral-500">読み込み中…</p>}>
      <PluginsPanel />
    </Suspense>
  );
}
