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
  error: string | null;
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
  const [error, setError] = useState<string | null>(null);

  const initSession = useCallback(async () => {
    setError(null);
    const token = getAccessToken();
    if (token) {
      try {
        const res = await api.get<UserProfile>("/api/v1/auth/me/");
        setUser(res.data);
        setLoading(false);
        return;
      } catch {
        clearTokens();
      }
    }

    // Automatically request a workspace session (enabled via DJANGO_ALLOW_DEMO_SESSION=true)
    try {
      const res = await api.post<{ user: UserProfile; access: string; refresh: string }>(
        "/api/v1/auth/demo-session/"
      );
      setTokens(res.data.access, res.data.refresh);
      setUser(res.data.user);
    } catch {
      setError("Could not connect to workspace session. Ensure the Django backend is running with DJANGO_ALLOW_DEMO_SESSION=true.");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    initSession();
    const onUnauth = () => {
      clearTokens();
      initSession();
    };
    window.addEventListener("pumppulse:unauthorized", onUnauth);
    return () => window.removeEventListener("pumppulse:unauthorized", onUnauth);
  }, [initSession]);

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
        // Ignore if already expired
      }
    }
    clearTokens();
    setLoading(true);
    await initSession();
  }, [initSession]);

  const isAdmin = !user || user.role === "ADMIN";
  const canWrite = !user || user.role === "ADMIN" || user.role === "OPERATOR";

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        error,
        login,
        register,
        logout,
        refreshProfile: initSession,
        canWrite,
        isAdmin,
      }}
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
