"use client";

import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { fetchRoutines, createRoutine, deleteRoutine, runRoutine, updateRoutine } from "@/lib/api";
import type { Routine } from "@/types";

const INTERVAL_OPTS: Record<string, number> = {
  "15 min": 15, "30 min": 30, "1 hour": 60,
  "2 hours": 120, "4 hours": 240, "8 hours": 480,
};

function fmtInterval(minutes: number): string {
  if (minutes < 60) return `Every ${minutes}min`;
  const h = minutes / 60;
  return h === 1 ? "Every 1h" : `Every ${h}h`;
}

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  if (isNaN(diff)) return 'just now';
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

function fmtNext(iso: string | null, lastRun: string | null): string {
  if (!iso) return "—";
  const diff = new Date(iso).getTime() - Date.now();
  if (diff < 0) return lastRun ? "ready" : "—";
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "soon";
  if (mins < 60) return `in ${mins}m`;
  const hrs = Math.floor(mins / 60);
  return `in ${hrs}h`;
}

interface Props {
  onRunRoutine?: (prompt: string) => void;
  apiOk?: boolean | null;
  onCheckApi?: () => void;
}

type SortKey = "name" | "interval_minutes" | "last_run" | "next_run" | "results";

export default function RoutinesManager({ onRunRoutine, apiOk, onCheckApi }: Props) {
  const navigate = useNavigate();
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [newName, setNewName] = useState("");
  const [newPrompt, setNewPrompt] = useState("");
  const [newInterval, setNewInterval] = useState("1 hour");
  const [showForm, setShowForm] = useState(false);
  const [running, setRunning] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [menuId, setMenuId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editPrompt, setEditPrompt] = useState("");
  const [editInterval, setEditInterval] = useState(60);
  const [searchQuery, setSearchQuery] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("last_run");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const menuRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      setRoutines(await fetchRoutines());
    } catch {}
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuId(null);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const handleCreate = async () => {
    if (!newName.trim() || !newPrompt.trim() || creating) return;
    setCreating(true);
    try {
      await createRoutine({
        name: newName.trim(),
        prompt: newPrompt.trim(),
        interval_minutes: INTERVAL_OPTS[newInterval] || 60,
      });
      setNewName("");
      setNewPrompt("");
      setShowForm(false);
      load();
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string) => {
    await deleteRoutine(id);
    setMenuId(null);
    load();
  };

  const handleEdit = (r: Routine) => {
    setEditingId(r.id);
    setEditName(r.name);
    setEditPrompt(r.prompt);
    setEditInterval(r.interval_minutes);
    setMenuId(null);
  };

  const handleSaveEdit = async (id: string) => {
    try {
      await updateRoutine(id, {
        name: editName.trim(),
        prompt: editPrompt.trim(),
        interval_minutes: editInterval,
      });
      setEditingId(null);
      load();
    } catch (e) {
      console.error('Failed to save routine:', e);
    }
  };

  const handleToggle = async (id: string) => {
    const r = routines.find(x => x.id === id);
    if (!r) return;
    try {
      await updateRoutine(id, { enabled: !r.enabled });
      setMenuId(null);
      load();
    } catch {}
  };

  const handleRun = async (id: string) => {
    const r = routines.find(x => x.id === id);
    if (!r) return;
    if (onRunRoutine) {
      onRunRoutine(r.prompt);
    } else {
      setRunning(id);
      try {
        await runRoutine(id);
        load();
      } catch (e) {
        console.error('Failed to run routine:', e);
      }
      setRunning(null);
    }
    setMenuId(null);
  };

  const handleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir(d => d === "asc" ? "desc" : "asc");
    } else {
      setSortKey(key);
      setSortDir(key === "name" ? "asc" : "desc");
    }
  };

  const sortArrow = (key: SortKey) => {
    if (sortKey !== key) return "";
    return sortDir === "asc" ? " ▲" : " ▼";
  };

  const filtered = useMemo(() => {
    const q = searchQuery.toLowerCase().trim();
    let list = routines;
    if (q) {
      list = list.filter(r =>
        r.name.toLowerCase().includes(q) ||
        r.prompt.toLowerCase().includes(q)
      );
    }
    const sorted = [...list].sort((a, b) => {
      let cmp = 0;
      if (sortKey === "name") cmp = a.name.localeCompare(b.name);
      else if (sortKey === "interval_minutes") cmp = a.interval_minutes - b.interval_minutes;
      else if (sortKey === "last_run") cmp = (a.last_run || "").localeCompare(b.last_run || "");
      else if (sortKey === "next_run") cmp = (a.next_run || "").localeCompare(b.next_run || "");
      else if (sortKey === "results") cmp = (a.results?.length || 0) - (b.results?.length || 0);
      return sortDir === "asc" ? cmp : -cmp;
    });
    return sorted;
  }, [routines, searchQuery, sortKey, sortDir]);

  const iconBtn = useCallback((onClick: (e: React.MouseEvent) => void, label: string, title: string) => (
    <button
      onClick={onClick}
      title={title}
      style={{
        background: "transparent", border: "none", color: "var(--muted-foreground)",
        cursor: "pointer", padding: "0.2rem 0.35rem", borderRadius: "0.25rem",
        fontSize: "0.85rem", lineHeight: 1,
        transition: "color 0.15s, background 0.15s",
      }}
      onMouseEnter={(e) => { e.currentTarget.style.color = "var(--foreground)"; e.currentTarget.style.background = "var(--accent)"; }}
      onMouseLeave={(e) => { e.currentTarget.style.color = "var(--muted-foreground)"; e.currentTarget.style.background = "transparent"; }}
    >
      {label}
    </button>
  ), []);

  const downloadSummary = (r: Routine) => {
    const last = r.results?.[r.results.length - 1];
    if (!last?.summary) return;
    const blob = new Blob([last.summary], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${r.name.replace(/[^a-zA-Z0-9]/g, "_")}.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setMenuId(null);
  };

  const colHeader = (key: SortKey, label: string) => (
    <span
      onClick={() => handleSort(key)}
      style={{
        cursor: "pointer", userSelect: "none",
        color: sortKey === key ? "var(--foreground)" : undefined,
        transition: "color 0.1s",
      }}
    >
      {label}{sortArrow(key)}
    </span>
  );

  return (
    <div style={{ padding: "0 1.5rem", overflowY: "auto", flex: 1 }}>
      {/* Header */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        padding: "0.75rem 0", borderBottom: "1px solid var(--border)",
        position: "sticky", top: 0, background: "var(--background)", zIndex: 10,
        gap: "0.75rem",
      }}>
        <span style={{ fontSize: "0.85rem", fontWeight: 600, color: "var(--foreground)", flexShrink: 0 }}>
          ⏰ Routines <span style={{ fontWeight: 400, color: "var(--muted-foreground)" }}>({routines.length})</span>
        </span>
        <input
          type="text" placeholder="Search..." value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          style={{
            flex: 1, maxWidth: "20rem", padding: "0.3rem 0.5rem", borderRadius: "0.25rem",
            border: "1px solid var(--border)", background: "var(--card)",
            color: "var(--foreground)", fontSize: "0.78rem", outline: "none",
          }}
        />
        {!showForm && (
          <button
            onClick={() => setShowForm(true)}
            style={{
              background: "transparent", border: "none", color: "var(--muted-foreground)",
              cursor: "pointer", fontSize: "0.78rem", padding: "0.3rem 0.5rem",
              borderRadius: "0.25rem", transition: "color 0.15s", flexShrink: 0,
            }}
            onMouseEnter={(e) => e.currentTarget.style.color = "var(--foreground)"}
            onMouseLeave={(e) => e.currentTarget.style.color = "var(--muted-foreground)"}
          >
            + New
          </button>
        )}
      </div>

      {/* Inline create form */}
      {showForm && (
        <div style={{
          display: "flex", gap: "0.4rem", alignItems: "center",
          padding: "0.6rem 0", borderBottom: "1px solid var(--border)",
          flexWrap: "wrap",
        }}>
          <input
            type="text" placeholder="Name" value={newName}
            onChange={(e) => setNewName(e.target.value)}
            style={{
              flex: 1, minWidth: 120, padding: "0.3rem 0.5rem", borderRadius: "0.25rem",
              border: "1px solid var(--border)", background: "var(--card)",
              color: "var(--foreground)", fontSize: "0.78rem", outline: "none",
            }}
          />
          <input
            type="text" placeholder="Prompt" value={newPrompt}
            onChange={(e) => setNewPrompt(e.target.value)}
            style={{
              flex: 2, minWidth: 200, padding: "0.3rem 0.5rem", borderRadius: "0.25rem",
              border: "1px solid var(--border)", background: "var(--card)",
              color: "var(--foreground)", fontSize: "0.78rem", outline: "none",
            }}
          />
          <select
            value={newInterval} onChange={(e) => setNewInterval(e.target.value)}
            style={{
              padding: "0.3rem 0.4rem", borderRadius: "0.25rem", border: "1px solid var(--border)",
              background: "var(--card)", color: "var(--foreground)", fontSize: "0.78rem",
              outline: "none",
            }}
          >
            {Object.keys(INTERVAL_OPTS).map((k) => <option key={k}>{k}</option>)}
          </select>
          <button
            disabled={creating}
            onClick={handleCreate}
            style={{
              padding: "0.3rem 0.6rem", borderRadius: "0.25rem", border: "none",
              background: creating ? "var(--muted)" : "var(--foreground)",
              color: "var(--background)",
              cursor: creating ? "not-allowed" : "pointer", fontSize: "0.78rem", fontWeight: 500,
            }}
          >
            {creating ? "Creating..." : "Create"}
          </button>
          <button
            onClick={() => setShowForm(false)}
            style={{
              background: "transparent", border: "none", color: "var(--muted-foreground)",
              cursor: "pointer", fontSize: "0.85rem", padding: "0.2rem",
            }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Column headers */}
      <div style={{
        display: "grid", gridTemplateColumns: "1.5rem 1.5fr 1fr 1.2fr 1.2fr 12rem",
        gap: "0.5rem", padding: "0.4rem 0", fontSize: "0.68rem",
        color: "var(--muted-foreground)", textTransform: "uppercase",
        letterSpacing: "0.05em", borderBottom: "1px solid var(--border)",
      }}>
        <span />
        {colHeader("name", "Name")}
        {colHeader("interval_minutes", "Schedule")}
        {colHeader("last_run", "Last Run")}
        {colHeader("next_run", "Upcoming")}
        <span style={{ textAlign: "right" }}>Actions</span>
      </div>

      {/* Rows */}
      {filtered.length === 0 && (
        <div style={{ textAlign: "center", padding: "3rem", color: "var(--muted-foreground)", fontSize: "0.8rem" }}>
          {searchQuery ? "No matching routines." : "No routines yet. Click [+ New] to create one."}
        </div>
      )}
      {filtered.map((r) => {
        const isActive = r.enabled !== false;
        const isRunning = running === r.id;
        const isExpanded = expandedId === r.id;
        const lastResult = r.results?.slice(-1)[0];
        const hasValidLast = lastResult && lastResult.summary && lastResult.summary.length > 20;

        return (
          <div key={r.id}>
            {/* Main row */}
            <div
              onClick={() => setExpandedId(isExpanded ? null : r.id)}
              style={{
                display: "grid", gridTemplateColumns: "1.5rem 1.5fr 1fr 1.2fr 1.2fr 12rem",
                gap: "0.5rem", padding: "0.5rem 0", alignItems: "center",
                borderBottom: "1px solid var(--border)",
                cursor: "pointer", transition: "background 0.1s",
                fontSize: "0.78rem",
                opacity: isActive || isRunning ? 1 : 0.4,
              }}
              onMouseEnter={(e) => { if (editingId !== r.id) e.currentTarget.style.background = "var(--accent)"; }}
              onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}
            >
              {/* Status */}
              <span style={{
                color: isRunning ? "var(--green)" : isActive ? "var(--green)" : "var(--muted-foreground)",
                fontSize: "0.65rem", textAlign: "center",
              }}>
                {isRunning ? "○" : isActive ? "●" : "—"}
              </span>

              {/* Name */}
              <span style={{
                color: isActive ? "var(--foreground)" : "var(--muted-foreground)",
                fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
              }}>
                {r.name}
              </span>

              {/* Schedule */}
              <span style={{ color: "var(--muted-foreground)", fontSize: "0.72rem" }}>
                {fmtInterval(r.interval_minutes)}
              </span>

              {/* Last run */}
              <span style={{ color: "var(--muted-foreground)", fontSize: "0.72rem", display: "flex", alignItems: "center", gap: "0.3rem" }}>
                {r.last_run ? (
                  <>
                    {hasValidLast ? (
                      <span style={{ color: "var(--green)", fontSize: "0.6rem" }}>✅</span>
                    ) : (
                      <span style={{ color: "var(--destructive)", fontSize: "0.6rem" }}>❌</span>
                    )}
                    {timeAgo(r.last_run)}
                  </>
                ) : (
                  <span style={{ opacity: 0.5 }}>—</span>
                )}
              </span>

              {/* Upcoming */}
              <span style={{
                color: !isActive ? "var(--muted-foreground)" : !r.next_run ? "var(--muted-foreground)" : "var(--foreground)",
                fontSize: "0.72rem",
              }}>
                {!isActive ? "disabled" : fmtNext(r.next_run, r.last_run)}
              </span>

              {/* Actions inline */}
              <div style={{ display: "flex", gap: "0.15rem", justifyContent: "flex-end", alignItems: "center" }}>
                {iconBtn((e) => { e.stopPropagation(); handleRun(r.id); },
                  isRunning ? "⏳" : (r.results?.length || 0) > 0 ? "↻" : "▶", "Run now")}
                {iconBtn((e) => { e.stopPropagation(); handleEdit(r); }, "✏️", "Edit")}
                {iconBtn((e) => { e.stopPropagation(); handleToggle(r.id); },
                  isActive ? "⏸" : "▶", isActive ? "Disable" : "Enable")}
                {iconBtn((e) => { e.stopPropagation(); handleDelete(r.id); }, "🗑", "Delete")}

                <div style={{ position: "relative" }}>
                  {iconBtn(
                    (e) => { e.stopPropagation(); setMenuId(menuId === r.id ? null : r.id); },
                    "⋮", "More"
                  )}
                  {menuId === r.id && (
                    <div
                      ref={menuRef}
                      style={{
                        position: "absolute", right: 0, top: "100%", zIndex: 50,
                        background: "var(--card)", border: "1px solid var(--border)",
                        borderRadius: "0.35rem", boxShadow: "var(--shadow-float)",
                        minWidth: 150, padding: "0.25rem 0", fontSize: "0.78rem",
                      }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <MenuItem onClick={() => { setExpandedId(isExpanded ? null : r.id); setMenuId(null); }}>
                        {isExpanded ? "▲ Collapse runs" : "▼ Show runs"}
                      </MenuItem>
                      {lastResult?.session_id && (
                        <Link
                          to={`/chat?s=${lastResult.session_id}`}
                          onClick={() => setMenuId(null)}
                          style={{ display: "block", padding: "0.35rem 0.75rem", color: "var(--muted-foreground)", textDecoration: "none" }}
                          onMouseEnter={(e) => e.currentTarget.style.background = "var(--accent)"}
                          onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}
                        >
                          🔗 Latest session
                        </Link>
                      )}
                      {lastResult?.summary && (
                        <MenuItem onClick={() => downloadSummary(r)}>📥 Download summary</MenuItem>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Runs inline (when expanded) */}
            {isExpanded && r.results?.length > 0 && (
              <div style={{
                borderBottom: "1px solid var(--border)",
                padding: "0.25rem 0 0.25rem 2rem",
              }}>
                {r.results.slice(-5).reverse().map((res, i) => (
                  <div
                    key={res.session_id || res.ran_at || i}
                    style={{
                      display: "flex", alignItems: "center", gap: "0.35rem",
                      padding: "0.2rem 0", fontSize: "0.72rem", color: "var(--muted-foreground)",
                      cursor: res.session_id ? "pointer" : "default",
                    }}
                    onClick={() => {
                      if (res.session_id) {
                        navigate(`/chat?s=${res.session_id}`);
                      }
                    }}
                  >
                    <span style={{ color: (res.summary && res.summary.length > 20) ? "var(--green)" : "var(--destructive)", fontSize: "0.6rem" }}>
                      {(res.summary && res.summary.length > 20) ? "●" : "✕"}
                    </span>
                    <span style={{ flexShrink: 0 }}>{res.ran_at ? timeAgo(res.ran_at) : "?"}</span>
                    <span style={{
                      overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1, minWidth: 0,
                    }}>
                      {(res.summary || "").replace(/^#+\s*/gm, "").replace(/\*\*/g, "").slice(0, 100).replace(/\n/g, " ").trim()}
                    </span>
                    {res.session_id && <span style={{ flexShrink: 0, fontSize: "0.65rem" }}>→</span>}
                  </div>
                ))}
              </div>
            )}

            {/* Empty expanded state */}
            {isExpanded && (!r.results || r.results.length === 0) && (
              <div style={{
                borderBottom: "1px solid var(--border)",
                padding: "0.4rem 0 0.4rem 2rem", fontSize: "0.72rem",
                color: "var(--muted-foreground)",
              }}>
                No runs yet. Click ▶ to run.
              </div>
            )}
          </div>
        );
      })}

      {/* Edit Modal */}
      {editingId && (() => {
        const r = routines.find(x => x.id === editingId);
        if (!r) return null;
        return (
          <div
            style={{
              position: "fixed", inset: 0, zIndex: 1000,
              display: "flex", alignItems: "center", justifyContent: "center",
              background: "rgba(0,0,0,0.5)",
            }}
            onClick={() => setEditingId(null)}
          >
            <div
              onClick={(e) => e.stopPropagation()}
              style={{
                background: "var(--card)", border: "1px solid var(--border)",
                borderRadius: "0.5rem", padding: "1.25rem", width: "90%", maxWidth: "480px",
                display: "flex", flexDirection: "column", gap: "0.75rem",
                boxShadow: "0 8px 32px rgba(0,0,0,0.3)",
              }}
            >
              <span style={{ fontSize: "0.95rem", fontWeight: 600, color: "var(--foreground)" }}>
                ✏️ Edit Routine
              </span>

              <input type="text" value={editName}
                onChange={(e) => setEditName(e.target.value)}
                placeholder="Name"
                style={{
                  padding: "0.45rem 0.6rem", borderRadius: "0.3rem",
                  border: "1px solid var(--border)", background: "var(--background)",
                  color: "var(--foreground)", fontSize: "0.85rem", outline: "none",
                }}
              />

              <textarea value={editPrompt}
                onChange={(e) => setEditPrompt(e.target.value)} rows={4}
                placeholder="Prompt"
                style={{
                  padding: "0.45rem 0.6rem", borderRadius: "0.3rem",
                  border: "1px solid var(--border)", background: "var(--background)",
                  color: "var(--foreground)", fontSize: "0.85rem", resize: "vertical",
                  outline: "none",
                }}
              />

              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <span style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                  Schedule
                </span>
                <select value={editInterval}
                  onChange={(e) => setEditInterval(Number(e.target.value))}
                  style={{
                    padding: "0.45rem 0.6rem", borderRadius: "0.3rem",
                    border: "1px solid var(--border)", background: "var(--background)",
                    color: "var(--foreground)", fontSize: "0.85rem", outline: "none",
                  }}
                >
                  {Object.entries(INTERVAL_OPTS).map(([k, v]) => (
                    <option key={k} value={v}>{k}</option>
                  ))}
                </select>
              </div>

              <div style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end", marginTop: "0.25rem" }}>
                <button onClick={() => setEditingId(null)}
                  style={{
                    padding: "0.4rem 0.85rem", borderRadius: "0.3rem",
                    border: "1px solid var(--border)", background: "transparent",
                    color: "var(--muted-foreground)", cursor: "pointer", fontSize: "0.82rem",
                  }}
                >
                  Cancel
                </button>
                <button onClick={() => handleSaveEdit(r.id)}
                  style={{
                    padding: "0.4rem 0.85rem", borderRadius: "0.3rem", border: "none",
                    background: "var(--foreground)", color: "var(--background)",
                    cursor: "pointer", fontSize: "0.82rem", fontWeight: 500,
                  }}
                >
                  Save
                </button>
              </div>
            </div>
          </div>
        );
      })()}
    </div>
  );
}

function MenuItem({ onClick, children, style }: { onClick: () => void; children: React.ReactNode; style?: React.CSSProperties }) {
  return (
    <div
      onClick={onClick}
      style={{
        padding: "0.35rem 0.75rem", cursor: "pointer",
        color: "var(--muted-foreground)", transition: "background 0.1s",
        ...style,
      }}
      onMouseEnter={(e) => e.currentTarget.style.background = "var(--accent)"}
      onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}
    >
      {children}
    </div>
  );
}
