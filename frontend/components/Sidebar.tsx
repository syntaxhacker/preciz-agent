"use client";

import { useState, useEffect } from "react";
import { fetchModels, fetchSessions, deleteSession, healthCheck, saveSession } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import type { ModelInfo, SessionSummary } from "@/types";
import { Search, Trash2, RefreshCw } from "lucide-react";

interface Props {
  onNewChat: () => void;
}

export default function Sidebar({ onNewChat }: Props) {
  const chat = useChat();
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [lastModel, setLastModel] = useState("");
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [searxngOk, setSearxngOk] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  const load = async () => {
    try {
      const [m, s, h] = await Promise.all([fetchModels(), fetchSessions(), healthCheck()]);
      setModels(m.models);
      setLastModel(m.last_model);
      setSessions(s);
      setSearxngOk(h.searxng);
    } catch {}
  };

  useEffect(() => { load(); }, []);

  const handleDelete = async (id: string) => {
    if (confirmDelete === id) {
      await deleteSession(id);
      setConfirmDelete(null);
      if (chat.sessionId === id) chat.clear();
      load();
    } else {
      setConfirmDelete(id);
    }
  };

  const handleSelectSession = async (s: SessionSummary) => {
    const { fetchSession } = await import("@/lib/api");
    const data = await fetchSession(s.id);
    chat.setMessages(data.messages || []);
    chat.setSessionId(s.id);
    chat.setSessionTitle(s.title);
  };

  const fmtModel = (m: ModelInfo) => {
    const ctx = m.context || 0;
    const ctxStr = ctx >= 1_048_576 ? ` (${ctx / 1_048_576}M)` : ctx >= 1024 ? ` (${ctx / 1024}K)` : "";
    return `${m.name}${ctxStr}`;
  };

  return (
    <aside style={{
      width: "18rem", minWidth: "18rem", background: "var(--sidebar)",
      display: "flex", flexDirection: "column", borderRight: "1px solid var(--border)",
    }}>
      <div style={{ padding: "1rem", borderBottom: "1px solid var(--border)" }}>
        <h1 style={{ fontSize: "1.1rem", margin: 0 }}>🧠 Preciz</h1>
      </div>

      <div style={{ padding: "0.75rem 1rem", borderBottom: "1px solid var(--border)" }}>
        <label style={{ fontSize: "0.75rem", color: "var(--sidebar-muted)", display: "block", marginBottom: "0.3rem" }}>
          Model
        </label>
        <select
          value={chat.sessionId ? lastModel : lastModel}
          onChange={(e) => setLastModel(e.target.value)}
          style={{
            width: "100%", padding: "0.35rem 0.5rem", borderRadius: "0.3rem",
            border: "1px solid var(--border)", background: "#1a1a1a", color: "#eee",
            fontSize: "0.8rem",
          }}
        >
          {models.map((m) => (
            <option key={m.id} value={m.id}>{fmtModel(m)}</option>
          ))}
        </select>

        <button
          onClick={load}
          style={{
            width: "100%", marginTop: "0.4rem", padding: "0.3rem",
            background: "transparent", border: "1px solid var(--border)",
            borderRadius: "0.3rem", color: "var(--sidebar-muted)", cursor: "pointer",
            fontSize: "0.75rem", display: "flex", alignItems: "center", justifyContent: "center", gap: "0.3rem",
          }}
        >
          <RefreshCw size={12} /> Refresh models
        </button>
      </div>

      <div style={{ padding: "0.5rem 1rem" }}>
        <button
          onClick={onNewChat}
          style={{
            width: "100%", padding: "0.4rem", background: "transparent",
            border: "1px solid var(--border)", borderRadius: "0.3rem",
            color: "#eee", cursor: "pointer", fontSize: "0.8rem",
          }}
        >
          🗑️ New Chat
        </button>
      </div>

      <div style={{ padding: "0 1rem", borderBottom: "1px solid var(--border)", paddingBottom: "0.3rem" }}>
        <p style={{ fontSize: "0.75rem", color: "var(--sidebar-muted)", margin: 0 }}>💬 Sessions</p>
      </div>

      <div style={{ flex: 1, overflowY: "auto", padding: "0.3rem 0" }}>
        {sessions.map((s) => {
          const isCurrent = chat.sessionId === s.id;
          return (
            <div key={s.id} style={{ display: "flex", alignItems: "center", padding: "0.2rem 1rem" }}>
              <button
                onClick={() => handleSelectSession(s)}
                style={{
                  flex: 1, textAlign: "left", padding: "0.35rem 0.5rem", border: "none",
                  borderRadius: "0.3rem", background: isCurrent ? "#222" : "transparent",
                  color: isCurrent ? "#fff" : "var(--sidebar-muted)", cursor: "pointer",
                  fontSize: "0.78rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                }}
              >
                {isCurrent ? "📌 " : "📂 "}{s.title.slice(0, 40)}{s.title.length > 40 ? "..." : ""}
              </button>
              <button
                onClick={() => handleDelete(s.id)}
                style={{
                  background: "transparent", border: "none", color: confirmDelete === s.id ? "#ff5a5a" : "var(--sidebar-muted)",
                  cursor: "pointer", padding: "0.2rem", fontSize: "0.75rem",
                }}
              >
                {confirmDelete === s.id ? "🗑❓" : <Trash2 size={12} />}
              </button>
            </div>
          );
        })}
      </div>

      <div style={{ padding: "0.5rem 1rem", borderTop: "1px solid var(--border)", fontSize: "0.75rem" }}>
        {searxngOk ? "🟢 SearXNG connected" : "🔴 SearXNG disconnected"}
      </div>
    </aside>
  );
}
