"use client";

import type { UIMessage } from "ai";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import rehypeRaw from "rehype-raw";
import SparklesIcon from "./SparklesIcon";
import Shimmer from "./Shimmer";
import React, { useState, useMemo, useEffect } from "react";

const baseComponents: Parameters<typeof ReactMarkdown>[0]["components"] = {
  code({ className, children, ...props }) {
    if (className?.includes("language-mermaid")) {
      return (
        <span
          style={{
            display: "inline-flex", alignItems: "center", gap: "0.35rem",
            padding: "0.25rem 0.6rem", borderRadius: "0.25rem",
            background: "var(--muted)", border: "1px solid var(--border)",
            color: "var(--muted-foreground)", fontSize: "0.78rem",
          }}
        >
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
  // Only transform citation markers in the body (above ## Sources), not inside the sources list
  const sourcesIdx = text.search(/##\s*(?:📚\s*)?Sources/i);
  if (sourcesIdx === -1) return text;

  const body = text.substring(0, sourcesIdx);
  let sources = text.substring(sourcesIdx);

  // Add anchor IDs to source entries so #source-N links work
  sources = sources.replace(
    /^\[(\d+)\]/gm,
    (_, n) => `<a id="source-${n}"></a>[${n}]`
  );

  const formatted = body.replace(
    /(?:\[(\d+)\])+(?!\()/g,
    (match) => {
      const nums = [...match.matchAll(/\[(\d+)\]/g)].map(m => m[1]);
      return nums.map(n =>
        `<a href="#source-${n}" data-source-ref="${n}" style="text-decoration:none;font-size:0.75em;color:var(--muted-foreground);vertical-align:super">[${n}]</a>`
      ).join(" ");
    }
  );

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

interface RedditPostPreview {
  title: string;
  url: string;
  author?: string;
  score?: string;
  comments?: string;
  date?: string;
  subreddit?: string;
}

function parseRedditPosts(output: string): RedditPostPreview[] {
  const posts: RedditPostPreview[] = [];

  for (const rawLine of output.split("\n")) {
    const line = rawLine.trim();
    if (!line.startsWith("- **[")) continue;

    const match = line.match(/^- \*\*\[(.*?)\]\((.*?)\)\*\* \((.*?)\)/);
    if (!match) continue;

    const metaMatch = match[3].match(/u\/([^,]+),\s*([^,]+),\s*([^,]+),\s*([0-9-]+)\s+r\/(.+)$/);
    posts.push({
      title: match[1],
      url: match[2],
      author: metaMatch?.[1],
      score: metaMatch?.[2],
      comments: metaMatch?.[3],
      date: metaMatch?.[4],
      subreddit: metaMatch?.[5],
    });
  }

  return posts;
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
  const label = STATUS_LABELS[state] ?? state;
  const color = STATUS_COLORS[state] ?? "var(--muted-foreground)";
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "0.375rem",
        padding: "0.125rem 0.5rem",
        borderRadius: "9999px",
        fontSize: "0.7rem",
        background: "var(--secondary)",
        color: "var(--secondary-foreground)",
        fontWeight: 500,
      }}
    >
      <span
        style={{
          width: 6,
          height: 6,
          borderRadius: "50%",
          background: color,
          animation: state === "input-available" ? "thinking-dot 1.4s ease-in-out infinite" : undefined,
        }}
      />
      {label}
    </span>
  );
}

const ToolPart = React.memo(function ToolPart({ p }: { p: any }) {
  const [open, setOpen] = useState(false);
  const state = p.state ?? "input-available";
  const toolName = p.toolName ?? p.type?.replace("tool-", "") ?? "tool";
  const isError = state === "output-error";
  const displayInput =
    typeof p.input === "string"
      ? p.input
      : p.input !== undefined
        ? JSON.stringify(p.input, null, 2)
        : "";
  const displayOutput = isError
    ? String(p.errorText || "")
    : typeof p.output === "string"
      ? p.output
      : p.output
        ? JSON.stringify(p.output, null, 2)
        : "";
  const redditPosts = useMemo(
    () =>
      !isError && toolName.startsWith("reddit") && typeof p.output === "string"
        ? parseRedditPosts(p.output)
        : [],
    [p.output, toolName, isError]
  );

  return (
    <div
      style={{
        width: "100%",
        border: `1px solid var(--border)`,
        borderRadius: "var(--radius)",
        marginBottom: "1rem",
        overflow: "hidden",
      }}
    >
      {/* Header */}
      <button
        onClick={() => setOpen(!open)}
        style={{
          display: "flex",
          width: "100%",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "1rem",
          padding: "0.75rem",
          background: "none",
          border: "none",
          color: "var(--foreground)",
          cursor: "pointer",
          fontSize: "0.8rem",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
          <span style={{ fontWeight: 600 }}>{toolName}</span>
          <StatusBadge state={state} />
        </div>
        <svg
          width="14"
          height="14"
          fill="none"
          viewBox="0 0 24 24"
          stroke="var(--muted-foreground)"
          strokeWidth="2"
          style={{
            transition: "transform 0.2s",
            transform: open ? "rotate(180deg)" : "rotate(0deg)",
          }}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {/* Content */}
      {open && (
        <div
          style={{
            padding: "0 0.75rem 0.75rem",
            animation: "fade-up 0.2s ease both",
          }}
        >
          {displayInput && (
            <div style={{ marginBottom: "0.75rem" }}>
              <h4
                style={{
                  fontSize: "0.65rem",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: "var(--muted-foreground)",
                  margin: "0 0 0.5rem 0",
                }}
              >
                Parameters
              </h4>
              <pre
                style={{
                  background: "var(--muted)",
                  padding: "0.5rem 0.75rem",
                  borderRadius: "var(--radius)",
                  fontSize: "0.7rem",
                  overflow: "auto",
                  margin: 0,
                  lineHeight: 1.5,
                  fontFamily: "SF Mono, Cascadia Code, Fira Code, JetBrains Mono, monospace",
                }}
              >
                {displayInput}
              </pre>
            </div>
          )}
          {displayOutput && (
            <div>
              <h4
                style={{
                  fontSize: "0.65rem",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: isError ? "var(--destructive)" : "var(--muted-foreground)",
                  margin: "0 0 0.5rem 0",
                }}
              >
                {isError ? "Error" : "Result"}
              </h4>
              {redditPosts.length > 0 ? (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                  {redditPosts.slice(0, 8).map((post, index) => (
                    <a
                      key={`${post.url}-${index}`}
                      href={post.url}
                      target="_blank"
                      rel="noreferrer"
                      style={{
                        display: "block",
                        border: `1px solid var(--border)`,
                        borderRadius: "var(--radius)",
                        padding: "0.625rem 0.75rem",
                        background: "var(--muted)",
                        color: "var(--foreground)",
                        textDecoration: "none",
                      }}
                    >
                      <div style={{ fontSize: "0.8rem", fontWeight: 600, lineHeight: 1.35, marginBottom: "0.25rem" }}>
                        {post.title}
                      </div>
                      <div style={{ fontSize: "0.68rem", color: "var(--muted-foreground)", lineHeight: 1.4 }}>
                        {[
                          post.subreddit ? `r/${post.subreddit}` : null,
                          post.author ? `u/${post.author}` : null,
                          post.score,
                          post.comments,
                          post.date,
                        ].filter(Boolean).join(" · ")}
                      </div>
                    </a>
                  ))}
                  {redditPosts.length > 8 && (
                    <div style={{ fontSize: "0.7rem", color: "var(--muted-foreground)", padding: "0 0.125rem" }}>
                      Showing 8 of {redditPosts.length} fetched posts. Full comments are used for the assistant summary.
                    </div>
                  )}
                </div>
              ) : (
                <div
                  style={{
                    background: isError ? "oklch(0.7 0.15 25 / 0.1)" : "var(--muted)",
                    padding: "0.5rem 0.75rem",
                    borderRadius: "var(--radius)",
                    fontSize: "0.7rem",
                    overflow: "auto",
                    lineHeight: 1.65,
                    color: isError ? "var(--destructive)" : "var(--foreground)",
                  }}
                >
                  <div className="markdown-content" onClick={handleSourceClick} style={{ fontSize: "0.7rem" }}>
                    {displayOutput.length > 2000 ? <ReactMarkdown components={baseComponents} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeRaw]}>{displayOutput.slice(0, 2000) + "\n\n*...truncated*"}</ReactMarkdown> : <ReactMarkdown components={baseComponents} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeRaw]}>{displayOutput}</ReactMarkdown>}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
});

export default React.memo(function ChatMessage({ msg, isLoading, index, isEditing, onEdit, onEditSubmit, onEditCancel, onShowMermaid }: Props) {
  const isUser = msg.role === "user";
  const isAssistant = msg.role === "assistant";
  const rawText = useMemo(() => stripSuggestions(textContent(msg)), [msg.parts]);
  const text = useMemo(() => formatCitations(rawText), [rawText]);
  const tools = useMemo(
    () => msg.parts.filter((p) => p.type === "dynamic-tool" || p.type.startsWith("tool-")),
    [msg.parts]
  );

  const components: Parameters<typeof ReactMarkdown>[0]["components"] = {
    code({ className, children, ...props }) {
      if (className?.includes("language-mermaid")) {
        const code = String(children).replace(/\n$/, "");
        return (
          <span
            onClick={(e) => { e.stopPropagation(); onShowMermaid?.(code); }}
            style={{
              display: "inline-flex", alignItems: "center", gap: "0.35rem",
              padding: "0.25rem 0.6rem", borderRadius: "0.25rem",
              background: "var(--muted)", border: "1px solid var(--border)",
              color: "var(--muted-foreground)", fontSize: "0.78rem",
              cursor: onShowMermaid ? "pointer" : "default",
              transition: "color 0.15s",
            }}
            onMouseEnter={(e) => { if (onShowMermaid) e.currentTarget.style.color = "var(--foreground)"; }}
            onMouseLeave={(e) => { if (onShowMermaid) e.currentTarget.style.color = "var(--muted-foreground)"; }}
          >
            📊 Mermaid diagram {onShowMermaid && <span style={{ fontSize: "0.65rem" }}>→</span>}
          </span>
        );
      }
      return <code className={className} {...props}>{children}</code>;
    },
  };
  const hasTools = tools.length > 0;
  const isThinking = isAssistant && isLoading && !text && !hasTools;
  const isSynthesizing = isAssistant && isLoading && hasTools && !text;

  // Thinking state
  if (isThinking) {
    return (
      <div className="message-fade-in" style={{ width: "100%" }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
          <div
            style={{
              width: 28,
              height: 28,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: "var(--radius)",
              background: "var(--muted)",
              color: "var(--muted-foreground)",
              border: `1px solid var(--border)`,
              flexShrink: 0,
            }}
          >
            <SparklesIcon size={13} />
          </div>
          <div style={{ display: "flex", alignItems: "center", height: "calc(13px * 1.65)", fontSize: "13px", lineHeight: 1.65 }}>
            <Shimmer duration={1} className="" style={{ fontWeight: 600 }}>
              Thinking...
            </Shimmer>
          </div>
        </div>
      </div>
    );
  }

  // User message
  if (isUser) {
    const msgText = textContent(msg);
    const [editText, setEditText] = useState(msgText);
    useEffect(() => { if (isEditing) setEditText(msgText); }, [isEditing, msgText]);

    const handleEditKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        const trimmed = editText.trim();
        if (trimmed && index !== undefined) onEditSubmit?.(index, trimmed);
      }
      if (e.key === "Escape") {
        e.preventDefault();
        onEditCancel?.();
      }
    };

    return (
      <div
        className="message-fade-in"
        style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "flex-end" }}
      >
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.4rem" }}>
          <div
            style={{
              maxWidth: "min(80%, 56ch)",
              overflow: "hidden",
              overflowWrap: "break-word",
              borderRadius: isEditing ? "1rem 1rem 0.25rem 1rem" : "1rem 1rem 0.25rem 1rem",
              border: `1px solid oklch(1 0 0 / 0.06)`,
              background: isEditing ? "var(--card)" : "var(--secondary)",
              padding: isEditing ? "0.25rem" : "0.5rem 0.875rem",
              boxShadow: isEditing ? "var(--shadow-composer-focus)" : "var(--shadow-card)",
              transition: "background 0.2s, box-shadow 0.2s",
            }}
          >
            {isEditing ? (
              <div style={{ display: "flex", flexDirection: "column" }}>
                <textarea
                  value={editText}
                  onChange={(e) => setEditText(e.target.value)}
                  onKeyDown={handleEditKeyDown}
                  autoFocus
                  rows={Math.min(editText.split("\n").length, 12)}
                  style={{
                    width: "100%",
                    minWidth: "20ch",
                    padding: "0.5rem 0.625rem",
                    border: "none",
                    background: "transparent",
                    color: "var(--foreground)",
                    fontSize: "0.875rem",
                    lineHeight: 1.5,
                    outline: "none",
                    resize: "none",
                    fontFamily: "inherit",
                  }}
                />
                <div style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "flex-end",
                  gap: "0.3rem",
                  padding: "0.25rem 0.4rem",
                  fontSize: "0.65rem",
                  color: "var(--muted-foreground)",
                }}>
                  <span>↵ Enter to send · Esc to cancel</span>
                </div>
              </div>
            ) : (
              <div className="markdown-content" onClick={handleSourceClick}>
                <ReactMarkdown components={components} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeRaw]}>{text}</ReactMarkdown>
              </div>
            )}
          </div>
          {!isEditing && onEdit && index !== undefined && !isLoading && (
            <button
              onClick={(e) => { e.stopPropagation(); onEdit(index, msgText); }}
              title="Edit message"
              style={{
                width: 28,
                height: 28,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                background: "var(--muted)",
                border: `1px solid var(--border)`,
                borderRadius: "var(--radius)",
                color: "var(--muted-foreground)",
                cursor: "pointer",
                opacity: 0.5,
                transition: "opacity 0.15s, background 0.15s",
                flexShrink: 0,
                marginTop: "0.15rem",
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.opacity = "1";
                e.currentTarget.style.background = "var(--secondary)";
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.opacity = "0.5";
                e.currentTarget.style.background = "var(--muted)";
              }}
            >
              <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" />
              </svg>
            </button>
          )}
        </div>
      </div>
    );
  }

  // Tool result message (saved sessions)
  const isTool = (msg as any).role === "tool";
  if (isTool) {
    return (
      <div className="message-fade-in" style={{ width: "100%" }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
          {/* Tool icon */}
          <div
            style={{
              width: 28,
              height: 28,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: "var(--radius)",
              background: "var(--muted)",
              color: "var(--muted-foreground)",
              border: `1px solid var(--border)`,
              flexShrink: 0,
            }}
          >
            <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </div>
          <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {tools.map((p: any, i) => (
              <ToolPart key={p.toolCallId ?? i} p={p} />
            ))}
            {!hasTools && text && (
              <div className="markdown-content" onClick={handleSourceClick}>
                <ReactMarkdown components={components} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeRaw]}>{text}</ReactMarkdown>
              </div>
            )}
            {!hasTools && !text && (
              <div style={{ fontSize: "0.8rem", color: "var(--muted-foreground)", fontStyle: "italic" }}>
                Tool result unavailable
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Assistant message (with or without tools)
  return (
    <div className="message-fade-in" style={{ width: "100%" }}>
      <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem" }}>
        {/* Sparkles icon */}
        <div
          style={{
            width: 28,
            height: 28,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: "var(--radius)",
            background: "var(--muted)",
            color: "var(--muted-foreground)",
            border: `1px solid var(--border)`,
            flexShrink: 0,
          }}
        >
          <SparklesIcon size={13} />
        </div>

        {/* Content */}
        <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {/* Tool parts */}
          {tools.map((p: any, i) => (
            <ToolPart key={p.toolCallId ?? i} p={p} />
          ))}

          {isSynthesizing && (
            <div style={{ display: "flex", alignItems: "center", minHeight: "calc(13px * 1.65)", fontSize: "13px", lineHeight: 1.65 }}>
              <Shimmer duration={1} className="" style={{ fontWeight: 600 }}>
                Synthesizing...
              </Shimmer>
            </div>
          )}

          {/* Text content */}
          {text && (
            <div className="markdown-content" onClick={handleSourceClick}>
              <ReactMarkdown components={components} remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeRaw]}>{text}</ReactMarkdown>
            </div>
          )}
        </div>
      </div>
    </div>
  );
});
