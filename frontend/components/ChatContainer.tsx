"use client";

import { useRef, useEffect, useState, useMemo, useCallback } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import ChatMessage from "./ChatMessage";
import Greeting from "./Greeting";
import Suggestions from "./Suggestions";
import { saveSession, getUserId } from "@/lib/api";
import type { UIMessage } from "ai";

interface Props {
  sessionId?: string | null;
  model: string;
  pendingRoutinePrompt?: string | null;
  onPromptConsumed?: () => void;
  apiOk?: boolean | null;
  onCheckApi?: () => void;
  onSessionReady?: (id: string) => void;
  onShowMermaid?: (code: string) => void;
}

function textFromParts(parts: UIMessage["parts"]): string {
  return parts.filter(p => p.type === "text").map(p => (p as any).text).join("");
}

function stripSuggestions(text: string): string {
  const idx = text.indexOf("<!-- SUGGESTIONS:");
  if (idx === -1) return text;
  const end = text.indexOf("-->", idx);
  if (end === -1) return text.substring(0, idx).trim();
  return (text.substring(0, idx) + text.substring(end + 3)).trim();
}

export default function ChatContainer({ sessionId, model, pendingRoutinePrompt, onPromptConsumed, apiOk, onCheckApi, onSessionReady, onShowMermaid }: Props) {
  const [editIndex, setEditIndex] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const chat = useChat({
    ...(sessionId != null ? { id: sessionId } : {}),
    transport: new DefaultChatTransport({
      body: { model, max_rounds: 12, user_id: getUserId() },
    }),
    experimental_throttle: 50, // batch token updates every 50ms for smoother UI
    onError: (err) => console.error("useChat error:", err),
  });

  // Notify parent when a new session ID is generated
  const sessionIdNotified = useRef(false);
  useEffect(() => {
    if (!sessionId && chat.id && !sessionIdNotified.current && chat.messages.length > 0 && chat.status === "ready") {
      sessionIdNotified.current = true;
      onSessionReady?.(chat.id);
    }
  }, [sessionId, chat.id, chat.messages.length, chat.status, onSessionReady]);

  // Load session data when sessionId changes
  const lastLoadedId = useRef<string | null>(null);
  useEffect(() => {
    if (sessionId && sessionId !== lastLoadedId.current) {
      lastLoadedId.current = sessionId;
      import("@/lib/api").then((api) =>
        api.fetchSession(sessionId).then((data) => {
          if (data?.created) createdRef.current = data.created;
          if (data?.messages?.length) {
            const raw: UIMessage[] = data.messages.map((m: any, i: number) => {
              if (m.role === "tool_result" || (m.role === "tool" && (m.tool || m.input))) {
                return {
                  id: `msg_${i}`,
                  role: "tool" as any,
                  parts: [{
                    type: `tool-${m.tool || "tool"}` as any,
                    toolCallId: `saved_${i}`,
                    toolName: m.tool || "tool",
                    input: m.input || "",
                    output: m.content || "",
                    state: "output-available" as const,
                  }],
                } as any;
              }
              return {
                id: `msg_${i}`,
                role: m.role,
                parts: [{ type: "text", text: m.content || "" }],
              } as any;
            });
            // Merge trailing tool messages back into their preceding assistant
            const msgs: UIMessage[] = [];
            for (let i = 0; i < raw.length; i++) {
              const m = raw[i];
              if ((m as any).role === "assistant") {
                const merged = { id: m.id, role: "assistant" as const, parts: [...m.parts] };
                let j = i + 1;
                while (j < raw.length && (raw[j] as any).role === "tool") {
                  merged.parts.push(...raw[j].parts);
                  j++;
                }
                msgs.push(merged as any as UIMessage);
                i = j - 1;
              } else {
                msgs.push(m);
              }
            }
            chat.setMessages(msgs);
          }
        })
      ).catch(() => {});
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  // Auto-scroll: use "auto" during streaming (no CSS animation blocking main thread)
  const isLoading = chat.status === "submitted" || chat.status === "streaming";
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: isLoading ? "auto" : "smooth" });
  }, [chat.messages.length, chat.status, isLoading]);

  // Auto-save
  const savedRef = useRef({ count: 0, id: "" });
  const createdRef = useRef("");
  useEffect(() => {
    const last = chat.messages[chat.messages.length - 1];
    if (last?.role === "assistant" && chat.status === "ready" && chat.messages.length > 0 &&
        (savedRef.current.count !== chat.messages.length || savedRef.current.id !== chat.id)) {
      savedRef.current = { count: chat.messages.length, id: chat.id };
      const text = stripSuggestions(textFromParts(last.parts));
      const flatMessages = chat.messages.flatMap(m => {
        const isToolPart = (p: any) => p.type === "dynamic-tool" || p.type.startsWith("tool-");
        const role = (m as any).role as string;
        if (role === "tool" && m.parts.some(isToolPart)) {
          return m.parts.filter(isToolPart).map((p: any) => ({
            role: "tool_result" as const,
            tool: p.toolName ?? p.type?.replace("tool-", "") ?? "tool",
            input: typeof p.input === "string" ? p.input : JSON.stringify(p.input ?? ""),
            content: p.output !== undefined ? (typeof p.output === "string" ? p.output : JSON.stringify(p.output)) : "",
          }));
        }
        if (m.role === "assistant" && m.parts.some(isToolPart)) {
          const result: any[] = [];
          let buf = "";
          for (const p of m.parts) {
            if (isToolPart(p)) {
              if (buf) { result.push({ role: "assistant", content: buf }); buf = ""; }
              result.push({
                role: "tool_result" as const,
                tool: (p as any).toolName ?? (p as any).type?.replace("tool-", "") ?? "tool",
                input: typeof (p as any).input === "string" ? (p as any).input : JSON.stringify((p as any).input ?? ""),
                content: (p as any).output !== undefined ? (typeof (p as any).output === "string" ? (p as any).output : JSON.stringify((p as any).output)) : "",
              });
            } else if (p.type === "text") {
              buf += (p as any).text || "";
            }
          }
          if (buf) { result.push({ role: "assistant", content: buf }); }
          return result.length > 0 ? result : [{ role: "assistant", content: "" }];
        }
        return [{ role: m.role, content: textFromParts(m.parts) }];
      });
      saveSession({
        id: chat.id,
        title: text.slice(0, 50) || "Chat",
        model,
        created: createdRef.current || new Date().toISOString(),
        updated: new Date().toISOString(),
        messages: flatMessages,
      }).catch(() => {});
    }
  }, [chat.status, chat.messages.length, chat.id, model]);

  // Suggestions
  const lastMsg = chat.messages[chat.messages.length - 1] as any;
  const lastMsgParts = lastMsg?.parts;
  const suggestions = useMemo(() => {
    if (!lastMsg || lastMsg.role !== "assistant") return [];
    const text = textFromParts(lastMsgParts);
    const idx = text.lastIndexOf("<!-- SUGGESTIONS:");
    if (idx !== -1) {
      const start = text.indexOf("[", idx);
      const end = text.indexOf("]", start);
      if (start !== -1 && end !== -1) {
        try {
          const parsed = JSON.parse(text.substring(start, end + 1));
          if (Array.isArray(parsed)) return parsed;
        } catch {}
      }
    }
    return [];
  }, [lastMsg, lastMsgParts]);

  // Send
  const isSendingRef = useRef(false);
  const handleSend = useCallback((text: string) => {
    const trimmed = text.trim();
    if (!trimmed || chat.status === "submitted" || chat.status === "streaming" || isSendingRef.current) return;
    isSendingRef.current = true;
    chat.sendMessage({ text: trimmed })
      .catch((err: any) => console.error("sendMessage error:", err))
      .finally(() => { isSendingRef.current = false; });
  }, [chat.status, chat.sendMessage, chat.setMessages]);

  const handleEdit = useCallback((index: number, _text: string) => {
    if (chat.status === "submitted" || chat.status === "streaming") return;
    setEditIndex(index);
  }, [chat.status]);

  const handleEditSubmit = useCallback((index: number, text: string) => {
    if (chat.status === "submitted" || chat.status === "streaming" || isSendingRef.current) return;
    isSendingRef.current = true;
    setEditIndex(null);
    chat.setMessages(chat.messages.slice(0, index));
    chat.sendMessage({ text })
      .catch((err: any) => console.error("sendMessage error:", err))
      .finally(() => { isSendingRef.current = false; });
  }, [chat.status, chat.sendMessage, chat.setMessages, chat.messages]);

  const handleEditCancel = useCallback(() => setEditIndex(null), []);

  const handleSuggestion = useCallback((s: string) => {
    if (chat.status === "submitted" || chat.status === "streaming") return;
    chat.sendMessage({ text: s }).catch((err: any) => console.error("sendMessage error:", err));
  }, [chat.status, chat.sendMessage]);

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0, background: "var(--background)" }}>
      <div style={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
        {chat.messages.length === 0 && !isLoading && (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: "100%", padding: "4rem 1rem" }}>
            <Greeting />
          </div>
        )}
        <div style={{ maxWidth: "56rem", margin: "0 auto", padding: "1.5rem 0.5rem", display: "flex", flexDirection: "column", gap: "1.25rem" }}>
          {chat.messages.map((msg, i) => (
            <ChatMessage
              key={msg.id || i}
              msg={msg}
              index={i}
              isLoading={isLoading && i === chat.messages.length - 1}
              isEditing={editIndex === i}
              onEdit={handleEdit}
              onEditSubmit={handleEditSubmit}
              onEditCancel={handleEditCancel}
              onShowMermaid={onShowMermaid}
            />
          ))}

          {chat.error && (
            <div style={{ color: "var(--destructive)", fontSize: "0.8rem", padding: "0.5rem 0.75rem", background: "oklch(0.7 0.15 25 / 0.1)", borderRadius: "var(--radius)", border: `1px solid oklch(0.7 0.15 25 / 0.2)` }}>
              Error: {chat.error.message}
            </div>
          )}

          {suggestions.length > 0 && (
            <div style={{ padding: "0 0.5rem" }}>
              <Suggestions suggestions={suggestions} onSelect={handleSuggestion} />
            </div>
          )}

          <div ref={bottomRef} style={{ minHeight: 24, minWidth: 24, flexShrink: 0 }} />
        </div>
      </div>

      <ChatInput isLoading={isLoading} apiOk={apiOk} model={model} onSend={handleSend} onCheckApi={onCheckApi} />
    </div>
  );
}

