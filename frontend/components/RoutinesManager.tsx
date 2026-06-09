"use client";

import { useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import { fetchRoutines, createRoutine, deleteRoutine, runRoutine, updateRoutine } from "@/lib/api";
import type { Routine } from "@/types";

const INTERVAL_OPTS: Record<string, number> = {
  "Every 15 min": 15, "Every 30 min": 30, "Every 1 hour": 60,
  "Every 2 hours": 120, "Every 4 hours": 240, "Every 8 hours": 480,
};

function fmtInterval(minutes: number): string {
  if (minutes < 60) return `Every ${minutes} min`;
  const h = minutes / 60;
  return h === 1 ? "Every 1 hour" : `Every ${h} hours`;
}

function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  const now = new Date();
  const diff = d.getTime() - now.getTime();
  const absDiff = Math.abs(diff);
  let rel = "";
  if (absDiff < 60000) rel = "just now";
  else {
    const mins = Math.floor(absDiff / 60000);
    const hrs = Math.floor(mins / 60);
    const suffix = diff < 0 ? " ago" : "";
    if (hrs > 0) rel = `${hrs}h ${mins % 60}m${suffix}`;
    else rel = `${mins}m${suffix}`;
  }
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `${rel} (${time})`;
}

interface Props {
  onRunRoutine?: (prompt: string) => void;
  apiOk?: boolean | null;
  onCheckApi?: () => void;
}

