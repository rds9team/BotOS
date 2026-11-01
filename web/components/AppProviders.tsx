"use client";

import { BotOSAuthProvider } from "@/components/BotOSAuthProvider";

export function AppProviders({ children }: { children: React.ReactNode }) {
  return <BotOSAuthProvider>{children}</BotOSAuthProvider>;
}
