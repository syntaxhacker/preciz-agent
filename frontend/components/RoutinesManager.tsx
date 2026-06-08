"use client";

import { useState, useEffect, useCallback } from "react";
import { fetchRoutines, createRoutine, deleteRoutine, runRoutine } from "@/lib/api";
import type { Routine } from "@/types";

const INTERVAL_OPTS: Record<string, number> = {
  "Every 15 min": 15, "Every 30 min": 30, "Every 1 hour": 60,
  "Every 2 hours": 120, "Every 4 hours": 240, "Every 8 hours": 480,
};

interface Props {
  onRunRoutine?: (prompt: string) => void;
}

export default function RoutinesManager({ onRunRoutine }: Props) {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [name, setName] = useState("");
  const [prompt, setPrompt] = useState("");
  const [interval, setInterval] = useState("Every 1 hour");
  const [running, setRunning] = useState<string | null>(null);
  const [expandedResult, setExpandedResult] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setRoutines(await fetchRoutines());
    } catch {}
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async () => {
    if (!name.trim() || !prompt.trim()) return;
    await createRoutine({
      name: name.trim(),
      prompt: prompt.trim(),
      interval_minutes: INTERVAL_OPTS[interval] || 60,
    });
    setName("");
    setPrompt("");
    load();
  };

  const handleDelete = async (id: string) => {
    await deleteRoutine(id);
    load();
  };

  const handleRun = async (id: string) => {
    const r = routines.find(r => r.id === id);
    if (!r) return;
    if (onRunRoutine) {
      onRunRoutine(r.prompt);
    } else {
      setRunning(id);
      try {
        await runRoutine(id);
        load();
      } catch {}
      setRunning(null);
    }
  };

  const active = routines.filter((r) => r.enabled !== false);
  const disabled = routines.filter((r) => r.enabled === false);

  return (
    <div style={{ padding: "1.5rem", overflowY: "auto", maxWidth: "50rem" }}>
      <h2 style={{ fontSize: "1.1rem", margin: "0 0 1rem" }}>⏰ Routines</h2>

      {/* Create form */}
      <div style={{ background: "var(--tool-bg)", padding: "1rem", borderRadius: "0.5rem", border: "1px solid var(--border)", marginBottom: "1.5rem" }}>
        <h3 style={{ fontSize: "0.9rem", margin: "0 0 0.75rem", color: "#ccc" }}>New Routine</h3>
        <input
          type="text" placeholder="Name" value={name}
          onChange={(e) => setName(e.target.value)}
          style={{
            width: "100%", padding: "0.4rem 0.6rem", marginBottom: "0.5rem",
            borderRadius: "0.3rem", border: "1px solid var(--border)",
            background: "#1a1a1a", color: "#eee", fontSize: "0.85rem",
          }}
        />
        <textarea
          placeholder="Prompt/Instructions" value={prompt}
          onChange={(e) => setPrompt(e.target.value)} rows={3}
          style={{
            width: "100%", padding: "0.4rem 0.6rem", marginBottom: "0.5rem",
            borderRadius: "0.3rem", border: "1px solid var(--border)",
            background: "#1a1a1a", color: "#eee", fontSize: "0.85rem", resize: "vertical",
          }}
        />
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
          <select
            value={interval} onChange={(e) => setInterval(e.target.value)}
            style={{
              padding: "0.35rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
              background: "#1a1a1a", color: "#eee", fontSize: "0.8rem",
            }}
          >
            {Object.keys(INTERVAL_OPTS).map((k) => <option key={k}>{k}</option>)}
          </select>
          <button
            onClick={handleCreate}
            style={{
              padding: "0.35rem 1rem", borderRadius: "0.3rem", border: "none",
              background: "#5b9aff", color: "#fff", cursor: "pointer", fontSize: "0.85rem",
            }}
          >
            Create Routine
          </button>
        </div>
      </div>

      {/* Active routines */}
      {active.map((r) => (
        <div key={r.id} style={{
          background: "var(--tool-bg)", padding: "0.75rem 1rem", borderRadius: "0.5rem",
          border: "1px solid var(--border)", marginBottom: "0.75rem",
        }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.3rem" }}>
            <strong style={{ fontSize: "0.9rem" }}>{r.name}</strong>
            <div style={{ display: "flex", gap: "0.4rem" }}>
              <button
                onClick={() => handleRun(r.id)} disabled={running === r.id}
                style={{
                  padding: "0.25rem 0.6rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                  background: "transparent", color: "#eee", cursor: "pointer", fontSize: "0.78rem",
                }}
              >
                {running === r.id ? "⏳..." : "▶ Run Now"}
              </button>
              <button
                onClick={() => handleDelete(r.id)}
                style={{
                  padding: "0.25rem 0.6rem", borderRadius: "0.3rem", border: "1px solid transparent",
                  background: "transparent", color: "#ff5a5a", cursor: "pointer", fontSize: "0.78rem",
                }}
              >
                🗑
              </button>
            </div>
          </div>
          <p style={{ fontSize: "0.78rem", color: "var(--sidebar-muted)", margin: "0.2rem 0" }}>
            📝 {r.prompt.slice(0, 80)}{r.prompt.length > 80 ? "..." : ""}
          </p>
          {r.last_run && (
            <p style={{ fontSize: "0.75rem", color: "var(--sidebar-muted)", margin: "0.2rem 0" }}>
              Last run: {r.last_run.slice(0, 16)}
            </p>
          )}
          {r.results?.length > 0 && (
            <>
              <button
                onClick={() => setExpandedResult(expandedResult === r.id ? null : r.id)}
                style={{
                  background: "transparent", border: "none", color: "#5b9aff",
                  cursor: "pointer", fontSize: "0.78rem", padding: 0,
                }}
              >
                {expandedResult === r.id ? "▲ Hide results" : `▼ ${r.results.length} result(s)`}
              </button>
              {expandedResult === r.id && (
                <div style={{ marginTop: "0.5rem", fontSize: "0.8rem", color: "#aaa" }}>
                  {r.results.slice(-3).reverse().map((res, i) => (
                    <div key={i} style={{ marginBottom: "0.5rem", padding: "0.5rem", background: "#1a1a1a", borderRadius: "0.3rem" }}>
                      <p style={{ margin: "0 0 0.3rem", fontSize: "0.75rem", color: "var(--sidebar-muted)" }}>{res.ran_at?.slice(0, 16)}</p>
                      <p style={{ margin: 0 }}>{res.summary?.slice(0, 300)}</p>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      ))}

      {/* Disabled routines */}
      {disabled.length > 0 && (
        <details style={{ marginTop: "1rem" }}>
          <summary style={{ cursor: "pointer", color: "var(--sidebar-muted)", fontSize: "0.85rem" }}>
            Disabled routines ({disabled.length})
          </summary>
          {disabled.map((r) => (
            <div key={r.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.3rem 0" }}>
              <span style={{ fontSize: "0.8rem", color: "var(--sidebar-muted)" }}>{r.name}</span>
              <button onClick={() => handleDelete(r.id)} style={{ background: "transparent", border: "none", color: "#ff5a5a", cursor: "pointer", fontSize: "0.78rem" }}>
                🗑
              </button>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
