"use client";

import type { ChatMessage as ChatMessageType } from "@/types";
import ReactMarkdown from "react-markdown";

interface Props {
  msg: ChatMessageType;
}

export default function ChatMessage({ msg }: Props) {
  if (msg.role === "tool_result") {
    const isErr = (msg.content || "").trim().startsWith("❌");
    const icon = isErr ? "❌" : (msg.tool ? TOOL_EMOJI[msg.tool] : "🔧");
    return (
      <details style={{
        margin: "0.5rem 0", background: "var(--tool-bg)", borderRadius: "0.5rem",
        border: "1px solid var(--border)",
      }}>
        <summary style={{
          padding: "0.5rem 0.75rem", cursor: "pointer", fontSize: "0.82rem",
          color: isErr ? "#ff5a5a" : "#ccc", userSelect: "none",
        }}>
          {icon} {msg.tool}: {msg.input?.slice(0, 60)}
        </summary>
        <div style={{ padding: "0 0.75rem 0.75rem", fontSize: "0.8rem", color: "#aaa" }}>
          <ReactMarkdown>{msg.content?.slice(0, 1500)}</ReactMarkdown>
          {(msg.content?.length || 0) > 1500 && <p style={{ color: "var(--sidebar-muted)" }}>...truncated</p>}
        </div>
      </details>
    );
  }

  const isUser = msg.role === "user";
  return (
    <div style={{
      display: "flex", justifyContent: isUser ? "flex-end" : "flex-start",
      margin: "0.5rem 0",
    }}>
      <div style={{
        maxWidth: "80%", padding: "0.6rem 0.9rem", borderRadius: "0.75rem",
        background: isUser ? "var(--user-bubble)" : "var(--assistant-bubble)",
        fontSize: "0.88rem", lineHeight: 1.5,
      }}>
        <ReactMarkdown className="prose">{msg.content}</ReactMarkdown>
      </div>
    </div>
  );
}

const TOOL_EMOJI: Record<string, string> = {
  reddit_top: "📊", reddit_search: "📱", multi_reddit: "📊",
  reddit_urls: "🔗", web_search: "🔍", fetch_article: "📄",
  fetch_articles: "📄", generate_report: "📋", fact_check: "✅",
};
