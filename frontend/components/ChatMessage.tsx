"use client";

import type { UIMessage } from "ai";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import rehypeRaw from "rehype-raw";
import SparklesIcon from "./SparklesIcon";
import Shimmer from "./Shimmer";
import React, { useState, useMemo } from "react";
import { TOOL_ICONS } from "./ToolIcons";
import { TOOL_LABEL, TOOL_ACCENT } from "../types";
import { MAX_OUTPUT_PREVIEW } from "@/lib/constants";

const remarkPlugins = [remarkGfm];
const rehypePlugins = [rehypeHighlight, rehypeRaw];

const baseComponents: Parameters<typeof ReactMarkdown>[0]["components"] = {
  code({ className, children, ...props }) {
    if (className?.includes("language-mermaid")) {
      return (
        <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", padding: "0.25rem 0.6rem", borderRadius: "0.25rem", background: "var(--muted)", border: "1px solid var(--border)", color: "var(--muted-foreground)", fontSize: "0.78rem" }}>
          📊 Mermaid diagram
        </span>
      );
    }
    return <code className={className} {...props}>{children}</code>;
  },
};

interface Props {
  msg: UIMessage;
  isLoading?: boolean;
  index?: number;
  isEditing?: boolean;
  onEdit?: (index: number, text: string) => void;
  onEditSubmit?: (index: number, text: string) => void;
  onEditCancel?: () => void;
  onShowMermaid?: (code: string) => void;
}

function textContent(msg: UIMessage): string {
  return msg.parts
    .filter((p): p is { type: "text"; text: string } => p.type === "text")
    .map((p) => p.text)
    .join("");
}

function stripSuggestions(text: string): string {
  const idx = text.indexOf("<!-- SUGGESTIONS:");
  if (idx === -1) return text;
  const end = text.indexOf("-->", idx);
  if (end === -1) return text.substring(0, idx).trim();
  return (text.substring(0, idx) + text.substring(end + 3)).trim();
}

