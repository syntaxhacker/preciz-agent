"use client";

import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import { fetchModels, fetchSessions, deleteSession, deleteSessions, createRoutine, suggestRoutinePrompt } from "@/lib/api";
import type { ModelInfo, SessionSummary } from "@/types";
import { Trash2, RefreshCw, Plus, MessageSquare } from "lucide-react";

function timeAgo(iso: string): string {
  const now = Date.now();
  const then = new Date(iso).getTime();
  const diff = now - then;
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

interface Props {
  onNewChat: () => void;
  onSelectSession?: (id: string) => void;
  currentSessionId?: string | null;
  apiOk?: boolean | null;
  model: string;
  onModelChange: (model: string) => void;
  username?: string;
  onLogout?: () => void;
}

export default function Sidebar({ onNewChat, onSelectSession, currentSessionId, apiOk, model, onModelChange, username, onLogout }: Props) {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [selectMode, setSelectMode] = useState(false);
  const [routineForm, setRoutineForm] = useState<{ sessionId: string; name: string; prompt: string; interval: number } | null>(null);
  const [suggesting, setSuggesting] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const debouncedSearch = useDebounce(searchQuery, 150);
  const animateRef = useRef(true);

  const load = useCallback(async (force = false) => {
    const [mRes, sRes] = await Promise.allSettled([
      fetchModels(force), fetchSessions(),
    ]);
    if (mRes.status === "fulfilled") {
      setModels(mRes.value.models);
    }
    if (sRes.status === "fulfilled") {
      setSessions(sRes.value);
    }
    animateRef.current = false;
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async (id: string) => {
    await deleteSession(id);
    setSelectedIds(prev => { const next = new Set(prev); next.delete(id); return next; });
    load();
  };

  const handleBatchDelete = async () => {
    if (selectedIds.size === 0) return;
    await deleteSessions(Array.from(selectedIds));
    setSelectedIds(new Set());
    load();
  };

  const toggleSelect = (id: string) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const filteredSessions = useMemo(() => {
    const q = debouncedSearch.toLowerCase().trim();
    return q ? sessions.filter(s => s.title.toLowerCase().includes(q)) : sessions;
  }, [debouncedSearch, sessions]);

  const allSelected = filteredSessions.length > 0 && selectedIds.size === filteredSessions.length;

  const toggleSelectAll = () => {
    if (selectedIds.size === filteredSessions.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(filteredSessions.map(s => s.id)));
    }
  };

  const handleSelectSession = async (s: SessionSummary) => {
    onSelectSession?.(s.id);
  };

  const fmtModel = (m: ModelInfo) => {
    const ctx = m.context || 0;
    const ctxStr = ctx >= 1_048_576 ? ` (${ctx / 1_048_576}M)` : ctx >= 1024 ? ` (${ctx / 1024}K)` : "";
    return `${m.name}${ctxStr}`;
  };

  return (
    <aside
      style={{
        width: "18rem",
        minWidth: "18rem",
        height: "100%",
        background: "var(--sidebar)",
        display: "flex",
        flexDirection: "column",
        borderRight: `1px solid var(--sidebar-border)`,
        overflow: "hidden",
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: "0.75rem 1rem 0.5rem",
          borderBottom: `1px solid var(--sidebar-border)`,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <svg width="18" height="18" fill="none" viewBox="0 0 24 24" stroke="var(--sidebar-foreground)" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
          <h1 style={{ fontSize: "1rem", margin: 0, fontWeight: 600, color: "var(--sidebar-foreground)", letterSpacing: "-0.025em" }}>
            Preciz
          </h1>
        </div>
        <a
          href="https://github.com/syntaxhacker"
          target="_blank"
          rel="noreferrer"
          style={{
            fontSize: "0.6rem",
            color: "var(--sidebar-muted)",
            textDecoration: "none",
            marginTop: "0.15rem",
            display: "inline-block",
            transition: "color 0.15s",
          }}
          onMouseEnter={(e) => { e.currentTarget.style.color = "var(--sidebar-foreground)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.color = "var(--sidebar-muted)"; }}
        >
          by syntaxhacker
        </a>
      </div>

      {/* New Chat */}
      <div style={{ padding: "0.75rem 1rem" }}>
        <button
          onClick={onNewChat}
          style={{
            width: "100%",
            padding: "0.5rem 0.75rem",
            background: "var(--sidebar-accent)",
            border: `1px solid var(--sidebar-border)`,
            borderRadius: "var(--radius)",
            color: "var(--sidebar-foreground)",
            cursor: "pointer",
            fontSize: "0.8rem",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem",
            fontWeight: 500,
            transition: "background 0.15s",
          }}
          onMouseEnter={(e) => { e.currentTarget.style.background = "oklch(0.94 0 0 / 0.08)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.background = "var(--sidebar-accent)"; }}
        >
          <Plus size={14} /> New Chat
        </button>
      </div>

      {/* Model selector */}
      <div style={{ padding: "0 1rem 0.75rem", borderBottom: `1px solid var(--sidebar-border)` }}>
        <label
          htmlFor="model-select"
          style={{
            fontSize: "0.65rem",
            fontWeight: 600,
            textTransform: "uppercase",
            letterSpacing: "0.05em",
            color: "var(--sidebar-muted)",
            display: "block",
            marginBottom: "0.3rem",
          }}
        >
          Model
        </label>
        <select
          id="model-select"
          value={model}
          onChange={(e) => onModelChange(e.target.value)}
          style={{
            width: "100%",
            padding: "0.4rem 0.5rem",
            borderRadius: "var(--radius)",
            border: `1px solid var(--sidebar-border)`,
            background: "var(--sidebar)",
            color: "var(--sidebar-foreground)",
            fontSize: "0.78rem",
            outline: "none",
          }}
        >
          {(() => {
            const openrouter = models.filter(m => !m.provider || m.provider === "openrouter");
            const local = models.filter(m => m.provider === "local");
            const groups: { label: string; items: ModelInfo[] }[] = [];
            if (openrouter.length) groups.push({ label: "OpenRouter", items: openrouter });
            if (local.length) groups.push({ label: "Local", items: local });
            return groups.map(g => (
              <optgroup key={g.label} label={g.label}>
                {g.items.map(m => (
                  <option key={m.id} value={m.id}>{fmtModel(m)}</option>
                ))}
              </optgroup>
            ));
          })()}
        </select>
        <button
          onClick={() => load(true)}
          style={{
            width: "100%",
            marginTop: "0.4rem",
            padding: "0.35rem",
            background: "transparent",
            border: `1px solid var(--sidebar-border)`,
            borderRadius: "var(--radius)",
            color: "var(--sidebar-muted)",
            cursor: "pointer",
            fontSize: "0.7rem",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "0.3rem",
            transition: "color 0.15s",
          }}
          onMouseEnter={(e) => { e.currentTarget.style.color = "var(--sidebar-foreground)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.color = "var(--sidebar-muted)"; }}
        >
          <RefreshCw size={11} /> Refresh models
        </button>
      </div>

      {/* Search */}
      <div style={{ padding: "0.5rem 1rem" }}>
        <input
          type="text"
          placeholder="Search sessions..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          style={{
            width: "100%",
            padding: "0.35rem 0.5rem",
            borderRadius: "var(--radius)",
            border: `1px solid var(--sidebar-border)`,
            background: "var(--sidebar)",
            color: "var(--sidebar-foreground)",
            fontSize: "0.75rem",
            outline: "none",
            boxSizing: "border-box",
          }}
        />
      </div>

      {/* Sessions header with select-all and batch actions */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0.5rem 0.75rem",
          borderBottom: selectMode ? `1px solid var(--sidebar-border)` : "none",
          transition: "border-color 0.2s",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          {selectMode && (
            <input
              type="checkbox"
              checked={allSelected}
              onChange={toggleSelectAll}
              className="checkbox-custom"
              title="Select all"
            />
          )}
          <span style={{ fontSize: "0.65rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--sidebar-muted)" }}>
            {selectMode && selectedIds.size > 0 ? `${selectedIds.size} selected` : "Sessions"}
          </span>
        </div>
        {selectMode ? (
          <div style={{ display: "flex", gap: "0.3rem", alignItems: "center" }}>
            {selectedIds.size > 0 && (
              <button
                onClick={handleBatchDelete}
                style={{
                  background: "transparent", border: "none",
                  color: "var(--destructive)", cursor: "pointer",
                  padding: "0.2rem 0.35rem", borderRadius: "var(--radius)",
                  fontSize: "0.7rem", display: "flex", alignItems: "center", gap: "0.2rem",
                }}
                title="Delete selected"
              >
                <Trash2 size={11} /> Delete
              </button>
            )}
            <button
              onClick={() => { setSelectedIds(new Set()); setSelectMode(false); }}
              style={{
                background: "transparent", border: "none",
                color: "var(--sidebar-muted)", cursor: "pointer",
                padding: "0.2rem 0.35rem", borderRadius: "var(--radius)",
                fontSize: "0.65rem",
              }}
            >
              Done
            </button>
          </div>
        ) : (
          <button
            onClick={() => setSelectMode(true)}
            style={{
              background: "transparent", border: "none",
              color: "var(--sidebar-muted)", cursor: "pointer",
              padding: "0.2rem 0.35rem", borderRadius: "var(--radius)",
              fontSize: "0.65rem",
              transition: "color 0.15s",
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = "var(--sidebar-foreground)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = "var(--sidebar-muted)"; }}
          >
            Select
          </button>
        )}
      </div>

      <div style={{ flex: 1, overflowY: "auto", padding: "0 0.5rem" }}>
        {filteredSessions.map((s, idx) => {
          const isCurrent = currentSessionId === s.id;
          const isSelected = selectedIds.has(s.id);
          return (
            <div
              key={s.id}
              className={animateRef.current ? "sidebar-item-enter" : undefined}
              style={{
                animationDelay: animateRef.current ? `${Math.min(idx * 20, 200)}ms` : undefined,
                display: "flex",
                alignItems: "center",
                borderRadius: "var(--radius)",
                background: isCurrent ? "var(--sidebar-accent)" : isSelected ? "oklch(0.94 0 0 / 0.03)" : "transparent",
                marginBottom: "0.125rem",
                transition: "background 0.15s",
              }}
            >
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => toggleSelect(s.id)}
                className="checkbox-custom"
                style={{ marginLeft: "0.4rem", opacity: selectMode ? 1 : 0, width: selectMode ? undefined : 0 }}
              />
              <button
                onClick={() => handleSelectSession(s)}
                style={{
                  flex: 1,
                  textAlign: "left",
                  padding: "0.4rem 0.4rem",
                  border: "none",
                  borderRadius: "var(--radius)",
                  background: "transparent",
                  color: isCurrent ? "var(--sidebar-accent-foreground)" : "var(--sidebar-foreground)",
                  cursor: "pointer",
                  fontSize: "0.78rem",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                  opacity: isCurrent ? 1 : 0.8,
                  transition: "opacity 0.15s",
                }}
              >
                <span style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                  <MessageSquare size={12} style={{ flexShrink: 0, opacity: 0.6 }} />
                  {s.title.slice(0, 40)}{s.title.length > 40 ? "..." : ""}
                </span>
                <span style={{ display: "block", fontSize: "0.6rem", color: "var(--sidebar-muted)", marginTop: "0.15rem", opacity: 0.7 }}>
                  {timeAgo(s.updated || s.created)}
                  {s.model && <span style={{ marginLeft: "0.4rem" }}>{s.model.replace(/^openrouter\//, "").slice(0, 20)}</span>}
                  {s.status === "running" && (
                    <span title="Running" style={{ marginLeft: "0.4rem", color: "var(--green)", fontWeight: 600, fontSize: "0.7rem" }}>●</span>
                  )}
                </span>
              </button>
              {s.routine_eligible && (
                <button
                  onClick={async (e) => {
                    e.stopPropagation();
                    setSuggesting(s.id);
                    try {
                      const res = await suggestRoutinePrompt(s.id);
                      setRoutineForm({ sessionId: s.id, name: s.title, prompt: res.prompt, interval: 60 });
                    } catch {
                      setRoutineForm({ sessionId: s.id, name: s.title, prompt: s.title, interval: 60 });
                    }
                    setSuggesting(null);
                  }}
                  style={{
                    background: "transparent",
                    border: "none",
                    color: "#ffd700",
                    cursor: "pointer",
                    padding: "0.3rem 0.2rem",
                    fontSize: "0.85rem",
                    opacity: 0.7,
                    transition: "opacity 0.15s",
                    lineHeight: 1,
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.opacity = "0.7"; }}
                  title="Create routine from session"
                >
                  {suggesting === s.id ? "⏳" : "✨"}
                </button>
              )}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  window.open(`/api/sessions/${s.id}/export`, "_blank");
                }}
                style={{
                  background: "transparent",
                  border: "none",
                  color: "var(--sidebar-muted)",
                  cursor: "pointer",
                  padding: "0.3rem 0.2rem",
                  fontSize: "0.75rem",
                  opacity: 0.6,
                  transition: "opacity 0.15s",
                  lineHeight: 1,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; }}
                onMouseLeave={(e) => { e.currentTarget.style.opacity = "0.6"; }}
                title="Export as markdown"
              >
                ⬇
              </button>
              <button
                onClick={() => handleDelete(s.id)}
                style={{
                  background: "transparent",
                  border: "none",
                  color: "var(--sidebar-muted)",
                  cursor: "pointer",
                  padding: "0.3rem 0.4rem",
                  borderRadius: "var(--radius)",
                  transition: "color 0.15s",
                  opacity: 0.6,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.color = "var(--destructive)"; e.currentTarget.style.opacity = "1"; }}
                onMouseLeave={(e) => { e.currentTarget.style.color = "var(--sidebar-muted)"; e.currentTarget.style.opacity = "0.6"; }}
                title="Delete session"
              >
                <Trash2 size={12} />
              </button>
            </div>
          );
        })}
      </div>



      {suggesting && (
        <div
          style={{
            position: "fixed", inset: 0, background: "rgba(0,0,0,0.5)",
            display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
            zIndex: 1000, gap: "1rem",
          }}
        >
          <div style={{
            width: 32, height: 32, borderRadius: "50%",
            border: "3px solid #333", borderTopColor: "#5b9aff",
            animation: "spin 0.8s linear infinite",
          }} />
          <span style={{ color: "#ccc", fontSize: "0.85rem" }}>Generating routine prompt...</span>
        </div>
      )}
      {routineForm && (
        <div
          style={{
            position: "fixed", inset: 0, background: "rgba(0,0,0,0.5)",
            display: "flex", alignItems: "center", justifyContent: "center",
            zIndex: 1000,
          }}
          onClick={() => setRoutineForm(null)}
        >
          <div
            style={{
              background: "#1a1a1a", border: "1px solid var(--border)",
              borderRadius: "0.5rem", padding: "1.5rem", width: "24rem",
              boxShadow: "0 8px 32px rgba(0,0,0,0.4)",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 style={{ margin: "0 0 1rem", fontSize: "0.95rem", color: "#eee" }}>
              ⚡ Create Routine
            </h3>
            <label style={{ fontSize: "0.78rem", color: "#aaa", display: "block", marginBottom: "0.3rem" }}>Name</label>
            <input
              type="text" value={routineForm.name}
              onChange={(e) => setRoutineForm({ ...routineForm, name: e.target.value })}
              style={{
                width: "100%", padding: "0.4rem 0.6rem", marginBottom: "0.75rem",
                borderRadius: "0.3rem", border: "1px solid var(--border)",
                background: "#111", color: "#eee", fontSize: "0.85rem",
              }}
            />
            <label style={{ fontSize: "0.78rem", color: "#aaa", display: "block", marginBottom: "0.3rem" }}>Prompt</label>
            <textarea
              value={routineForm.prompt}
              onChange={(e) => setRoutineForm({ ...routineForm, prompt: e.target.value })}
              rows={6}
              style={{
                width: "100%", padding: "0.4rem 0.6rem", marginBottom: "0.75rem",
                borderRadius: "0.3rem", border: "1px solid var(--border)",
                background: "#111", color: "#eee", fontSize: "0.85rem", resize: "vertical",
                fontFamily: "inherit",
              }}
            />
            <label style={{ fontSize: "0.78rem", color: "#aaa", display: "block", marginBottom: "0.3rem" }}>Run every</label>
            <select
              value={routineForm.interval}
              onChange={(e) => setRoutineForm({ ...routineForm, interval: Number(e.target.value) })}
              style={{
                width: "100%", padding: "0.35rem", marginBottom: "1rem",
                borderRadius: "0.3rem", border: "1px solid var(--border)",
                background: "#111", color: "#eee", fontSize: "0.8rem",
              }}
            >
              <option value={15}>Every 15 min</option>
              <option value={30}>Every 30 min</option>
              <option value={60}>Every 1 hour</option>
              <option value={120}>Every 2 hours</option>
              <option value={240}>Every 4 hours</option>
              <option value={480}>Every 8 hours</option>
            </select>
            <div style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end" }}>
              <button
                onClick={() => setRoutineForm(null)}
                style={{
                  padding: "0.35rem 1rem", borderRadius: "0.3rem", border: "1px solid var(--border)",
                  background: "transparent", color: "#aaa", cursor: "pointer", fontSize: "0.8rem",
                }}
              >
                Cancel
              </button>
              <button
                disabled={creating}
                onClick={async () => {
                  setCreating(true);
                  try {
                    await createRoutine({
                      name: routineForm.name,
                      prompt: routineForm.prompt,
                      interval_minutes: routineForm.interval,
                    });
                    setRoutineForm(null);
                  } finally {
                    setCreating(false);
                  }
                }}
                style={{
                  padding: "0.35rem 1rem", borderRadius: "0.3rem", border: "none",
                  background: creating ? "#555" : "#5b9aff", color: "#fff", cursor: creating ? "not-allowed" : "pointer", fontSize: "0.8rem",
                }}
              >
                {creating ? "Creating..." : "✨ Create"}
              </button>
            </div>
          </div>
        </div>
      )}

      {username && (
        <div style={{
          display: "flex", alignItems: "center", gap: 8, padding: "12px 16px",
          borderTop: "1px solid var(--border, #2a2a2a)", marginTop: "auto",
          background: "var(--sidebar-bg, #1a1a1a)",
        }}>
          <div style={{ flex: 1, fontSize: 13, color: "var(--muted, #888)" }}>
            {username}
          </div>
          {onLogout && (
            <button
              onClick={onLogout}
              style={{
                background: "none", border: "none", color: "var(--destructive, #e5484d)",
                cursor: "pointer", fontSize: 12, padding: "4px 8px", borderRadius: 4,
              }}
            >
              Logout
            </button>
          )}
        </div>
      )}
    </aside>
  );
}
