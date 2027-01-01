import axios from "axios";

import { getToken, logout, needsRefresh, setToken } from "../lib/auth";
import { language } from "../lib/i18n";
import { BASE } from "../lib/site";

const baseURL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const api = axios.create({ baseURL });

// ─── Keeping an active session open ──────────────────────────────────────────

let refreshing = false;

/** Renew the token in the background; the current one stays valid meanwhile. */
async function refreshSession(token: string) {
  if (refreshing) return;
  refreshing = true;
  try {
    // Plain axios, so this request doesn't go through the interceptors below
    const response = await axios.post<{ access_token: string }>(`${baseURL}/auth/refresh`, null, {
      headers: { Authorization: `Bearer ${token}` },
    });
    // Unless the user logged out or changed account meanwhile
    if (getToken() === token) setToken(response.data.access_token);
  } catch {
    // Tried again on the next request; the session ends when the token expires
  } finally {
    refreshing = false;
  }
}

api.interceptors.request.use((config) => {
  const token = getToken();
  config.headers["Accept-Language"] = language;

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
    if (needsRefresh(token)) void refreshSession(token);
  }

  return config;
});

// ─── Ended sessions ──────────────────────────────────────────────────────────

api.interceptors.response.use(undefined, (error) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    const token = getToken();
    const sent = error.config?.headers?.Authorization;

    // Not for a wrong password on the login page (no token was sent)
    if (token && sent === `Bearer ${token}`) {
      logout();
      const from = window.location.pathname.slice(BASE.length) + window.location.search;
      window.location.assign(`${BASE}/login?expired=1&next=${encodeURIComponent(from)}`);
    }
  }
  return Promise.reject(error);
});

export default api;
