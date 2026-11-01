"use client";

import { useEffect, useState } from "react";
import { apiFetch, publicApiFetch, type CatalogPlugin } from "@/lib/botos-api";

export default function StorePage() {
  const [plugins, setPlugins] = useState<CatalogPlugin[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    publicApiFetch<{ plugins: CatalogPlugin[] }>("/api/plugins/store")
      .then((payload) => setPlugins(payload.plugins ?? []))
      .catch((e) => setError(e instanceof Error ? e.message : "読み込み失敗"));
  }, []);

  return (
    <div className="max-w-3xl space-y-4">
      <div>
        <h1 className="text-base font-medium">プラグインストア（公開）</h1>
        <p className="text-xs text-neutral-500 mt-1">
          ログイン不要の一覧です。導入は各サーバーのプラグイン画面から行います（有料 PL は未実装）。
        </p>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <ul className="divide-y divide-neutral-200 dark:divide-neutral-800 rounded border border-neutral-200 dark:border-neutral-800">
        {!plugins.length ? (
          <li className="px-3 py-4 text-sm text-neutral-500">公開プラグインがありません。</li>
        ) : (
          plugins.map((p) => (
            <li key={p.id} className="px-3 py-3">
              <div className="font-medium text-sm">{p.name}</div>
              <div className="text-xs font-mono text-neutral-500">{p.id}</div>
              {p.description && <p className="text-xs text-neutral-600 mt-1">{p.description}</p>}
            </li>
          ))
        )}
      </ul>
    </div>
  );
}
