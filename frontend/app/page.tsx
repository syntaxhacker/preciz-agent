"use client";

import { useState, useEffect, useCallback } from "react";
import Sidebar from "@/components/Sidebar";
import ChatContainer from "@/components/ChatContainer";
import RoutinesManager from "@/components/RoutinesManager";
import { useChat } from "@/lib/chat-store";

export default function Home() {
  const [tab, setTab] = useState<"chat" | "routines">("chat");
  const chat = useChat();

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden" }}>
      <Sidebar onNewChat={() => chat.clear()} />
      <main style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <div style={{ borderBottom: "1px solid var(--border)", padding: "0 1rem", display: "flex", gap: 0 }}>
          <TabButton active={tab === "chat"} onClick={() => setTab("chat")}>💬 Chat</TabButton>
          <TabButton active={tab === "routines"} onClick={() => setTab("routines")}>⏰ Routines</TabButton>
        </div>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
          {tab === "chat" ? <ChatContainer /> : <RoutinesManager />}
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
        padding: "0.6rem 1.2rem",
        border: "none",
        borderBottom: active ? "2px solid #5b9aff" : "2px solid transparent",
        background: "transparent",
        color: active ? "#fff" : "var(--sidebar-muted)",
        cursor: "pointer",
        fontSize: "0.9rem",
        fontWeight: active ? 600 : 400,
      }}
    >
      {children}
    </button>
  );
}
