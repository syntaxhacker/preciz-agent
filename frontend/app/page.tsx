"use client";

import { useState, useEffect, useRef } from "react";
import Sidebar from "@/components/Sidebar";
import ChatContainer from "@/components/ChatContainer";
import RoutinesManager from "@/components/RoutinesManager";

export default function Home() {
  const [tab, setTab] = useState<"chat" | "routines">("chat");
  const [chatKey, setChatKey] = useState(0);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [pendingRoutinePrompt, setPendingRoutinePrompt] = useState<string | null>(null);
  const initialized = useRef(false);

  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    const s = new URLSearchParams(window.location.search).get("s");
    if (s) {
      setSessionId(s);
      setChatKey(k => k + 1);
    }
  }, []);

  const handleSelectSession = (id: string) => {
    setSessionId(id);
    setChatKey(k => k + 1);
    window.history.replaceState(null, "", `/?s=${id}`);
  };

  const handleNewChat = () => {
    setSessionId(null);
    setChatKey(k => k + 1);
    window.history.replaceState(null, "", "/");
  };

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden" }}>
      <Sidebar
        onNewChat={handleNewChat}
        onSelectSession={handleSelectSession}
        currentSessionId={sessionId}
      />
      <main style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, background: "var(--background)" }}>
        {/* Tab bar */}
        <div
          style={{
            borderBottom: `1px solid var(--border)`,
            padding: "0 1rem",
            display: "flex",
            gap: 0,
            background: "var(--background)",
          }}
        >
          <TabButton active={tab === "chat"} onClick={() => setTab("chat")}>
            <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
            Chat
          </TabButton>
          <TabButton active={tab === "routines"} onClick={() => setTab("routines")}>
            <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Routines
          </TabButton>
        </div>

        {/* Content */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
          {tab === "chat" ? <ChatContainer key={chatKey} sessionId={sessionId} pendingRoutinePrompt={pendingRoutinePrompt} onPromptConsumed={() => setPendingRoutinePrompt(null)} /> : <RoutinesManager onRunRoutine={(p) => { setPendingRoutinePrompt(p); setTab("chat"); }} />}
        </div>
      </main>
    </div>
  );
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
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
      }}
    >
      {children}
    </button>
  );
}
