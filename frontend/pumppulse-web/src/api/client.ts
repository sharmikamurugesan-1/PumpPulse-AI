import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { resolvePreviewGet } from "./previewAdapter";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

/**
 * True only when deployed as a static bundle without a configured Django API URL.
 * Local Vite dev server proxies `/api` to localhost:8000, so it always uses live mode.
 */
export const IS_STATIC_PREVIEW = !API_BASE && import.meta.env.PROD;

export const TOKEN_STORAGE_KEY = "pumppulse_access_token";
export const REFRESH_STORAGE_KEY = "pumppulse_refresh_token";

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_STORAGE_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, access);
  localStorage.setItem(REFRESH_STORAGE_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  localStorage.removeItem(REFRESH_STORAGE_KEY);
}

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 15000,
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (IS_STATIC_PREVIEW && config.url) {
    const method = (config.method || "get").toLowerCase();
    if (method === "get") {
      config.adapter = async () => ({
        data: resolvePreviewGet(config.url || ""),
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      });
      return config;
    }
    return Promise.reject(
      new Error("Read-only preview mode: set VITE_API_BASE_URL in Vercel to persist changes to Django & PostgreSQL.")
    );
  }
  const token = getAccessToken();
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  try {
    const res = await axios.post(`${API_BASE}/api/v1/auth/token/refresh/`, { refresh });
    const newAccess = res.data?.access;
    const newRefresh = res.data?.refresh || refresh;
    if (newAccess) {
      setTokens(newAccess, newRefresh);
      return newAccess;
    }
    return null;
  } catch {
    clearTokens();
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !original.url?.includes("/auth/token/") &&
      !original.url?.includes("/auth/register/")
    ) {
      original._retry = true;
      if (!refreshPromise) {
        refreshPromise = refreshAccessToken().finally(() => {
          refreshPromise = null;
        });
      }
      const nextToken = await refreshPromise;
      if (nextToken && original.headers) {
        original.headers.Authorization = `Bearer ${nextToken}`;
        return api(original);
      }
      window.dispatchEvent(new Event("pumppulse:unauthorized"));
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: unknown, fallback = "Request failed."): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as Record<string, unknown> | undefined;
    if (!data) return err.message || fallback;
    if (typeof data.details === "string") return data.details;
    if (typeof data.detail === "string") return data.detail;
    if (typeof data.message === "string") return data.message;
    if (data.details && typeof data.details === "object") {
      const entries = Object.entries(data.details as Record<string, unknown>)
        .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
        .join(" | ");
      if (entries) return entries;
    }
    const entries = Object.entries(data)
      .filter(([k]) => k !== "error" && k !== "status_code")
      .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
      .join(" | ");
    if (entries) return entries;
  }
  return err instanceof Error ? err.message : fallback;
}