function formatCitations(text: string): string {
  const sourcesIdx = text.search(/##\s*(?:📚\s*)?Sources/i);
  if (sourcesIdx === -1) return text;
  const body = text.substring(0, sourcesIdx);
  let sources = text.substring(sourcesIdx);
  sources = sources.replace(/^\[(\d+)\]/gm, (_, n) => `<a id="source-${n}"></a>[${n}]`);
  const formatted = body.replace(/(?:\[(\d+)\])+(?!\()/g, (match) => {
    const nums = [...match.matchAll(/\[(\d+)\]/g)].map(m => m[1]);
    return nums.map(n => `<a href="#source-${n}" data-source-ref="${n}" style="text-decoration:none;font-size:0.75em;color:var(--muted-foreground);vertical-align:super">[${n}]</a>`).join(" ");
  });
  return formatted + sources;
}

function handleSourceClick(e: React.MouseEvent) {
  const el = (e.target as HTMLElement).closest?.("[data-source-ref]") as HTMLElement | null;
  if (el) {
    e.preventDefault();
    const id = el.getAttribute("data-source-ref");
    if (id) document.getElementById(`source-${id}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

function hasToolParts(msg: UIMessage): boolean {
  return msg.parts.some((p) => p.type === "dynamic-tool" || p.type.startsWith("tool-"));
}

const STATUS_LABELS: Record<string, string> = {
  "input-available": "Running",
  "input-streaming": "Pending",
  "output-available": "Completed",
  "output-error": "Error",
  "output-denied": "Denied",
};

const STATUS_COLORS: Record<string, string> = {
  "input-available": "#eab308",
  "input-streaming": "var(--muted-foreground)",
  "output-available": "#22c55e",
  "output-error": "#ef4444",
  "output-denied": "#f97316",
};

function StatusBadge({ state }: { state: string }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.375rem", padding: "0.125rem 0.5rem", borderRadius: "9999px", fontSize: "0.7rem", background: "var(--secondary)", color: "var(--secondary-foreground)", fontWeight: 500 }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: STATUS_COLORS[state] ?? "var(--muted-foreground)", animation: state === "input-available" ? "thinking-dot 1.4s ease-in-out infinite" : undefined }} />
      {STATUS_LABELS[state] ?? state}
    </span>
  );
}

const ToolPart = React.memo(function ToolPart({ p }: { p: any }) {
  const [open, setOpen] = useState(false);
  const state = p.state ?? "input-available";
  const toolName = p.toolName ?? p.type?.replace("tool-", "") ?? "tool";
  const isError = state === "output-error";
  const Icon = TOOL_ICONS[toolName];
  const label = TOOL_LABEL[toolName] ?? toolName;
  const accent = TOOL_ACCENT[toolName] ?? "var(--muted-foreground)";
  const displayInput = typeof p.input === "string" ? p.input : p.input !== undefined ? JSON.stringify(p.input, null, 2) : "";
  const displayOutput = isError ? String(p.errorText || "") : typeof p.output === "string" ? p.output : p.output ? JSON.stringify(p.output, null, 2) : "";

  return (
    <div style={{ marginBottom: "0.75rem" }}>
      <button onClick={() => setOpen(!open)} style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem", padding: "0.2rem 0.6rem", borderRadius: "9999px", border: `1px solid ${accent}33`, background: `${accent}0a`, color: "var(--foreground)", cursor: "pointer", fontSize: "0.78rem", lineHeight: 1.4 }}>
        {Icon && <Icon size={15} />}
        <span style={{ fontWeight: 500 }}>{label}</span>
        <span style={{ width: 5, height: 5, borderRadius: "50%", background: STATUS_COLORS[state] ?? "var(--muted-foreground)", display: "inline-block", animation: state === "input-available" ? "thinking-dot 1.4s ease-in-out infinite" : undefined }} />
        <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="var(--muted-foreground)" strokeWidth="2" style={{ transition: "transform 0.2s", transform: open ? "rotate(180deg)" : "rotate(0deg)" }}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {open && (
        <div style={{ marginTop: "0.35rem", borderLeft: `3px solid ${accent}`, borderRadius: "0 var(--radius) var(--radius) 0", padding: "0.5rem 0.75rem", background: "var(--muted)", animation: "fade-up 0.15s ease both" }}>
          {displayInput && (
            <div style={{ marginBottom: "0.5rem" }}>
              <h4 style={{ fontSize: "0.6rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--muted-foreground)", margin: "0 0 0.35rem 0" }}>Parameters</h4>
              <pre style={{ background: "var(--background)", padding: "0.35rem 0.6rem", borderRadius: "var(--radius)", fontSize: "0.68rem", overflow: "auto", margin: 0, lineHeight: 1.45, fontFamily: "SF Mono, Cascadia Code, Fira Code, JetBrains Mono, monospace" }}>{displayInput}</pre>
            </div>
          )}
          {displayOutput && (
            <div>
              <h4 style={{ fontSize: "0.6rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.05em", color: isError ? "var(--destructive)" : "var(--muted-foreground)", margin: "0 0 0.35rem 0" }}>{isError ? "Error" : "Result"}</h4>
              <div style={{ background: isError ? "oklch(0.7 0.15 25 / 0.08)" : "var(--background)", padding: "0.4rem 0.6rem", borderRadius: "var(--radius)", fontSize: "0.68rem", overflow: "auto", lineHeight: 1.6, color: isError ? "var(--destructive)" : "var(--foreground)" }}>
                <div className="markdown-content" onClick={handleSourceClick} style={{ fontSize: "0.68rem" }}>
                  <ReactMarkdown components={baseComponents} remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins}>{displayOutput.length > MAX_OUTPUT_PREVIEW ? displayOutput.slice(0, MAX_OUTPUT_PREVIEW) + "\n\n*...truncated*" : displayOutput}</ReactMarkdown>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
});

function MessageEditor({ initialText, onSubmit, onCancel }: { initialText: string; onSubmit: (text: string) => void; onCancel: () => void }) {
  const [text, setText] = useState(initialText);
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      const trimmed = text.trim();
      if (trimmed) onSubmit(trimmed);
    }
    if (e.key === "Escape") {
      e.preventDefault();
      onCancel();
    }
  };
  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      <textarea value={text} onChange={(e) => setText(e.target.value)} onKeyDown={handleKeyDown} autoFocus rows={Math.min(text.split("\n").length, 12)} style={{ width: "100%", minWidth: "20ch", padding: "0.5rem 0.625rem", border: "none", background: "transparent", color: "var(--foreground)", fontSize: "0.875rem", lineHeight: 1.5, outline: "none", resize: "none", fontFamily: "inherit" }} />
      <div style={{ display: "flex", alignItems: "center", justifyContent: "flex-end", gap: "0.3rem", padding: "0.25rem 0.4rem", fontSize: "0.65rem", color: "var(--muted-foreground)" }}>
        <span>↵ Enter to send · Esc to cancel</span>
      </div>
    </div>
  );
}

export default React.memo(function ChatMessage({ msg, isLoading, index, isEditing, onEdit, onEditSubmit, onEditCancel, onShowMermaid }: Props) {
  const isUser = msg.role === "user";
  const isAssistant = msg.role === "assistant";
  const rawText = useMemo(() => textContent(msg), [msg.parts]);
  // Skip expensive citation regex during streaming — only format after done
  const text = useMemo(() => isLoading ? stripSuggestions(rawText) : formatCitations(stripSuggestions(rawText)), [rawText, isLoading]);
  const tools = useMemo(() => msg.parts.filter((p) => p.type === "dynamic-tool" || p.type.startsWith("tool-")), [msg.parts]);
  const hasTools = tools.length > 0;
  const isThinking = isAssistant && isLoading && !text && !hasTools;
  const isSynthesizing = isAssistant && isLoading && hasTools && !text;

  const components = useMemo<Parameters<typeof ReactMarkdown>[0]["components"]>(() => ({
    code({ className, children, ...props }) {
      if (className?.includes("language-mermaid")) {
        const code = String(children).replace(/\n$/, "");
        return (
          <span onClick={(e) => { e.stopPropagation(); onShowMermaid?.(code); }} style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", padding: "0.25rem 0.6rem", borderRadius: "0.25rem", background: "var(--muted)", border: "1px solid var(--border)", color: "var(--muted-foreground)", fontSize: "0.78rem", cursor: onShowMermaid ? "pointer" : "default", transition: "color 0.15s" }} onMouseEnter={(e) => { if (onShowMermaid) e.currentTarget.style.color = "var(--foreground)"; }} onMouseLeave={(e) => { if (onShowMermaid) e.currentTarget.style.color = "var(--muted-foreground)"; }}>
            📊 Mermaid diagram {onShowMermaid && <span style={{ fontSize: "0.65rem" }}>→</span>}
          </span>
        );
      }
      return <code className={className} {...props}>{children}</code>;
    },
  }), [onShowMermaid]);

  // Thinking state
  if (isThinking) {
    return (
      <div className="message-fade-in" style={{ width: "100%" }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
          <div style={{ width: 28, height: 28, display: "flex", alignItems: "center", justifyContent: "center", borderRadius: "var(--radius)", background: "var(--muted)", color: "var(--muted-foreground)", border: `1px solid var(--border)`, flexShrink: 0 }}>
            <SparklesIcon size={13} />
          </div>
          <div style={{ display: "flex", alignItems: "center", height: "calc(13px * 1.65)", fontSize: "13px", lineHeight: 1.65 }}>
            <Shimmer duration={1} className="" style={{ fontWeight: 600 }}>Thinking...</Shimmer>
          </div>
        </div>
      </div>
    );
  }

  // User message
  if (isUser) {
    return (
      <div className="message-fade-in" style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "flex-end" }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.4rem" }}>
          <div style={{ maxWidth: "min(80%, 56ch)", overflow: "hidden", overflowWrap: "break-word", borderRadius: "1rem 1rem 0.25rem 1rem", border: `1px solid oklch(1 0 0 / 0.06)`, background: isEditing ? "var(--card)" : "var(--secondary)", padding: isEditing ? "0.25rem" : "0.5rem 0.875rem", boxShadow: isEditing ? "var(--shadow-composer-focus)" : "var(--shadow-card)", transition: "background 0.2s, box-shadow 0.2s" }}>
            {isEditing ? (
              <MessageEditor key={rawText} initialText={rawText} onSubmit={(trimmed) => { if (index !== undefined) onEditSubmit?.(index, trimmed); }} onCancel={() => onEditCancel?.()} />
            ) : (
              <div className="markdown-content" onClick={handleSourceClick}>
                <ReactMarkdown components={components} remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins}>{text?.replace(/<tool_call>[\s\S]*?<\/tool_call>/g, "").replace(/<tool=.*?>[\s\S]*?(?:<\/tool>|$)/g, "")}</ReactMarkdown>
              </div>
            )}
          </div>
          {!isEditing && onEdit && index !== undefined && !isLoading && (
            <button onClick={(e) => { e.stopPropagation(); onEdit(index, rawText); }} title="Edit message" style={{ width: 28, height: 28, display: "flex", alignItems: "center", justifyContent: "center", background: "var(--muted)", border: `1px solid var(--border)`, borderRadius: "var(--radius)", color: "var(--muted-foreground)", cursor: "pointer", opacity: 0.5, transition: "opacity 0.15s, background 0.15s", flexShrink: 0, marginTop: "0.15rem" }} onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; e.currentTarget.style.background = "var(--secondary)"; }} onMouseLeave={(e) => { e.currentTarget.style.opacity = "0.5"; e.currentTarget.style.background = "var(--muted)"; }}>
              <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path strokeLinecap="round" strokeLinejoin="round" d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7" /><path strokeLinecap="round" strokeLinejoin="round" d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
            </button>
          )}
        </div>
      </div>
    );
  }

  // Tool result
  const isTool = (msg as any).role === "tool";
  if (isTool) {
    return (
      <div className="message-fade-in" style={{ width: "100%" }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
          <div style={{ width: 28, height: 28, display: "flex", alignItems: "center", justifyContent: "center", borderRadius: "var(--radius)", background: "var(--muted)", color: "var(--muted-foreground)", border: `1px solid var(--border)`, flexShrink: 0 }}>
            <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" /><path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
          </div>
          <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {tools.map((p: any, i) => <ToolPart key={p.toolCallId ?? i} p={p} />)}
            {!hasTools && text && <div className="markdown-content" onClick={handleSourceClick}><ReactMarkdown components={components} remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins}>{text.replace(/<tool_call>[\s\S]*?<\/tool_call>/g, "").replace(/<tool=.*?>[\s\S]*?(?:<\/tool>|$)/g, "")}</ReactMarkdown></div>}
            {!hasTools && !text && <div style={{ fontSize: "0.8rem", color: "var(--muted-foreground)", fontStyle: "italic" }}>Tool result unavailable</div>}
          </div>
        </div>
      </div>
    );
  }

  const sanitizedText = text?.replace(/<tool_call>[\s\S]*?<\/tool_call>/g, "")
    .replace(/<tool=.*?>[\s\S]*?(?:<\/tool>|$)/g, "");

  // Assistant message - RENDER PLAIN TEXT DURING STREAMING (no ReactMarkdown)
  return (
    <div className="message-fade-in" style={{ width: "100%" }}>
      <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
        <div style={{ width: 28, height: 28, display: "flex", alignItems: "center", justifyContent: "center", borderRadius: "var(--radius)", background: "var(--muted)", color: "var(--muted-foreground)", border: `1px solid var(--border)`, flexShrink: 0 }}>
          <SparklesIcon size={13} />
        </div>
        <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {tools.map((p: any, i) => <ToolPart key={p.toolCallId ?? i} p={p} />)}
          {isSynthesizing && (
            <div style={{ display: "flex", alignItems: "center", minHeight: "calc(13px * 1.65)", fontSize: "13px", lineHeight: 1.65 }}>
              <Shimmer duration={1} className="" style={{ fontWeight: 600 }}>Synthesizing...</Shimmer>
            </div>
          )}
          {sanitizedText && (
            <div className="markdown-content" onClick={handleSourceClick}>
              {isLoading ? (
                <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.65, fontSize: "0.85rem", wordBreak: "break-word" }}>{sanitizedText}</div>
              ) : (
                <ReactMarkdown components={components} remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins}>{sanitizedText}</ReactMarkdown>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}, (prev, next) => {
  // Only re-render if the message identity changed or loading state changed
  if (prev.msg.id !== next.msg.id) return false;
  if (prev.isLoading !== next.isLoading) return false;
  if (prev.isEditing !== next.isEditing) return false;
  if (prev.msg.parts !== next.msg.parts) return false;
  // For the actively streaming message, check if text actually changed
  if (prev.isLoading) {
    return textContent(prev.msg) === textContent(next.msg);
  }
  return true;
});