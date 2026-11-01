"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { BotOSApiError, apiFetch } from "@/lib/botos-api";
import { useBotOSAuth } from "@/components/BotOSAuthProvider";

const DEFAULT_CODE = `async def on_command_hello(ctx):
    await ctx.reply("Hello from BotOS!", ephemeral=True)
`;

function NewCommandForm() {
  const params = useSearchParams();
  const guildId = params.get("guild") ?? "";
  const { needsLogin, login } = useBotOSAuth();
  const [name, setName] = useState("My command");
  const [commandName, setCommandName] = useState("hello");
  const [description, setDescription] = useState("カスタムあいさつ");
  const [code, setCode] = useState(DEFAULT_CODE);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    if (!guildId) {
      setError("URL に ?guild=サーバーID を付けてください");
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await apiFetch<{ plugin_id: string }>(
        `/api/guilds/${encodeURIComponent(guildId)}/plugins/custom`,
        {
          method: "POST",
          body: JSON.stringify({
            guild_name: "Guild",
            name,
            command_name: commandName,
            command_description: description,
            generated_code: code,
            workspace: { note: "Blockly workspace JSON will live here in a later phase" },
          }),
        },
      );
      setMessage(`保存しました: ${res.plugin_id} — Core が同期すると /${commandName} が使えます`);
    } catch (e) {
      setError(e instanceof BotOSApiError ? e.message : "保存に失敗しました");
    } finally {
      setBusy(false);
    }
  }

  if (needsLogin) {
    return (
      <button type="button" onClick={() => login()} className="text-sm px-3 py-2 bg-[#5865f2] text-white rounded-md">
        Discord でログイン
      </button>
    );
  }

  return (
    <div className="max-w-3xl space-y-4">
      <div>
        <h1 className="text-base font-medium">コマンドエディタ（ローコード）</h1>
        <p className="text-xs text-neutral-500 mt-1">
          Blockly ブロック UI は次フェーズです。いまは Python スニペットを `.botos.json` として保存します。
        </p>
      </div>
      {!guildId && (
        <p className="text-sm text-amber-600">
          <Link href="/" className="underline">
            サーバー一覧
          </Link>
          から管理 → URL に guild パラメータを付けて開いてください。
        </p>
      )}
      <label className="block text-xs space-y-1">
        <span className="text-neutral-500">プラグイン名</span>
        <input
          className="w-full rounded border border-neutral-300 dark:border-neutral-700 bg-transparent px-2 py-1 text-sm"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <div className="grid sm:grid-cols-2 gap-3">
        <label className="block text-xs space-y-1">
          <span className="text-neutral-500">スラッシュコマンド名</span>
          <input
            className="w-full rounded border border-neutral-300 dark:border-neutral-700 bg-transparent px-2 py-1 text-sm font-mono"
            value={commandName}
            onChange={(e) => setCommandName(e.target.value)}
          />
        </label>
        <label className="block text-xs space-y-1">
          <span className="text-neutral-500">説明</span>
          <input
            className="w-full rounded border border-neutral-300 dark:border-neutral-700 bg-transparent px-2 py-1 text-sm"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
      </div>
      <label className="block text-xs space-y-1">
        <span className="text-neutral-500">generated_code（サンドボックス Python）</span>
        <textarea
          className="w-full h-48 rounded border border-neutral-300 dark:border-neutral-700 bg-neutral-950 text-neutral-100 px-2 py-2 text-xs font-mono"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          spellCheck={false}
        />
      </label>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {message && <p className="text-sm text-emerald-600">{message}</p>}
      <button
        type="button"
        disabled={busy}
        onClick={() => save()}
        className="px-3 py-2 rounded-md bg-[#5865f2] text-white text-sm disabled:opacity-50"
      >
        サーバーに保存して同期キューへ
      </button>
    </div>
  );
}

export default function NewCommandPage() {
  return (
    <Suspense fallback={<p className="text-sm text-neutral-500">読み込み中…</p>}>
      <NewCommandForm />
    </Suspense>
  );
}
