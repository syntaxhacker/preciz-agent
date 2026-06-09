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
  const [input, setInput] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [editIndex, setEditIndex] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const chat = useChat({
    ...(sessionId != null ? { id: sessionId } : {}),
    transport: new DefaultChatTransport({
      body: { model, max_rounds: 12 },
    }),
    onError: (err) => console.error("useChat error:", err),
  });

  // Notify parent when a new session ID is generated (first auto-save)
  const sessionIdNotified = useRef(false);
  useEffect(() => {
    if (!sessionId && chat.id && !sessionIdNotified.current && chat.messages.length > 0 && chat.status === "ready") {
      sessionIdNotified.current = true;
      onSessionReady?.(chat.id);
    }
  }, [sessionId, chat.id, chat.messages.length, chat.status, onSessionReady]);

  // Load session data on mount
  const [backendRunning, setBackendRunning] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [streamingTool, setStreamingTool] = useState<{ name: string; input: string; output: string } | null>(null);
  const lastLoadedId = useRef<string | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  useEffect(() => {
    if (sessionId && sessionId !== lastLoadedId.current) {
      lastLoadedId.current = sessionId;
      setBackendRunning(false);
      setStreamingText("");
      setStreamingTool(null);
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
      import("@/lib/api").then((api) =>
        api.fetchSession(sessionId).then((data) => {
          if (data?.messages?.length) {
            const raw: UIMessage[] = data.messages.map((m: any, i: number) => {
              if (m.role === "tool_result" || (m.role === "tool" && (m.tool || m.input))) {
                const toolType = `tool-${m.tool || "tool"}`;
                return {
                  id: `msg_${i}`,
                  role: "tool" as "user" | "assistant" | "tool" | "system" | "function",
                  parts: [{
                    type: toolType,
                    toolCallId: `saved_${i}`,
                    toolName: m.tool || "tool",
                    input: m.input || "",
                    output: m.content || "",
                    state: "output-available" as const,
                  }],
                } as UIMessage;
              }
              return {
                id: `msg_${i}`,
                role: m.role,
                parts: [{ type: "text", text: m.content || "" }],
              } as UIMessage;
            });
            // Merge trailing tool messages back into their preceding assistant
            const msgs: UIMessage[] = [];
            for (let i = 0; i < raw.length; i++) {
              const m = raw[i];
              if ((m as any).role === "assistant") {
                const merged = {
                  id: m.id,
                  role: "assistant" as const,
                  parts: [...m.parts],
                };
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
            console.log("[DUBUG] session loaded", sessionId, "msgs:", msgs.length, msgs.map(m => ({ id: m.id, role: m.role, parts: m.parts.map((p: any) => ({ type: p.type, hasInput: !!(p as any).input, hasOutput: !!(p as any).output, textLen: (p as any).text?.length })) })));
            chat.setMessages(msgs);
          }
          if (data?.status === "running") {
            setBackendRunning(true);
            setStreamingText("");
            const es = new EventSource(`/api/chat/stream/${sessionId}`);
            eventSourceRef.current = es;
            es.onmessage = (ev) => {
              try {
                const d = JSON.parse(ev.data);
                if (d.type === "text-delta") {
                  setStreamingText(prev => prev + d.delta);
                } else if (d.type === "text-end") {
                  // text segment complete — keep accumulated text
                } else if (d.type === "text-start") {
                  // new text segment starting (after tool call)
                } else if (d.type === "tool-input-start") {
                  setStreamingTool({ name: d.toolName, input: "", output: "" });
                } else if (d.type === "tool-input-available") {
                  setStreamingTool(prev => prev ? { ...prev, input: d.input } : null);
                } else if (d.type === "tool-output-available") {
                  setStreamingTool(prev => prev ? { ...prev, output: d.output } : null);
                } else if (d.type === "finish") {
                  es.close();
                  eventSourceRef.current = null;
                  api.fetchSession(sessionId).then((updated) => {
                    setBackendRunning(false);
                    setStreamingText("");
                    setStreamingTool(null);
                    if (updated?.messages?.length) {
                      const raw2: UIMessage[] = updated.messages.map((m: any, i: number) => {
                        if (m.role === "tool_result" || (m.role === "tool" && (m.tool || m.input))) {
                          return {
                            id: `msg_${i}`,
                            role: "tool" as const,
                            parts: [{
                              type: `tool-${m.tool || "tool"}`,
                              toolCallId: `saved_${i}`,
                              toolName: m.tool || "tool",
                              input: m.input || "",
                              output: m.content || "",
                              state: "output-available" as const,
                            }],
                          } as unknown as UIMessage;
                        }
                        return {
                          id: `msg_${i}`,
                          role: m.role,
                          parts: [{ type: "text", text: m.content || "" }],
                        } as unknown as UIMessage;
                      });
                      const msgs2: UIMessage[] = [];
                      for (let i = 0; i < raw2.length; i++) {
                        const m = raw2[i];
                        if ((m as any).role === "assistant") {
                          const merged = {
                            id: m.id,
                            role: "assistant" as const,
                            parts: [...m.parts],
                          };
                          let j = i + 1;
                          while (j < raw2.length && (raw2[j] as any).role === "tool") {
                            merged.parts.push(...raw2[j].parts);
                            j++;
                          }
                          msgs2.push(merged as any as UIMessage);
                          i = j - 1;
                        } else {
                          msgs2.push(m);
                        }
                      }
                      chat.setMessages(msgs2);
                    }
                  });
                }
              } catch {}
            };
            es.onerror = () => {
              setBackendRunning(false);
              es.close();
              eventSourceRef.current = null;
            };
          }
        })
      ).catch(() => {});
    }
    return () => {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
    };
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
      const toToolResult = (p: any) => ({
        role: "tool_result" as const,
        tool: p.toolName ?? p.type?.replace("tool-", "") ?? "tool",
        input: typeof p.input === "string" ? p.input : JSON.stringify(p.input ?? ""),
        content: p.output !== undefined ? (typeof p.output === "string" ? p.output : JSON.stringify(p.output)) : "",
      });
      const isToolPart = (p: any) => p.type === "dynamic-tool" || p.type.startsWith("tool-");
      const flatMessages = chat.messages.flatMap(m => {
        const role = (m as any).role as string;
        if (role === "tool" && m.parts.some(isToolPart)) {
          return m.parts.filter(isToolPart).map(toToolResult);
        }
        if (m.role === "assistant" && m.parts.some(isToolPart)) {
          console.log("[DUBUG] interleave save — parts:", m.parts.map((p: any) => ({ type: p.type, isTool: isToolPart(p) })));
          const result: any[] = [];
          let buf = "";
          for (const p of m.parts) {
            if (isToolPart(p)) {
              if (buf) { result.push({ role: "assistant", content: buf }); buf = ""; }
              result.push(toToolResult(p as any));
            } else if (p.type === "text") {
              buf += (p as any).text || "";
            }
          }
          if (buf) { result.push({ role: "assistant", content: buf }); }
          return result.length > 0 ? result : [{ role: "assistant", content: "" }];
        }
        return [{
          role: m.role,
          content: textFromParts(m.parts),
        }];
      });
      saveSession({
        id: chat.id,
        title: text.slice(0, 50) || "Chat",
        model,
        created: new Date().toISOString(),
        updated: new Date().toISOString(),
        messages: flatMessages,
      }).catch(() => {});
    }
  }, [msgStatus, msgLen]);

  const lastSuggestionMsgId = useRef<string | undefined>(undefined);

  useEffect(() => {
    const last = chat.messages[chat.messages.length - 1] as any;
    if (!last || last.role !== "assistant") { setSuggestions([]); return; }
    if (last.id === lastSuggestionMsgId.current) return;
    const text = textFromParts(last.parts);
    const idx = text.lastIndexOf("<!-- SUGGESTIONS:");
    if (idx !== -1) {
      const start = text.indexOf("[", idx);
      const end = text.indexOf("]", start);
      if (start !== -1 && end !== -1) {
        try {
          const parsed = JSON.parse(text.substring(start, end + 1));
          if (Array.isArray(parsed)) {
            setSuggestions(parsed);
            lastSuggestionMsgId.current = last.id;
            return;
          }
        } catch {}
      }
    }
    setSuggestions([]);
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

  const handleEdit = (index: number, _text: string) => {
    if (chat.status === "submitted" || chat.status === "streaming") return;
    setEditIndex(index);
  };

  const handleEditSubmit = (index: number, text: string) => {
    if (chat.status === "submitted" || chat.status === "streaming" || isSendingRef.current) return;
    isSendingRef.current = true;
    setEditIndex(null);
    chat.setMessages(chat.messages.slice(0, index));
    chat.sendMessage({ text })
      .catch((err: any) => console.error("sendMessage error:", err))
      .finally(() => { isSendingRef.current = false; });
  };

  const handleEditCancel = () => {
    setEditIndex(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Escape" && editIndex !== null) {
      e.preventDefault();
      setEditIndex(null);
      setInput("");
      return;
    }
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
              index={i}
              isLoading={isLoading && i === chat.messages.length - 1}
              isEditing={editIndex === i}
              onEdit={handleEdit}
              onEditSubmit={handleEditSubmit}
              onEditCancel={handleEditCancel}
              onShowMermaid={onShowMermaid}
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

          {backendRunning && !isLoading && (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
              {streamingTool && (
                <div
                  style={{
                    background: "var(--card)",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    padding: "0.75rem",
                    fontSize: "0.78rem",
                  }}
                >
                  <div style={{ fontWeight: 600, marginBottom: "0.3rem", color: "var(--foreground)" }}>
                    🛠 {streamingTool.name}
                  </div>
                  {streamingTool.input && (
                    <div style={{ marginBottom: "0.3rem", color: "var(--muted-foreground)", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
                      <span style={{ opacity: 0.6 }}>Input:</span> {streamingTool.input}
                    </div>
                  )}
                  {streamingTool.output && (
                    <div style={{ color: "var(--muted-foreground)", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
                      <span style={{ opacity: 0.6 }}>Output:</span> {streamingTool.output.slice(0, 500)}{streamingTool.output.length > 500 ? "..." : ""}
                    </div>
                  )}
                  {!streamingTool.output && (
                    <span style={{ display: "inline-block", width: 6, height: 6, borderRadius: "50%", background: "var(--green)", animation: "pulse 1.5s ease-in-out infinite", marginTop: "0.3rem" }} />
                  )}
                </div>
              )}
              {streamingText && (
                <div
                  style={{
                    background: "var(--card)",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    padding: "0.75rem",
                    fontSize: "0.85rem",
                    color: "var(--foreground)",
                    lineHeight: 1.6,
                    whiteSpace: "pre-wrap",
                  }}
                >
                  {streamingText}
                  <span style={{ display: "inline-block", width: 6, height: 6, borderRadius: "50%", background: "var(--green)", animation: "pulse 1.5s ease-in-out infinite", marginLeft: "0.3rem" }} />
                </div>
              )}
              {!streamingText && !streamingTool && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: "0.4rem",
                    fontSize: "0.8rem",
                    color: "var(--green)",
                    padding: "0.5rem",
                  }}
                >
                  <span style={{ display: "inline-block", width: 8, height: 8, borderRadius: "50%", background: "var(--green)", animation: "pulse 1.5s ease-in-out infinite" }} />
                  Backend is processing...
                </div>
              )}
            </div>
          )}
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
        {apiOk === false && (
          <div
            style={{
              maxWidth: "50rem",
              margin: "0 auto 0.75rem",
              padding: "0.75rem 1rem",
              borderRadius: "var(--radius)",
              background: "oklch(0.7 0.15 25 / 0.1)",
              border: `1px solid oklch(0.7 0.15 25 / 0.2)`,
              fontSize: "0.8rem",
              color: "var(--destructive)",
              textAlign: "center",
            }}
          >
            ⚠ Server offline. Check that the API is running on port 8000.
            <button
              onClick={onCheckApi}
              style={{
                marginLeft: "0.5rem",
                padding: "0.2rem 0.5rem",
                borderRadius: "0.3rem",
                border: "1px solid oklch(0.7 0.15 25 / 0.3)",
                background: "transparent",
                color: "var(--destructive)",
                cursor: "pointer",
                fontSize: "0.75rem",
              }}
            >
              Retry
            </button>
          </div>
        )}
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
            opacity: apiOk === false ? 0.5 : 1,
            pointerEvents: apiOk === false ? "none" : undefined,
          }}
        >
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={editIndex !== null ? "Editing message..." : apiOk === false ? "Server offline..." : "What would you like to know?"}
            disabled={isLoading || apiOk === false}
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
            <span style={{ fontSize: "0.6rem", color: "var(--muted-foreground)", marginRight: "auto", paddingLeft: "0.25rem", opacity: 0.5 }}>
              {model.replace(/^openrouter\//, "")}
            </span>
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
