import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  IS_STATIC_PREVIEW,
  api,
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from "../api/client";
import { PREVIEW_USER } from "../api/previewAdapter";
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

const AUTO_LOGIN_USERNAME = (import.meta.env.VITE_AUTO_LOGIN_USERNAME || "").trim();
const AUTO_LOGIN_PASSWORD = import.meta.env.VITE_AUTO_LOGIN_PASSWORD || "";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  authError: string | null;
  autoLoginEnabled: boolean;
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
  const [authError, setAuthError] = useState<string | null>(null);
  const autoLoginEnabled = Boolean(AUTO_LOGIN_USERNAME && AUTO_LOGIN_PASSWORD);

  const performAutoLogin = useCallback(async () => {
    if (!autoLoginEnabled) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.post<{ access: string; refresh: string }>("/api/v1/auth/token/", {
        username: AUTO_LOGIN_USERNAME,
        password: AUTO_LOGIN_PASSWORD,
      });
      setTokens(res.data.access, res.data.refresh);
      const me = await api.get<UserProfile>("/api/v1/auth/me/");
      setUser(me.data);
      setAuthError(null);
    } catch {
      clearTokens();
      setUser(null);
      setAuthError(
        "Could not connect to the backend workspace automatically. Ensure Django is running on port 8000."
      );
    } finally {
      setLoading(false);
    }
  }, [autoLoginEnabled]);

  const refreshProfile = useCallback(async () => {
    if (IS_STATIC_PREVIEW) {
      setUser(PREVIEW_USER);
      setAuthError(null);
      setLoading(false);
      return;
    }
    const token = getAccessToken();
    if (!token) {
      await performAutoLogin();
      return;
    }
    try {
      const res = await api.get<UserProfile>("/api/v1/auth/me/");
      setUser(res.data);
      setAuthError(null);
      setLoading(false);
    } catch {
      clearTokens();
      await performAutoLogin();
    }
  }, [performAutoLogin]);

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
      value={{
        user,
        loading,
        authError,
        autoLoginEnabled,
        login,
        register,
        logout,
        refreshProfile,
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
