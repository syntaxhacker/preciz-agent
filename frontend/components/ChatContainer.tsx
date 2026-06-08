"use client";

import { useRef, useEffect, useState } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import ChatMessage from "./ChatMessage";
import Greeting from "./Greeting";
import Suggestions from "./Suggestions";
import { saveSession } from "@/lib/api";
import type { UIMessage } from "ai";

interface Props {
  sessionId?: string | null;
  pendingRoutinePrompt?: string | null;
  onPromptConsumed?: () => void;
}

const SUGGESTION_RE = /<!--\s*SUGGESTIONS:\s*(\[[\s\S]*?\])\s*-->/;

function textFromParts(parts: UIMessage["parts"]): string {
  return parts.filter(p => p.type === "text").map(p => (p as any).text).join("");
}

function stripSuggestions(text: string): string {
  return text.replace(SUGGESTION_RE, "").trim();
}

export default function ChatContainer({ sessionId, pendingRoutinePrompt, onPromptConsumed }: Props) {
  const [input, setInput] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  const chat = useChat({
    ...(sessionId != null ? { id: sessionId } : {}),
    transport: new DefaultChatTransport({
      body: { model: "openrouter/owl-alpha", max_rounds: 12 },
    }),
    onError: (err) => console.error("useChat error:", err),
  });

  // Load session data on mount
  const sessionLoaded = useRef(false);
  useEffect(() => {
    if (sessionId && !sessionLoaded.current) {
      sessionLoaded.current = true;
      import("@/lib/api").then((api) =>
        api.fetchSession(sessionId).then((data) => {
          if (data?.messages?.length) {
            const msgs: UIMessage[] = data.messages.map((m: any, i: number) => ({
              id: `msg_${i}`,
              role: m.role,
              parts: [{ type: "text", text: m.content || "" }],
            }));
            console.log("[DUBUG] session loaded", sessionId, "msgs:", msgs.length, msgs.map(m => ({ id: m.id, role: m.role, textLen: (m.parts[0] as any)?.text?.length })));
            chat.setMessages(msgs);
          }
        })
      ).catch(() => {});
    }
  }, [sessionId]);

  const msgLen = chat.messages.length;
  const msgStatus = chat.status;
  const lastMsgId = chat.messages[chat.messages.length - 1]?.id;
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgLen, msgStatus]);

  const savedRef = useRef({ count: 0, id: "" });
  useEffect(() => {
    const last = chat.messages[chat.messages.length - 1];
    if (last?.role === "assistant" && chat.status === "ready" && msgLen > 0 &&
        (savedRef.current.count !== msgLen || savedRef.current.id !== chat.id)) {
      savedRef.current = { count: msgLen, id: chat.id };
      const text = stripSuggestions(textFromParts(last.parts));
      const textParts = last.parts.filter(p => p.type === "text");
      const textLen = textParts.reduce((a: number, b: any) => a + (b.text?.length || 0), 0);
      console.log("[DUBUG] auto-save", chat.id, "msgs:", msgLen, "last textParts:", textParts.length, "textLen:", textLen, "doubled?", textParts.length > 1 ? "YES" : "no");
      const isToolPart = (p: any) => p.type === "dynamic-tool" || p.type.startsWith("tool-");
      const flatMessages = chat.messages.flatMap(m => {
        if (m.role === "assistant" && m.parts.some(isToolPart)) {
          const text = stripSuggestions(textFromParts(m.parts));
          const toolMsgs = m.parts.filter(isToolPart).map((p: any) => ({
            role: "tool_result" as const,
            tool: p.toolName ?? p.type?.replace("tool-", "") ?? "tool",
            input: typeof p.input === "string" ? p.input : JSON.stringify(p.input ?? ""),
            content: p.output !== undefined ? (typeof p.output === "string" ? p.output : JSON.stringify(p.output)) : "",
          }));
          return text ? [{ role: "assistant", content: text }, ...toolMsgs] : toolMsgs;
        }
        return [{
          role: m.role,
          content: m.role === "assistant" ? stripSuggestions(textFromParts(m.parts)) : textFromParts(m.parts),
        }];
      });
      saveSession({
        id: chat.id,
        title: text.slice(0, 50) || "Chat",
        model: "openrouter/owl-alpha",
        created: new Date().toISOString(),
        updated: new Date().toISOString(),
        messages: flatMessages,
      }).catch(() => {});
    }
  }, [msgStatus, msgLen]);

  useEffect(() => {
    const last = chat.messages[chat.messages.length - 1];
    if (!last) { setSuggestions([]); return; }
    if (last.role === "assistant") {
      const text = textFromParts(last.parts);
      try {
        const m = text.match(SUGGESTION_RE);
        if (m) {
          const parsed = JSON.parse(m[1]);
          setSuggestions(Array.isArray(parsed) ? parsed : []);
          return;
        }
      } catch {}
      setSuggestions([]);
    } else {
      setSuggestions([]);
    }
  }, [msgLen, lastMsgId]);

  const isSendingRef = useRef(false);

  const sentRoutineRef = useRef(false);
  useEffect(() => {
    if (pendingRoutinePrompt && !sentRoutineRef.current && chat.status === "ready") {
      sentRoutineRef.current = true;
      const text = pendingRoutinePrompt;
      setInput("");
      chat.sendMessage({ text }).catch(() => {});
      onPromptConsumed?.();
    }
  }, [pendingRoutinePrompt, chat.status]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || chat.status === "submitted" || chat.status === "streaming" || isSendingRef.current) return;
    isSendingRef.current = true;
    setInput("");
    console.log("Sending message:", text);
    chat.sendMessage({ text })
      .catch((err: any) => console.error("sendMessage error:", err))
      .finally(() => { isSendingRef.current = false; });
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSuggestion = (s: string) => {
    if (chat.status === "submitted" || chat.status === "streaming") return;
    setSuggestions([]);
    console.log("Sending suggestion:", s);
    chat.sendMessage({ text: s }).catch((err: any) => console.error("sendMessage error:", err));
  };

  const isLoading = chat.status === "submitted" || chat.status === "streaming";

  // Auto-resize textarea
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 192) + "px";
    }
  }, [input]);

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0, background: "var(--background)" }}>
      {/* Messages area — takes all remaining space, scrolls */}
      <div style={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
        {chat.messages.length === 0 && !isLoading && (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              minHeight: "100%",
              padding: "4rem 1rem",
            }}
          >
            <Greeting />
          </div>
        )}
        <div
          style={{
            maxWidth: "56rem",
            margin: "0 auto",
            padding: "1.5rem 0.5rem",
            display: "flex",
            flexDirection: "column",
            gap: "1.25rem",
          }}
        >
          {chat.messages.map((msg, i) => (
            <ChatMessage
              key={msg.id || i}
              msg={msg}
              isLoading={isLoading && i === chat.messages.length - 1}
            />
          ))}

          {/* Error */}
          {chat.error && (
            <div
              style={{
                color: "var(--destructive)",
                fontSize: "0.8rem",
                padding: "0.5rem 0.75rem",
                background: "oklch(0.7 0.15 25 / 0.1)",
                borderRadius: "var(--radius)",
                border: `1px solid oklch(0.7 0.15 25 / 0.2)`,
              }}
            >
              Error: {chat.error.message}
            </div>
          )}

          {/* Suggestions */}
          {suggestions.length > 0 && (
            <div style={{ padding: "0 0.5rem" }}>
              <Suggestions suggestions={suggestions} onSelect={handleSuggestion} />
            </div>
          )}

          <div ref={bottomRef} style={{ minHeight: 24, minWidth: 24, flexShrink: 0 }} />
        </div>
      </div>

      {/* Input area — pinned to bottom */}
      <div
        style={{
          borderTop: `1px solid var(--border)`,
          padding: "0.75rem 1rem",
          background: "var(--background)",
          flexShrink: 0,
        }}
      >
        <div
          style={{
            maxWidth: "50rem",
            margin: "0 auto",
            borderRadius: "var(--radius)",
            border: `1px solid var(--border)`,
            background: "var(--card)",
            boxShadow: isLoading ? "var(--shadow-composer-focus)" : "var(--shadow-composer)",
            transition: "box-shadow 0.2s",
            overflow: "hidden",
          }}
        >
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="What would you like to know?"
            disabled={isLoading}
            rows={1}
            style={{
              width: "100%",
              padding: "0.75rem 0.875rem",
              border: "none",
              background: "transparent",
              color: "var(--foreground)",
              fontSize: "0.875rem",
              lineHeight: 1.5,
              outline: "none",
              resize: "none",
              minHeight: "2.5rem",
              maxHeight: "12rem",
              fontFamily: "inherit",
            }}
          />
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "flex-end",
              padding: "0 0.5rem 0.5rem",
            }}
          >
            <button
              onClick={isLoading ? undefined : handleSend}
              disabled={(!isLoading && !input.trim())}
              style={{
                width: 32,
                height: 32,
                borderRadius: "var(--radius)",
                border: "none",
                background: isLoading ? "var(--secondary)" : input.trim() ? "var(--primary)" : "var(--muted)",
                color: isLoading ? "var(--secondary-foreground)" : input.trim() ? "var(--primary-foreground)" : "var(--muted-foreground)",
                cursor: isLoading || !input.trim() ? "default" : "pointer",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                transition: "all 0.15s",
                flexShrink: 0,
              }}
              aria-label={isLoading ? "Stop" : "Send"}
            >
              {isLoading ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                  <rect x="6" y="6" width="12" height="12" rx="2" />
                </svg>
              ) : (
                <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14M12 5l7 7-7 7" />
                </svg>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
