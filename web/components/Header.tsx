"use client";

import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Terminal, LogIn, LogOut } from "lucide-react";
import { useBotOSAuth } from "@/components/BotOSAuthProvider";

export function Header() {
  const { user, needsLogin, login, logout, loading } = useBotOSAuth();

  return (
    <header className="sticky top-0 z-40 w-full border-b border-neutral-200 dark:border-neutral-800/80 bg-white/80 dark:bg-[#090a0c]/80 backdrop-blur-md">
      <div className="flex h-14 items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-md bg-neutral-100 dark:bg-neutral-800 border border-neutral-200 dark:border-neutral-700">
              <Terminal className="w-4 h-4 text-[#5865f2]" />
            </div>
            <span className="font-semibold text-sm tracking-tight text-neutral-900 dark:text-neutral-100">
              BotOS
            </span>
          </Link>
        </div>

        <div className="flex items-center gap-2.5">
          {user && !loading && (
            <span className="hidden sm:inline text-xs text-neutral-500">{user.username}</span>
          )}
          <ThemeToggle />
          {needsLogin ? (
            <button
              type="button"
              onClick={() => login()}
              className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-md bg-[#5865f2] hover:bg-[#4752c4] text-white transition-colors"
            >
              <LogIn className="w-3.5 h-3.5" />
              <span>Discord連携</span>
            </button>
          ) : (
            !loading && (
              <button
                type="button"
                onClick={logout}
                className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-md border border-neutral-300 dark:border-neutral-600 text-neutral-700 dark:text-neutral-300"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>ログアウト</span>
              </button>
            )
          )}
        </div>
      </div>
    </header>
  );
}
