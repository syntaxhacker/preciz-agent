/* Shared UI constants for Preciz frontend */

/* Layout */
export const SIDEBAR_WIDTH = "18rem";
export const SETTINGS_MAX_WIDTH = "40rem";
export const CHAT_MAX_WIDTH = "56rem";
export const INPUT_MAX_WIDTH = "50rem";

/* Spacing */
export const HEADER_PADDING = "0.75rem 1rem 0.5rem";
export const SECTION_PADDING = "0.75rem 1rem";
export const MODAL_PADDING = "1.5rem";
export const MODAL_WIDTH = "24rem";
export const MODAL_MAX_WIDTH = "480px";

/* Font sizes */
export const FONT_XS = "0.6rem";
export const FONT_SM = "0.65rem";
export const FONT_SM2 = "0.68rem";
export const FONT_SM3 = "0.7rem";
export const FONT_BASE = "0.72rem";
export const FONT_MD = "0.75rem";
export const FONT_MD2 = "0.78rem";
export const FONT_MD3 = "0.8rem";
export const FONT_LG = "0.82rem";
export const FONT_LG2 = "0.85rem";
export const FONT_XL = "0.875rem";
export const FONT_TITLE = "0.95rem";
export const FONT_H2 = "1.1rem";

/* Colors */
export const COLOR_REDDIT = "#f97316";
export const COLOR_WEB = "#3b82f6";
export const COLOR_REPORT = "#a855f7";
export const COLOR_FACTCHECK = "#22c55e";
export const COLOR_LINKEDIN = "#0a66c2";
export const COLOR_BASH = "#6b7280";
export const COLOR_ACCENT_BLUE = "#5b9aff";
export const COLOR_DISABLED = "#555";
export const COLOR_GOLD = "#ffd700";
export const COLOR_GREEN = "var(--green)";
export const COLOR_DESTRUCTIVE = "var(--destructive)";
export const COLOR_SPINNER_BG = "#333";

/* Corner radii */
export const RADIUS = "var(--radius)";
export const RADIUS_SM = "0.25rem";
export const RADIUS_MD = "0.3rem";
export const RADIUS_LG = "0.5rem";
export const RADIUS_FULL = "9999px";

/* Transitions */
export const TRANSITION_FAST = "0.15s";
export const TRANSITION_NORMAL = "0.2s";

/* Formatting limits */
export const MAX_TITLE_LEN = 40;
export const MAX_TITLE_SUMMARY_LEN = 200;
export const MAX_URL_DISPLAY = 45;
export const MAX_URL_TRUNCATED = 42;
export const MAX_OUTPUT_PREVIEW = 2000;
export const MAX_INPUT_PREVIEW_LEN = 50;

/* Timestamps */
export const MINUTE_MS = 60000;
export const HOUR_MS = 3600000;
export const DAY_MS = 86400000;
export const WEEK_MS = 604800000;

/* Session cache */
export const SESSION_CHECK_INTERVAL_MS = 5000;

/* Animations */
export const SPIN_ANIMATION = "spin 0.8s linear infinite";
export const FADE_UP = "fade-up 0.15s ease both";
export const THINKING_DOT = "thinking-dot 1.4s ease-in-out infinite";

/* Border patterns */
export const BORDER = `1px solid var(--border)`;
export const BORDER_SECTION = `1px solid var(--sidebar-border)`;

/* Z-index layers */
export const Z_MODAL = 1000;
export const Z_MENU = 50;

/* Status thresholds */
export const CHAT_INPUT_MAX_HEIGHT = 192;
export const TEXTAREA_MAX_ROWS = 12;

/* API */
export const API_PREFIX = "/api";
export const TOKEN_KEY = "preciz-token";
export const USER_ID_KEY = "preciz-user-id";
export const MODEL_KEY = "preciz-model";

/* Time formatting */
export function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  if (isNaN(diff)) return 'just now';
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export function fmtInterval(minutes: number): string {
  if (minutes < 60) return `Every ${minutes}min`;
  const h = minutes / 60;
  return h === 1 ? "Every 1h" : `Every ${h}h`;
}

export function fmtNextRun(iso: string | null, lastRun: string | null): string {
  if (!iso) return "—";
  const diff = new Date(iso).getTime() - Date.now();
  if (diff < 0) return lastRun ? "ready" : "—";
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "soon";
  if (mins < 60) return `in ${mins}m`;
  const hrs = Math.floor(mins / 60);
  return `in ${hrs}h`;
}
