import type { SessionSummary, ModelInfo, Routine, RoutineSuggestion } from "@/types";

const API = "/api";

export async function fetchModels(): Promise<{ models: ModelInfo[]; last_model: string }> {
  const r = await fetch(`${API}/models`);
  if (!r.ok) throw new Error("Failed to fetch models");
  return r.json();
}

export async function fetchSessions(): Promise<SessionSummary[]> {
  const r = await fetch(`${API}/sessions`);
  if (!r.ok) throw new Error("Failed to fetch sessions");
  const data = await r.json();
  return data.sessions;
}

export async function fetchSession(id: string): Promise<any> {
  const r = await fetch(`${API}/sessions/${id}`);
  if (!r.ok) throw new Error("Session not found");
  return r.json();
}

export async function saveSession(session: any): Promise<{ ok: boolean; routine_suggestion?: RoutineSuggestion }> {
  const r = await fetch(`${API}/sessions/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(session),
  });
  return r.json();
}

export async function deleteSession(id: string): Promise<void> {
  await fetch(`${API}/sessions/${id}`, { method: "DELETE" });
}

export async function deleteSessions(ids: string[]): Promise<void> {
  await fetch(`${API}/sessions/delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
}

export async function fetchRoutines(): Promise<Routine[]> {
  const r = await fetch(`${API}/routines`);
  if (!r.ok) throw new Error("Failed to fetch routines");
  const data = await r.json();
  return data.routines;
}

export async function createRoutine(data: { name: string; prompt: string; interval_minutes: number }): Promise<Routine> {
  const r = await fetch(`${API}/routines`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!r.ok) throw new Error("Failed to create routine");
  return r.json();
}

export async function deleteRoutine(id: string): Promise<void> {
  await fetch(`${API}/routines/${id}`, { method: "DELETE" });
}

export async function runRoutine(id: string, model?: string): Promise<any> {
  const r = await fetch(`${API}/routines/${id}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model }),
  });
  if (!r.ok) throw new Error("Failed to run routine");
  return r.json();
}

export async function suggestRoutinePrompt(id: string): Promise<{ prompt: string }> {
  const r = await fetch(`${API}/sessions/${id}/suggest-prompt`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  if (!r.ok) throw new Error("Failed to suggest prompt");
  return r.json();
}

export async function healthCheck(): Promise<{ status: string; searxng: boolean }> {
  const r = await fetch(`${API}/health`);
  if (!r.ok) return { status: "error", searxng: false };
  return r.json();
}
