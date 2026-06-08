"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { fetchModels, fetchSessions, deleteSession, deleteSessions, healthCheck } from "@/lib/api";
import type { ModelInfo, SessionSummary } from "@/types";
import { Trash2, RefreshCw, Plus, MessageSquare, X } from "lucide-react";

interface Props {
  onNewChat: () => void;
  onSelectSession?: (id: string) => void;
  currentSessionId?: string | null;
}

export default function Sidebar({ onNewChat, onSelectSession, currentSessionId }: Props) {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [lastModel, setLastModel] = useState("");
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [searxngOk, setSearxngOk] = useState<boolean | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const animateRef = useRef(true);

  const load = useCallback(async () => {
    const [mRes, sRes, hRes] = await Promise.allSettled([
      fetchModels(), fetchSessions(), healthCheck(),
    ]);
    if (mRes.status === "fulfilled") {
      setModels(mRes.value.models);
      setLastModel(mRes.value.last_model);
    }
    if (sRes.status === "fulfilled") {
      setSessions(sRes.value);
    }
    setSearxngOk(hRes.status === "fulfilled" ? hRes.value.searxng : false);
    animateRef.current = false;
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 60000);
    return () => clearInterval(interval);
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

  const toggleSelectAll = () => {
    if (selectedIds.size === sessions.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(sessions.map(s => s.id)));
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

  const allSelected = sessions.length > 0 && selectedIds.size === sessions.length;

  return (
    <aside
      style={{
        width: "18rem",
        minWidth: "18rem",
        background: "var(--sidebar)",
        display: "flex",
        flexDirection: "column",
        borderRight: `1px solid var(--sidebar-border)`,
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: "1rem",
          borderBottom: `1px solid var(--sidebar-border)`,
          display: "flex",
          alignItems: "center",
          gap: "0.5rem",
        }}
      >
        <svg width="18" height="18" fill="none" viewBox="0 0 24 24" stroke="var(--sidebar-foreground)" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
        <h1 style={{ fontSize: "1rem", margin: 0, fontWeight: 600, color: "var(--sidebar-foreground)", letterSpacing: "-0.025em" }}>
          Preciz
        </h1>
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
          value={lastModel}
          onChange={(e) => setLastModel(e.target.value)}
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
          {models.map((m) => (
            <option key={m.id} value={m.id}>{fmtModel(m)}</option>
          ))}
        </select>
        <button
          onClick={load}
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

      {/* Sessions header with select-all and batch delete */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0.5rem 0.75rem",
          borderBottom: selectedIds.size > 0 ? `1px solid var(--sidebar-border)` : "none",
          transition: "border-color 0.2s",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <input
            type="checkbox"
            checked={allSelected}
            onChange={toggleSelectAll}
            className="checkbox-custom"
            title="Select all"
          />
          <span style={{ fontSize: "0.65rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--sidebar-muted)" }}>
            {selectedIds.size > 0 ? `${selectedIds.size} selected` : "Sessions"}
          </span>
        </div>
        {selectedIds.size > 0 && (
          <div style={{ display: "flex", gap: "0.25rem", alignItems: "center" }}>
            <button
              onClick={handleBatchDelete}
              style={{
                background: "transparent",
                border: "none",
                color: "var(--destructive)",
                cursor: "pointer",
                padding: "0.2rem 0.3rem",
                borderRadius: "var(--radius)",
                fontSize: "0.7rem",
                display: "flex",
                alignItems: "center",
                gap: "0.2rem",
                transition: "opacity 0.15s",
              }}
              title="Delete selected"
            >
              <Trash2 size={11} /> Delete
            </button>
            <button
              onClick={() => setSelectedIds(new Set())}
              style={{
                background: "transparent",
                border: "none",
                color: "var(--sidebar-muted)",
                cursor: "pointer",
                padding: "0.2rem",
                borderRadius: "var(--radius)",
                display: "flex",
                transition: "color 0.15s",
              }}
              title="Clear selection"
            >
              <X size={12} />
            </button>
          </div>
        )}
      </div>

      {/* Session list */}
      <div style={{ flex: 1, overflowY: "auto", padding: "0 0.5rem" }}>
        {sessions.map((s, idx) => {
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
                style={{ marginLeft: "0.4rem" }}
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
                  display: "flex",
                  alignItems: "center",
                  gap: "0.4rem",
                  transition: "opacity 0.15s",
                }}
              >
                <MessageSquare size={12} style={{ flexShrink: 0, opacity: 0.6 }} />
                {s.title.slice(0, 40)}{s.title.length > 40 ? "..." : ""}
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

      {/* Health status */}
      <div
        style={{
          padding: "0.6rem 1rem",
          borderTop: `1px solid var(--sidebar-border)`,
          fontSize: "0.7rem",
          display: "flex",
          alignItems: "center",
          gap: "0.4rem",
          color: "var(--sidebar-muted)",
        }}
      >
        <span
          style={{
            width: 7,
            height: 7,
            borderRadius: "50%",
            background: searxngOk === null ? "oklch(0.7 0.15 85)" : searxngOk ? "oklch(0.7 0.15 145)" : "oklch(0.7 0.15 25)",
            animation: searxngOk === null ? "thinking-dot 1.4s ease-in-out infinite" : undefined,
          }}
        />
        SearXNG {searxngOk === null ? "checking..." : searxngOk ? "connected" : "disconnected"}
      </div>
    </aside>
  );
}
