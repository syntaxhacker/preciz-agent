"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import { useChat } from "@/lib/chat-store";
import { useChatStream } from "@/lib/use-chat-stream";
import { saveSession, fetchSession } from "@/lib/api";
import ChatMessage from "./ChatMessage";
import Suggestions from "./Suggestions";

export default function ChatContainer() {
  const chat = useChat();
  const { send } = useChatStream();
  const [input, setInput] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const SUGGESTION_RE = /<!--\s*SUGGESTIONS:\s*(\[.*?\])\s*-->/;

  // Auto-scroll to bottom
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat.messages]);

  // Parse suggestions from last assistant message
  useEffect(() => {
    const last = chat.messages[chat.messages.length - 1];
    if (last?.role === "assistant") {
      try {
        const m = last.content.match(SUGGESTION_RE);
        if (m) {
          const parsed = JSON.parse(m[1]);
          setSuggestions(Array.isArray(parsed) ? parsed : []);
        } else {
          setSuggestions([]);
        }
      } catch {
        setSuggestions([]);
      }
    } else {
      setSuggestions([]);
    }
  }, [chat.messages]);

  // Save session after assistant response
  const lastMsg = chat.messages[chat.messages.length - 1];
  useEffect(() => {
    if (lastMsg?.role === "assistant" && chat.sessionId && !chat.isLoading) {
      const title = chat.sessionTitle || lastMsg.content.slice(0, 50);
      saveSession({
        id: chat.sessionId,
        title,
        model: "",
        created: new Date().toISOString(),
        updated: new Date().toISOString(),
        messages: chat.messages,
      }).catch(() => {});
    }
  }, [lastMsg?.role === "assistant" && !chat.isLoading]);

  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || chat.isLoading) return;
    setInput("");
    if (!chat.sessionId) {
      chat.setSessionId(crypto.randomUUID().slice(0, 8));
      chat.setMessages([]);
    }
    chat.addMessage({ role: "user", content: text });
    // Wait a tick for state to update
    await new Promise((r) => setTimeout(r, 0));
    // Trigger streaming
    const msgs = [...chat.messages, { role: "user" as const, content: text }];
    send(msgs, "openrouter/owl-alpha");
  }, [input, chat, send]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSuggestion = useCallback(async (s: string) => {
    if (chat.isLoading) return;
    const userMsg = { role: "user" as const, content: s };
    chat.addMessage(userMsg);
    setSuggestions([]);
    await new Promise((r) => setTimeout(r, 0));
    send([...chat.messages, userMsg], "openrouter/owl-alpha");
  }, [chat, send]);

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
      {/* Messages area */}
      <div style={{ flex: 1, overflowY: "auto", padding: "1rem" }}>
        {chat.messages.length === 0 && (
          <div style={{ textAlign: "center", marginTop: "4rem", color: "var(--sidebar-muted)" }}>
            <p style={{ fontSize: "1.5rem", margin: 0 }}>🧠</p>
            <p>Ask about markets, stocks, Reddit trends...</p>
          </div>
        )}
        {chat.messages.map((msg, i) => (
          <ChatMessage key={i} msg={msg} />
        ))}

        {/* Suggestions */}
        <Suggestions suggestions={suggestions} onSelect={handleSuggestion} />
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div style={{
        borderTop: "1px solid var(--border)", padding: "0.75rem 1rem",
        background: "var(--chat-bg)",
      }}>
        <div style={{ display: "flex", gap: "0.5rem", maxWidth: "50rem", margin: "0 auto" }}>
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about markets, stocks, Reddit trends..."
            disabled={chat.isLoading}
            style={{
              flex: 1, padding: "0.6rem 0.9rem", borderRadius: "0.5rem",
              border: "1px solid var(--border)", background: "#1a1a1a",
              color: "#eee", fontSize: "0.88rem", outline: "none",
            }}
          />
          <button
            onClick={handleSend}
            disabled={chat.isLoading || !input.trim()}
            style={{
              padding: "0.6rem 1.2rem", borderRadius: "0.5rem",
              border: "none", background: chat.isLoading ? "#333" : "#5b9aff",
              color: "#fff", cursor: chat.isLoading ? "not-allowed" : "pointer",
              fontWeight: 600, fontSize: "0.88rem",
            }}
          >
            {chat.isLoading ? (
              <span style={{ display: "flex", gap: "0.15rem" }}>
                <span className="typing-dot">.</span>
                <span className="typing-dot">.</span>
                <span className="typing-dot">.</span>
              </span>
            ) : "➤"}
          </button>
        </div>
      </div>
    </div>
  );
}
