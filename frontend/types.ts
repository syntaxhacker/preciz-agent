export interface ChatMessage {
  role: "user" | "assistant" | "tool_result";
  content: string;
  tool?: string;
  input?: string;
}

export interface StreamChunk {
  text: string;
}

export interface ToolEventData {
  tool: string;
  input: string;
  result: string;
}

export interface FinalResponse {
  text: string;
}

export interface SessionSummary {
  id: string;
  title: string;
  created: string;
  updated: string;
  status?: string;
  routine_eligible?: boolean;
  model?: string;
}

export interface ModelInfo {
  id: string;
  name: string;
  context: number;
  provider?: string;
}

export interface Routine {
  id: string;
  name: string;
  prompt: string;
  interval_minutes: number;
  enabled: boolean;
  last_run: string | null;
  next_run: string | null;
  created_at: string;
  results: { ran_at: string; summary: string; session_id?: string }[];
}

export interface RoutineSuggestion {
  qualifies: boolean;
  message_count: number;
  tool_call_count: number;
  suggested_prompt: string;
}

export const TOOL_EMOJI: Record<string, string> = {
  reddit_top: "📊", reddit_search: "🔎", multi_reddit: "📊",
  reddit_urls: "🔗", web_search: "🔍", fetch_article: "📄",
  fetch_articles: "📄", generate_report: "📋", fact_check: "✅",
  linkedin_jobs: "💼", bash: "⌨️",
};

export const TOOL_LABEL: Record<string, string> = {
  reddit_top: "Reddit Top", reddit_search: "Reddit Search",
  multi_reddit: "Multi Reddit", reddit_urls: "Reddit URLs",
  web_search: "Web Search", fetch_article: "Article",
  fetch_articles: "Articles", generate_report: "Report",
  fact_check: "Fact Check", linkedin_jobs: "LinkedIn Jobs",
  bash: "Command",
};

export const TOOL_ACCENT: Record<string, string> = {
  reddit_top: "#f97316", reddit_search: "#f97316",
  multi_reddit: "#f97316", reddit_urls: "#f97316",
  web_search: "#3b82f6", fetch_article: "#3b82f6",
  fetch_articles: "#3b82f6", generate_report: "#a855f7",
  fact_check: "#22c55e", linkedin_jobs: "#0a66c2",
  bash: "#6b7280",
};

export interface User {
  username: string;
  role: "admin" | "user";
}
