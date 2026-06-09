"use client";

import { useCallback, useEffect, useState } from "react";
import { HashRouter, Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import Sidebar from "@/components/Sidebar";
import ChatContainer from "@/components/ChatContainer";
import RoutinesManager from "@/components/RoutinesManager";
import MermaidDiagram from "@/components/MermaidDiagram";
import { listenApiStatus } from "@/lib/api";

function AppInner() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const [apiOk, setApiOk] = useState<boolean | null>(null);
  const [searxngOk, setSearxngOk] = useState<boolean | null>(null);
  const [chatKey, setChatKey] = useState(0);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [model, setModel] = useState(() => {
    if (typeof window !== "undefined") {
      return localStorage.getItem("preciz-model") || "openrouter/owl-alpha";
    }
    return "openrouter/owl-alpha";
  });
  const [mermaidCode, setMermaidCode] = useState<string | null>(null);

  const handleModelChange = (m: string) => {
    setModel(m);
    localStorage.setItem("preciz-model", m);
  };

  const tab = location.pathname === "/routines" ? "routines" as const : "chat" as const;
  const sessionId = searchParams.get("s");
  const pendingRoutinePrompt = searchParams.get("r");

  const checkApi = useCallback(async () => {
    try {
      const r = await fetch("/api/health");
      if (r.ok) {
        const data = await r.json();
        setApiOk(true);
        setSearxngOk(data.searxng === true);
      } else {
        setApiOk(false);
        setSearxngOk(false);
      }
    } catch {
      setApiOk(false);
      setSearxngOk(false);
    }
  }, []);

  useEffect(() => {
    checkApi();
    const t = window.setInterval(checkApi, 15000);
    const unsub = listenApiStatus(setApiOk);
    return () => { window.clearInterval(t); unsub(); };
  }, [checkApi]);

  const handleNewChat = () => {
    navigate("/chat");
    setChatKey(k => k + 1);
  };

  const handleSelectSession = (id: string) => {
    navigate(`/chat?s=${id}`);
  };

  const handleRunRoutine = (prompt: string) => {
    navigate(`/chat?r=${encodeURIComponent(prompt)}`);
    setChatKey(k => k + 1);
  };

  const handlePromptConsumed = () => {
    navigate("/chat", { replace: true });
  };

  const handleSessionReady = (id: string) => {
    const hash = window.location.hash || "#/chat";
    const base = hash.split("?")[0];
    window.history.replaceState(null, "", `${base}?s=${id}`);
  };

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden" }}>
      <div style={{
        width: sidebarOpen ? "18rem" : 0,
        minWidth: sidebarOpen ? "18rem" : 0,
        minHeight: 0,
        overflow: "hidden",
        transition: "width 0.2s ease, min-width 0.2s ease",
      }}>
        <Sidebar
          onNewChat={handleNewChat}
          onSelectSession={handleSelectSession}
          currentSessionId={sessionId}
          apiOk={apiOk}
          model={model}
          onModelChange={handleModelChange}
        />
      </div>
      <main style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, background: "var(--background)" }}>
        <div
          style={{
            borderBottom: `1px solid var(--border)`,
            padding: "0 0.5rem 0 1rem",
            display: "flex",
            gap: 0,
            background: "var(--background)",
            alignItems: "center",
          }}
        >
          <button
            onClick={() => setSidebarOpen(o => !o)}
            style={{
              background: "transparent", border: "none", color: "var(--muted-foreground)",
              cursor: "pointer", padding: "0.4rem", marginRight: "0.25rem",
              borderRadius: "0.3rem", display: "flex", alignItems: "center",
              fontSize: "1rem", lineHeight: 1, transition: "color 0.15s",
            }}
            onMouseEnter={(e) => e.currentTarget.style.color = "var(--foreground)"}
            onMouseLeave={(e) => e.currentTarget.style.color = "var(--muted-foreground)"}
            title={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
          >
            <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d={sidebarOpen
                ? "M11 19l-7-7 7-7m8 14l-7-7 7-7"
                : "M13 5l7 7-7 7M5 5l7 7-7 7"} />
            </svg>
          </button>
          <TabButton active={tab === "chat"} to="/chat">
            <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
            Chat
          </TabButton>
          <TabButton active={tab === "routines"} to="/routines">
            <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Routines
          </TabButton>
          <div style={{ flex: 1 }} />
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", marginRight: "0.5rem" }}>
            <HealthDot ok={apiOk} label="API" />
            <HealthDot ok={searxngOk} label="SearXNG" />
          </div>
        </div>

        <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
          {tab === "chat" ? (
            <ChatContainer
              key={sessionId || `new-${chatKey}`}
              sessionId={sessionId}
              model={model}
              pendingRoutinePrompt={pendingRoutinePrompt}
              onPromptConsumed={handlePromptConsumed}
              onSessionReady={handleSessionReady}
              apiOk={apiOk}
              onCheckApi={checkApi}
              onShowMermaid={setMermaidCode}
            />
          ) : (
            <RoutinesManager
              onRunRoutine={handleRunRoutine}
              apiOk={apiOk}
              onCheckApi={checkApi}
            />
          )}
        </div>
      </main>
      {mermaidCode && (
        <div style={{
          width: "28rem", minWidth: "28rem", borderLeft: "1px solid var(--border)",
          background: "var(--background)", display: "flex", flexDirection: "column",
          overflow: "hidden",
        }}>
          <div style={{
            display: "flex", alignItems: "center", justifyContent: "space-between",
            padding: "0.6rem 1rem", borderBottom: "1px solid var(--border)",
            fontSize: "0.78rem", fontWeight: 600, color: "var(--foreground)",
          }}>
            <span>📊 Diagram</span>
            <button
              onClick={() => setMermaidCode(null)}
              style={{
                background: "transparent", border: "none", color: "var(--muted-foreground)",
                cursor: "pointer", fontSize: "0.85rem", padding: "0.2rem",
                borderRadius: "0.25rem", lineHeight: 1,
              }}
              onMouseEnter={(e) => e.currentTarget.style.color = "var(--foreground)"}
              onMouseLeave={(e) => e.currentTarget.style.color = "var(--muted-foreground)"}
            >
              ✕
            </button>
          </div>
          <div style={{ flex: 1, overflow: "auto", padding: "1rem" }}>
            <MermaidDiagram code={mermaidCode} />
          </div>
        </div>
      )}
    </div>
  );
}

