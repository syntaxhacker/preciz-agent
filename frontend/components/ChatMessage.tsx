"use client";

import type { UIMessage } from "ai";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import SparklesIcon from "./SparklesIcon";
import Shimmer from "./Shimmer";
import React, { useState, useMemo } from "react";

interface Props {
  msg: UIMessage;
  isLoading?: boolean;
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
                  <div className="markdown-content" style={{ fontSize: "0.7rem" }}>
                    {displayOutput.length > 2000 ? <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{displayOutput.slice(0, 2000) + "\n\n*...truncated*"}</ReactMarkdown> : <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{displayOutput}</ReactMarkdown>}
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

export default React.memo(function ChatMessage({ msg, isLoading }: Props) {
  const isUser = msg.role === "user";
  const isAssistant = msg.role === "assistant";
  const text = useMemo(() => stripSuggestions(textContent(msg)), [msg.parts]);
  const tools = useMemo(
    () => msg.parts.filter((p) => p.type === "dynamic-tool" || p.type.startsWith("tool-")),
    [msg.parts]
  );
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
    return (
      <div
        className="message-fade-in"
        style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "flex-end" }}
      >
        <div
          style={{
            maxWidth: "min(80%, 56ch)",
            overflow: "hidden",
            overflowWrap: "break-word",
            borderRadius: "1rem 1rem 0.25rem 1rem",
            border: `1px solid oklch(1 0 0 / 0.06)`,
            background: `linear-gradient(to bottom right, var(--secondary), var(--muted))`,
            padding: "0.5rem 0.875rem",
            boxShadow: "var(--shadow-card)",
          }}
        >
          <div className="markdown-content">
            <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{text}</ReactMarkdown>
          </div>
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
              <div className="markdown-content">
                <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{text}</ReactMarkdown>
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
            <div className="markdown-content">
              <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{text}</ReactMarkdown>
            </div>
          )}
        </div>
      </div>
    </div>
  );
});