export default function RoutinesManager({ onRunRoutine, apiOk, onCheckApi }: Props) {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [name, setName] = useState("");
  const [prompt, setPrompt] = useState("");
  const [interval, setInterval] = useState("Every 1 hour");
  const [running, setRunning] = useState<string | null>(null);
  const [expandedResult, setExpandedResult] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editPrompt, setEditPrompt] = useState("");
  const [editInterval, setEditInterval] = useState(60);

  const load = useCallback(async () => {
    try {
      setRoutines(await fetchRoutines());
    } catch {}
  }, []);

  useEffect(() => {
    load();
    const t = window.setInterval(load, 10000);
    return () => window.clearInterval(t);
  }, [load]);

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

  const handleEdit = (r: Routine) => {
    setEditingId(r.id);
    setEditName(r.name);
    setEditPrompt(r.prompt);
    setEditInterval(r.interval_minutes);
  };

  const handleSaveEdit = async (id: string) => {
    await updateRoutine(id, {
      name: editName.trim(),
      prompt: editPrompt.trim(),
      interval_minutes: editInterval,
    });
    setEditingId(null);
    load();
  };

  const handleToggle = async (id: string) => {
    const r = routines.find(x => x.id === id);
    if (!r) return;
    try {
      await updateRoutine(id, { enabled: !r.enabled });
      load();
    } catch {}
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

  return (
    <div style={{ padding: "1.5rem", overflowY: "auto", maxWidth: "50rem" }}>
      <h2 style={{ fontSize: "1.1rem", margin: "0 0 1rem" }}>⏰ Routines</h2>

      {apiOk === false && (
        <div
          style={{
            padding: "0.75rem 1rem",
            marginBottom: "1rem",
            borderRadius: "var(--radius)",
            background: "oklch(0.7 0.15 25 / 0.1)",
            border: `1px solid oklch(0.7 0.15 25 / 0.2)`,
            fontSize: "0.8rem",
            color: "var(--destructive)",
            textAlign: "center",
          }}
        >
          ⚠ Server offline. Check that the API is running on port 8000.
          <button
            onClick={onCheckApi}
            style={{
              marginLeft: "0.5rem",
              padding: "0.2rem 0.5rem",
              borderRadius: "0.3rem",
              border: "1px solid oklch(0.7 0.15 25 / 0.3)",
              background: "transparent",
              color: "var(--destructive)",
              cursor: "pointer",
              fontSize: "0.75rem",
            }}
          >
            Retry
          </button>
        </div>
      )}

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

      {/* All routines */}
      {routines.length === 0 && (
        <p style={{ fontSize: "0.85rem", color: "var(--sidebar-muted)", textAlign: "center", padding: "2rem" }}>
          No routines yet. Create one above.
        </p>
      )}
      {routines.map((r) => {
        const isActive = r.enabled !== false;
        return (
        <div key={r.id} style={{
          background: "var(--tool-bg)", padding: "0.75rem 1rem", borderRadius: "0.5rem",
          border: "1px solid var(--border)", marginBottom: "0.75rem",
          opacity: isActive ? 1 : 0.55,
        }}>
          {editingId === r.id ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <input
                  type="text" value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  style={{
                    flex: 1, padding: "0.35rem 0.5rem", borderRadius: "0.3rem",
                    border: "1px solid var(--border)", background: "#1a1a1a",
                    color: "#eee", fontSize: "0.85rem",
                  }}
                />
                <select
                  value={editInterval}
                  onChange={(e) => setEditInterval(Number(e.target.value))}
                  style={{
                    padding: "0.35rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                    background: "#1a1a1a", color: "#eee", fontSize: "0.8rem",
                  }}
                >
                  {Object.entries(INTERVAL_OPTS).map(([k, v]) => (
                    <option key={k} value={v}>{k}</option>
                  ))}
                </select>
              </div>
              <textarea
                value={editPrompt}
                onChange={(e) => setEditPrompt(e.target.value)} rows={4}
                style={{
                  width: "100%", padding: "0.4rem 0.6rem", marginBottom: "0.5rem",
                  borderRadius: "0.3rem", border: "1px solid var(--border)",
                  background: "#1a1a1a", color: "#eee", fontSize: "0.85rem", resize: "vertical",
                }}
              />
              <div style={{ display: "flex", gap: "0.4rem", justifyContent: "flex-end" }}>
                <button onClick={() => setEditingId(null)}
                  style={{
                    padding: "0.3rem 0.8rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                    background: "transparent", color: "#aaa", cursor: "pointer", fontSize: "0.78rem",
                  }}
                >
                  Cancel
                </button>
                <button onClick={() => handleSaveEdit(r.id)}
                  style={{
                    padding: "0.3rem 0.8rem", borderRadius: "0.3rem", border: "none",
                    background: "#5b9aff", color: "#fff", cursor: "pointer", fontSize: "0.78rem",
                  }}
                >
                  Save
                </button>
              </div>
            </div>
          ) : (
            <>
              {/* Header row */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.4rem" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", minWidth: 0 }}>
                  <button
                    onClick={() => handleToggle(r.id)}
                    title={isActive ? "Disable" : "Enable"}
                    style={{
                      width: 28,
                      height: 16,
                      borderRadius: "8px",
                      border: "none",
                      background: isActive ? "#22c55e" : "var(--border)",
                      cursor: "pointer",
                      position: "relative",
                      transition: "background 0.2s",
                      flexShrink: 0,
                      padding: 0,
                    }}
                  >
                    <span style={{
                      position: "absolute",
                      top: 2,
                      left: isActive ? 14 : 2,
                      width: 12,
                      height: 12,
                      borderRadius: "50%",
                      background: "#fff",
                      transition: "left 0.2s",
                    }} />
                  </button>
                  <strong style={{ fontSize: "0.9rem", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                    {r.name}
                  </strong>
                </div>
                <div style={{ display: "flex", gap: "0.4rem", flexShrink: 0 }}>
                  <button
                    onClick={() => handleEdit(r)}
                    style={{
                      padding: "0.25rem 0.6rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                      background: "transparent", color: "#aaa", cursor: "pointer",
                      fontSize: "0.78rem",
                    }}
                  >
                    ✏️
                  </button>
                  <button
                    onClick={() => handleRun(r.id)} disabled={running === r.id || !isActive}
                    style={{
                      padding: "0.25rem 0.6rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                      background: "transparent", color: "#eee", cursor: running === r.id || !isActive ? "default" : "pointer",
                      fontSize: "0.78rem", opacity: running === r.id || !isActive ? 0.5 : 1,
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
                  <button
                    onClick={() => { setName(r.name); setPrompt(r.prompt); setInterval(fmtInterval(r.interval_minutes)); }}
                    title="Clone to new routine"
                    style={{
                      padding: "0.25rem 0.5rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                      background: "transparent", color: "#aaa", cursor: "pointer",
                      fontSize: "0.78rem",
                    }}
                  >
                    📋
                  </button>
                </div>
              </div>

              {/* Meta row */}
              <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", fontSize: "0.75rem", color: "var(--sidebar-muted)", marginBottom: "0.3rem" }}>
                <span>{fmtInterval(r.interval_minutes)}</span>
                <span>Last: {r.last_run ? fmtTime(r.last_run) : "never"}</span>
                <span>Next: {r.next_run ? fmtTime(r.next_run) : "not scheduled"}</span>
                {!isActive && <span style={{ color: "#ff5a5a" }}>Disabled</span>}
              </div>

              {/* Prompt preview */}
              <p style={{ fontSize: "0.78rem", color: "var(--sidebar-muted)", margin: "0.2rem 0" }}>
                📝 {r.prompt.slice(0, 120)}{r.prompt.length > 120 ? "..." : ""}
              </p>
            </>
          )}

          {/* Results toggle */}
          {r.results?.length > 0 && (
            <>
              <button
                onClick={() => setExpandedResult(expandedResult === r.id ? null : r.id)}
                style={{
                  background: "transparent", border: "none", color: "#5b9aff",
                  cursor: "pointer", fontSize: "0.78rem", padding: 0, marginTop: "0.2rem",
                }}
              >
                {expandedResult === r.id ? "▲ Hide results" : `▼ ${r.results.length} result(s)`}
              </button>
              {expandedResult === r.id && (
                <div style={{ marginTop: "0.5rem", fontSize: "0.8rem", color: "#aaa" }}>
                  {r.results.slice(-3).reverse().map((res, i) => (
                    <div key={i} style={{ marginBottom: "0.5rem", padding: "0.5rem", background: "#1a1a1a", borderRadius: "0.3rem" }}>
                      <p style={{ margin: "0 0 0.3rem", fontSize: "0.75rem", color: "var(--sidebar-muted)" }}>
                        {res.ran_at?.slice(0, 16)}
                        {res.session_id && (
                          <Link
                            to={`/chat?s=${res.session_id}`}
                            onClick={(e) => e.stopPropagation()}
                            style={{ marginLeft: "0.5rem", color: "#5b9aff", textDecoration: "none", cursor: "pointer" }}
                          >
                            🔗 Session
                          </Link>
                        )}
                      </p>
                      <p style={{ margin: 0 }}>{res.summary?.slice(0, 300)}</p>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
        );
      })}


    </div>
  );
}
