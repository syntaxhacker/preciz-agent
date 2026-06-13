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
  reddit_top: "📊", reddit_search: "📱", multi_reddit: "📊",
  reddit_urls: "🔗", web_search: "🔍", fetch_article: "📄",
  fetch_articles: "📄", generate_report: "📋", fact_check: "✅",
};

export interface User {
  username: string;
  role: "admin" | "user";
}
