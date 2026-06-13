import type { SessionSummary, ModelInfo, Routine, RoutineSuggestion, User } from "@/types";

const API = "/api";
const TOKEN_KEY = "preciz-token";

function dispatchApi(ok: boolean) {
  window.dispatchEvent(new CustomEvent("api-status", { detail: { ok } }));
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

function authHeaders(): Record<string, string> {
  const token = getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

export function listenApiStatus(cb: (ok: boolean) => void) {
  const handler = (e: Event) => cb((e as CustomEvent).detail.ok);
  window.addEventListener("api-status", handler);
  return () => window.removeEventListener("api-status", handler);
}

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, { ...init, headers: { ...authHeaders(), ...init?.headers } });
  if (!r.ok) { dispatchApi(false); throw new Error(`API error: ${r.status}`); }
  return r.json();
}

async function apiVoid(url: string, init?: RequestInit): Promise<void> {
  const r = await fetch(url, { ...init, headers: { ...authHeaders(), ...init?.headers } });
  if (!r.ok) { dispatchApi(false); throw new Error(`API error: ${r.status}`); }
}

export async function fetchModels(force = false): Promise<{ models: ModelInfo[]; last_model: string }> {
  return apiFetch(`${API}/models${force ? "?force=true" : ""}`);
}

export async function fetchSessions(): Promise<SessionSummary[]> {
  const data = await apiFetch<{ sessions: SessionSummary[] }>(`${API}/sessions`);
  return data.sessions;
}

export async function fetchSession(id: string): Promise<any> {
  return apiFetch(`${API}/sessions/${id}`);
}

export async function saveSession(session: any): Promise<{ ok: boolean; routine_suggestion?: RoutineSuggestion }> {
  const r = await fetch(`${API}/sessions/save`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(session),
  });
  if (!r.ok) {
    dispatchApi(false);
    throw new Error(`Save failed: ${r.status}`);
  }
  return r.json();
}

export async function deleteSession(id: string): Promise<void> {
  await apiVoid(`${API}/sessions/${id}`, { method: "DELETE" });
}

export async function deleteSessions(ids: string[]): Promise<void> {
  await apiVoid(`${API}/sessions/delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
}

export async function fetchRoutines(): Promise<Routine[]> {
  const data = await apiFetch<{ routines: Routine[] }>(`${API}/routines`);
  return data.routines;
}

export async function createRoutine(data: { name: string; prompt: string; interval_minutes: number }): Promise<Routine> {
  return apiFetch(`${API}/routines`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function deleteRoutine(id: string): Promise<void> {
  await apiVoid(`${API}/routines/${id}`, { method: "DELETE" });
}

export async function updateRoutine(id: string, data: { name?: string; prompt?: string; interval_minutes?: number; enabled?: boolean }): Promise<Routine> {
  return apiFetch(`${API}/routines/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function runRoutine(id: string, model?: string): Promise<any> {
  return apiFetch(`${API}/routines/${id}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model }),
  });
}

export async function suggestRoutinePrompt(id: string): Promise<{ prompt: string }> {
  return apiFetch(`${API}/sessions/${id}/suggest-prompt`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
}

export async function healthCheck(): Promise<{ status: string; searxng: boolean }> {
  const r = await fetch(`${API}/health`);
  if (!r.ok) { dispatchApi(false); return { status: "error", searxng: false }; }
  dispatchApi(true);
  return r.json();
}

export async function getRedditStatus(userId: string): Promise<{ connected: boolean }> {
  return apiFetch(`${API}/auth/reddit/status?user_id=${encodeURIComponent(userId)}`);
}

export async function saveRedditCredentials(userId: string, clientId: string, clientSecret: string): Promise<void> {
  await apiVoid(`${API}/auth/reddit/credentials`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId, client_id: clientId, client_secret: clientSecret }),
  });
}

export async function disconnectReddit(userId: string): Promise<void> {
  await apiVoid(`${API}/auth/reddit/disconnect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId }),
  });
}

export function getUserId(): string {
  if (typeof window === "undefined") return "";
  let uid = localStorage.getItem("preciz-user-id");
  if (!uid) {
    uid = crypto.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem("preciz-user-id", uid);
  }
  return uid;
}

export async function getIndmoneyStatus(userId?: string): Promise<{ connected: boolean; valid?: boolean; message?: string }> {
  const qs = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  return apiFetch(`${API}/indmoney/status${qs}`);
}

export async function saveIndmoneyToken(userId: string, accessToken: string): Promise<void> {
  await apiVoid(`${API}/indmoney/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId, access_token: accessToken }),
  });
}

export async function disconnectIndmoney(userId: string): Promise<void> {
  await apiVoid(`${API}/indmoney/disconnect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId }),
  });
}

// ── Upstox ──────────────────────────────────────────────────────────────

export async function getUpstoxStatus(): Promise<{ connected: boolean }> {
  return apiFetch(`${API}/upstox/auth/status`);
}

export async function getUpstoxPrice(symbol: string): Promise<{ symbol: string; price: number | null }> {
  return apiFetch(`${API}/upstox/price/${encodeURIComponent(symbol)}`);
}

export async function getUpstoxQuote(symbol: string): Promise<{ symbol: string; quote: Record<string, any> | null }> {
  return apiFetch(`${API}/upstox/quote/${encodeURIComponent(symbol)}`);
}

export async function getUpstoxFunds(): Promise<Record<string, any>> {
  return apiFetch(`${API}/upstox/funds`);
}

export async function getUpstoxPositions(): Promise<{ data: any[] }> {
  return apiFetch(`${API}/upstox/positions`);
}

export async function getUpstoxIntraday(symbol: string, interval: string = "1"): Promise<{ symbol: string; interval: string; data: any[] }> {
  return apiFetch(`${API}/upstox/intraday/${encodeURIComponent(symbol)}?interval=${interval}`);
}

export async function getUpstoxOptionChain(symbol: string, expiryDate?: string): Promise<{ symbol: string; expiry: string; data: any[] }> {
  const qs = expiryDate ? `?expiry_date=${encodeURIComponent(expiryDate)}` : "";
  return apiFetch(`${API}/upstox/option-chain/${encodeURIComponent(symbol)}${qs}`);
}

export async function loginAPI(username: string, password: string): Promise<{ token: string; username: string; role: string }> {
  const r = await fetch(`${API}/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ error: "Login failed" }));
    throw new Error(err.error || "Login failed");
  }
  return r.json();
}

export async function registerAPI(username: string, password: string): Promise<{ token: string; username: string; role: string }> {
  const r = await fetch(`${API}/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ error: "Registration failed" }));
    throw new Error(err.error || "Registration failed");
  }
  return r.json();
}

export async function verifyToken(token: string): Promise<{ username: string; role: string } | null> {
  try {
    const r = await fetch(`${API}/verify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    if (!r.ok) return null;
    return r.json();
  } catch {
    return null;
  }
}

export async function fetchAuthStatus(): Promise<{ auth_required: boolean; default_username?: string | null }> {
  try {
    const r = await fetch(`${API}/auth/status`);
    if (!r.ok) return { auth_required: true };
    return r.json();
  } catch {
    return { auth_required: true };
  }
}