function ChatInput({ isLoading, apiOk, model, onSend, onCheckApi }: {
  isLoading: boolean;
  apiOk: boolean | null | undefined;
  model: string;
  onSend: (text: string) => void;
  onCheckApi?: () => void;
}) {
  const [input, setInput] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const resize = () => {
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 192) + "px";
    }
  };

  const handleSend = () => {
    const text = input.trim();
    if (!text || isLoading) return;
    onSend(text);
    setInput("");
    const el = textareaRef.current;
    if (el) el.style.height = "auto";
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div style={{ borderTop: `1px solid var(--border)`, padding: "0.75rem 1rem", background: "var(--background)", flexShrink: 0 }}>
      {apiOk === false && (
        <div style={{ maxWidth: "50rem", margin: "0 auto 0.75rem", padding: "0.75rem 1rem", borderRadius: "var(--radius)", background: "oklch(0.7 0.15 25 / 0.1)", border: `1px solid oklch(0.7 0.15 25 / 0.2)`, fontSize: "0.8rem", color: "var(--destructive)", textAlign: "center" }}>
          ⚠ Server offline. Check that the API is running on port 8000.
          <button onClick={onCheckApi} style={{ marginLeft: "0.5rem", padding: "0.2rem 0.5rem", borderRadius: "0.3rem", border: "1px solid oklch(0.7 0.15 25 / 0.3)", background: "transparent", color: "var(--destructive)", cursor: "pointer", fontSize: "0.75rem" }}>
            Retry
          </button>
        </div>
      )}
      <div style={{ maxWidth: "50rem", margin: "0 auto", borderRadius: "var(--radius)", border: `1px solid var(--border)`, background: "var(--card)", boxShadow: isLoading ? "var(--shadow-composer-focus)" : "var(--shadow-composer)", transition: "box-shadow 0.2s", overflow: "hidden", opacity: apiOk === false ? 0.5 : 1, pointerEvents: apiOk === false ? "none" : undefined }}>
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => { setInput(e.target.value); resize(); }}
          onKeyDown={handleKeyDown}
          placeholder={apiOk === false ? "Server offline..." : "What would you like to know?"}
          disabled={isLoading || apiOk === false}
          rows={1}
          style={{ width: "100%", padding: "0.75rem 0.875rem", border: "none", background: "transparent", color: "var(--foreground)", fontSize: "0.875rem", lineHeight: 1.5, outline: "none", resize: "none", minHeight: "2.5rem", maxHeight: "12rem", fontFamily: "inherit" }}
        />
        <div style={{ display: "flex", alignItems: "center", justifyContent: "flex-end", padding: "0 0.5rem 0.5rem" }}>
          <span style={{ fontSize: "0.6rem", color: "var(--muted-foreground)", marginRight: "auto", paddingLeft: "0.25rem", opacity: 0.5 }}>
            {model.replace(/^openrouter\//, "")}
          </span>
          <button
            onClick={isLoading ? undefined : handleSend}
            disabled={(!isLoading && !input.trim())}
            style={{ width: 32, height: 32, borderRadius: "var(--radius)", border: "none", background: isLoading ? "var(--secondary)" : input.trim() ? "var(--primary)" : "var(--muted)", color: isLoading ? "var(--secondary-foreground)" : input.trim() ? "var(--primary-foreground)" : "var(--muted-foreground)", cursor: isLoading || !input.trim() ? "default" : "pointer", display: "flex", alignItems: "center", justifyContent: "center", transition: "all 0.15s", flexShrink: 0 }}
            aria-label={isLoading ? "Stop" : "Send"}
          >
            {isLoading ? (
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>
            ) : (
              <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14M12 5l7 7-7 7" /></svg>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}