"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  BotOSApiError,
  discordLoginUrl,
  fetchMe,
  getStoredToken,
  intakeTokenFromHash,
  setStoredToken,
  type BotOSUser,
} from "@/lib/botos-api";

type AuthContextValue = {
  user: BotOSUser | null;
  loading: boolean;
  needsLogin: boolean;
  error: string | null;
  login: () => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function BotOSAuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<BotOSUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setError(null);
    if (!getStoredToken()) {
      setUser(null);
      return;
    }
    try {
      setUser(await fetchMe());
    } catch (e) {
      setUser(null);
      if (e instanceof BotOSApiError && (e.status === 401 || e.status === 403)) {
        setStoredToken(null);
      } else if (e instanceof Error) {
        setError(e.message);
      }
    }
  }, []);

  useEffect(() => {
    intakeTokenFromHash();
    refresh().finally(() => setLoading(false));
  }, [refresh]);

  const login = useCallback(async () => {
    setError(null);
    const url = await discordLoginUrl("web");
    window.location.href = url;
  }, []);

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      needsLogin: !loading && !user,
      error,
      login,
      logout,
      refresh,
    }),
    [user, loading, error, login, logout, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useBotOSAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useBotOSAuth must be used within BotOSAuthProvider");
  return ctx;
}
