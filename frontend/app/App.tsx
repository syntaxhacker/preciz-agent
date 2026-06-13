"use client";

import { useCallback, useEffect, useState, useMemo, Suspense, lazy } from "react";
import { HashRouter, Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import Sidebar from "@/components/Sidebar";
import ChatContainer from "@/components/ChatContainer";
import LoginPage from "@/components/LoginPage";
import RegisterPage from "@/components/RegisterPage";
import { getUserId, getToken, setToken, clearToken, loginAPI, registerAPI, verifyToken, fetchAuthStatus } from "@/lib/api";
import type { User } from "@/types";

const RoutinesManager = lazy(() => import("@/components/RoutinesManager"));
const Settings = lazy(() => import("@/components/Settings"));
const MermaidDiagram = lazy(() => import("@/components/MermaidDiagram"));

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
  const [auth, setAuth] = useState<{ token: string; username: string; role: string } | null>(() => {
    const token = getToken();
    return token ? { token, username: "", role: "" } : null;
  });
  const [showRegister, setShowRegister] = useState(false);
  const [authLoading, setAuthLoading] = useState(!!getToken());

  const handleModelChange = (m: string) => {
    setModel(m);
    localStorage.setItem("preciz-model", m);
  };

  const handleLogin = (token: string, username: string, role: string) => {
    setToken(token);
    setAuth({ token, username, role });
    setShowRegister(false);
  };

  const handleLogout = () => {
    clearToken();
    setAuth(null);
    navigate("/chat", { replace: true });
  };

  const tab = location.pathname === "/routines" ? "routines" as const : location.pathname === "/settings" ? "settings" as const : "chat" as const;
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
    if (typeof window !== "undefined") {
      const baseSearch = window.location.search;
      if (baseSearch) {
        const hash = window.location.hash || "#/";
        const hashPath = hash.startsWith("#") ? hash.slice(1) : hash;
        const params = new URLSearchParams(baseSearch.slice(1));
        const hashParams = new URLSearchParams(hash.split('?')[1] || '');
        let merged = hashPath;
        params.forEach((v, k) => {
          if (!hashParams.has(k)) {
            merged += (merged.includes('?') ? '&' : '?') + `${k}=${v}`;
          }
        });
        navigate(merged, { replace: true });
      }
    }
  }, [navigate]);

  useEffect(() => {
    checkApi();
  }, [checkApi]);

  useEffect(() => {
    let cancelled = false;
    fetchAuthStatus().then(status => {
      if (cancelled) return;
      if (!status.auth_required) {
        setAuth({ token: "disabled", username: status.default_username || "qa", role: "user" });
        setAuthLoading(false);
        return;
      }
      const token = getToken();
      if (!token) {
        setAuthLoading(false);
        return;
      }
      verifyToken(token).then(data => {
        if (cancelled) return;
        if (data) {
          setAuth({ token, username: data.username, role: data.role });
        } else {
          clearToken();
          setAuth(null);
        }
      }).finally(() => {
        if (!cancelled) setAuthLoading(false);
      });
    }).catch(() => {
      if (!cancelled) setAuthLoading(false);
    });
    return () => { cancelled = true; };
  }, []);

  const handleNewChat = useCallback(() => {
    navigate("/chat");
    setChatKey(k => k + 1);
  }, [navigate]);

  const handleSelectSession = useCallback((id: string) => {
    navigate(`/chat?s=${id}`);
  }, [navigate]);

  const handleRunRoutine = useCallback((prompt: string) => {
    navigate(`/chat?r=${encodeURIComponent(prompt)}`);
    setChatKey(k => k + 1);
  }, [navigate]);

  const handlePromptConsumed = useCallback(() => {
    navigate("/chat", { replace: true });
  }, [navigate]);

  const handleSessionReady = useCallback((id: string) => {
    navigate(`/chat?s=${id}`, { replace: true });
  }, [navigate]);

  if (authLoading) {
    return (
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "center",
        height: "100vh", background: "var(--background, #0f0f0f)",
        color: "var(--foreground, #e0e0e0)", fontFamily: "sans-serif",
      }}>
        Loading...
      </div>
    );
  }

  if (!auth) {
    return showRegister ? (
      <RegisterPage onLogin={handleLogin} onSwitchToLogin={() => setShowRegister(false)} />
    ) : (
      <LoginPage onLogin={handleLogin} onSwitchToRegister={() => setShowRegister(true)} />
    );
  }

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
          username={auth.username}
          onLogout={handleLogout}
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
          <TabButton active={tab === "settings"} to="/settings">
            <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            Settings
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
            <Suspense fallback={<div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--muted-foreground)", fontSize: "0.85rem" }}>Loading...</div>}>
              {tab === "routines" ? (
                <RoutinesManager
                  onRunRoutine={handleRunRoutine}
                  apiOk={apiOk}
                  onCheckApi={checkApi}
                />
              ) : (
                <Settings />
              )}
            </Suspense>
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
            <Suspense fallback={<div style={{ color: "var(--muted-foreground)", fontSize: "0.85rem" }}>Loading diagram...</div>}>
              <MermaidDiagram code={mermaidCode} />
            </Suspense>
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
      to={`${to}${window.location.search}`}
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

export default function App() {
  return (
    <HashRouter>
      <AppInner />
    </HashRouter>
  );
}