function HealthDot({ ok, label }: { ok: boolean | null; label: string }) {
  return (
    <span style={{ display: "flex", alignItems: "center", gap: "0.3rem", fontSize: "0.7rem", color: "var(--muted-foreground)" }}>
      <span
        style={{
          width: 6, height: 6, borderRadius: "50%", display: "inline-block",
          background: ok === null ? "oklch(0.7 0.15 85)" : ok ? "oklch(0.7 0.15 145)" : "oklch(0.7 0.15 25)",
          animation: ok === null ? "thinking-dot 1.4s ease-in-out infinite" : undefined,
        }}
      />
      {label}
    </span>
  );
}

function TabButton({ active, to, children }: { active: boolean; to: string; children: React.ReactNode }) {
  return (
    <Link
      to={to}
      style={{
        padding: "0.6rem 1rem",
        border: "none",
        borderBottom: active ? `2px solid var(--foreground)` : `2px solid transparent`,
        background: "transparent",
        color: active ? "var(--foreground)" : "var(--muted-foreground)",
        cursor: "pointer",
        fontSize: "0.8rem",
        fontWeight: active ? 600 : 400,
        display: "flex",
        alignItems: "center",
        gap: "0.4rem",
        transition: "color 0.15s, border-color 0.15s",
        letterSpacing: "-0.01em",
        textDecoration: "none",
      }}
    >
      {children}
    </Link>
  );
}

function migrateSearchParams() {
  if (typeof window === "undefined") return;
  const baseSearch = window.location.search;
  if (!baseSearch) return;
  const hash = window.location.hash || "#/";
  const hashPath = hash.startsWith("#") ? hash.slice(1) : hash;
  const hasQuery = hashPath.includes("?");
  const newHash = "#" + hashPath + (hasQuery ? "&" : "?") + baseSearch.slice(1);
  window.history.replaceState(null, "", newHash);
}

export default function App() {
  migrateSearchParams();
  return (
    <HashRouter>
      <AppInner />
    </HashRouter>
  );
}
