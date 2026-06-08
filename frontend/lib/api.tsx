import type { SessionSummary, ModelInfo, Routine, RoutineSuggestion } from "@/types";

const API = "/api";

function dispatchApi(ok: boolean) {
  window.dispatchEvent(new CustomEvent("api-status", { detail: { ok } }));
}

export function listenApiStatus(cb: (ok: boolean) => void) {
  const handler = (e: Event) => cb((e as CustomEvent).detail.ok);
  window.addEventListener("api-status", handler);
  return () => window.removeEventListener("api-status", handler);
}

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) { dispatchApi(false); throw new Error(`API error: ${r.status}`); }
  return r.json();
}

async function apiVoid(url: string, init?: RequestInit): Promise<void> {
  const r = await fetch(url, init);
  if (!r.ok) { dispatchApi(false); throw new Error(`API error: ${r.status}`); }
}

export async function fetchModels(): Promise<{ models: ModelInfo[]; last_model: string }> {
  return apiFetch(`${API}/models`);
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
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(session),
  });
  if (!r.ok) dispatchApi(false);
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
