import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, clearTokens, getAccessToken, getRefreshToken, setTokens } from "../api/client";
import type { UserProfile } from "../types";

interface RegisterInput {
  username: string;
  email: string;
  password: string;
  password_confirm: string;
  organization_name: string;
  first_name?: string;
  last_name?: string;
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  canWrite: boolean;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshProfile = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<UserProfile>("/api/v1/auth/me/");
      setUser(res.data);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
    const onUnauth = () => {
      clearTokens();
      setUser(null);
    };
    window.addEventListener("pumppulse:unauthorized", onUnauth);
    return () => window.removeEventListener("pumppulse:unauthorized", onUnauth);
  }, [refreshProfile]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.post<{ access: string; refresh: string }>("/api/v1/auth/token/", {
      username,
      password,
    });
    setTokens(res.data.access, res.data.refresh);
    const me = await api.get<UserProfile>("/api/v1/auth/me/");
    setUser(me.data);
  }, []);

  const register = useCallback(async (payload: RegisterInput) => {
    const res = await api.post<{ user: UserProfile; access: string; refresh: string }>(
      "/api/v1/auth/register/",
      payload
    );
    setTokens(res.data.access, res.data.refresh);
    setUser(res.data.user);
  }, []);

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    if (refresh) {
      try {
        await api.post("/api/v1/auth/logout/", { refresh });
      } catch {
        // Proceed with local token cleanup even if token was already expired
      }
    }
    clearTokens();
    setUser(null);
  }, []);

  const isAdmin = user?.role === "ADMIN";
  const canWrite = user?.role === "ADMIN" || user?.role === "OPERATOR";

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, logout, refreshProfile, canWrite, isAdmin }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
