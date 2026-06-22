import { test as base, expect, Page } from "@playwright/test";

export const BASE_URL = "http://localhost:3000";
export const API_URL = "http://127.0.0.1:8000";

let API_TOKEN: string | null = null;

export function setApiToken(token: string) {
  API_TOKEN = token;
}

export function getApiToken() {
  return API_TOKEN;
}

export function authHeaders(): Record<string, string> {
  return API_TOKEN ? { Authorization: `Bearer ${API_TOKEN}` } : {};
}

// ── Page Helpers ──────────────────────────────────────────────────────────

export async function waitForChatReady(page: Page) {
  // Wait for the empty state or chat UI to be present
  await page.waitForSelector("textarea", { timeout: 15000 });
}

/**
 * Mock the /api/chat endpoint so useChat doesn't fail when no backend is running.
 * Returns a simple SSE stream with a brief assistant response.
 */
export async function mockChatAPI(page: Page) {
  await page.route("**/api/chat", async (route) => {
    const chunks = [
      'data: {"type":"text-start","id":"a1"}',
      "",
      'data: {"type":"text-delta","id":"a1","delta":"Hello! I am an AI assistant."}',
      "",
      'data: {"type":"text-end","id":"a1"}',
      "",
      "data: [DONE]",
      "",
    ].join("\n");
    await new Promise((r) => setTimeout(r, 500));
    await route.fulfill({
      status: 200,
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
      },
      body: chunks,
    });
  });
}

export async function sendMessage(page: Page, text: string) {
  const input = page.locator("textarea");
  await input.fill(text);
  await page.keyboard.press("Enter");
}

export async function waitForAssistantResponse(page: Page, timeout = 30000) {
  // Wait for input to become enabled again (response completed)
  const input = page.locator("textarea");
  await expect(input).toBeEnabled({ timeout });
}

// ── API Helpers ───────────────────────────────────────────────────────────

export async function apiGet(path: string) {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { ...authHeaders() },
  });
  return res;
}

export async function apiPost(path: string, body?: any) {
  const res = await fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: body ? JSON.stringify(body) : undefined,
  });
  return res;
}

export async function apiDelete(path: string) {
  const res = await fetch(`${API_URL}${path}`, {
    method: "DELETE",
    headers: { ...authHeaders() },
  });
  return res;
}

// ── Test Data Factories ───────────────────────────────────────────────────

let sessionCounter = 0;
export function makeTestSession() {
  sessionCounter++;
  const id = `ts-${Date.now()}-${sessionCounter}`;
  return {
    id,
    title: `TS ${sessionCounter}`,
    model: "openrouter/owl-alpha",
    created: new Date().toISOString(),
    updated: new Date().toISOString(),
    messages: [
      { role: "user", content: "hello" },
      { role: "assistant", content: "Hi there!" },
    ],
  };
}

let routineCounter = 0;
export function makeTestRoutine() {
  routineCounter++;
  return {
    name: `Test Routine ${routineCounter}`,
    prompt: `Summarize the latest news for test ${routineCounter}`,
    interval_minutes: 60,
  };
}

// ── Auth Helpers ────────────────────────────────────────────────────────────

export async function loginAsTestUser(page: Page) {
  const res = await fetch(`${API_URL}/api/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: "testuser", password: "testpass" }),
  });
  const data = await res.json();
  const token = data.token;
  setApiToken(token);

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  await page.evaluate((t: string) => {
    localStorage.setItem("preciz-token", t);
  }, token);
}

// ── Console Error Collector ───────────────────────────────────────────────

export function collectConsoleErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    const text = msg.text();
    // Expected errors from backend (SSE validation, API 500s)
    if (text.includes("AI_TypeValidationError")) return;
    if (text.includes("500") || text.includes("Failed to load resource")) return;
    if (text.includes("fetch failed") || text.includes("useChat error")) return;
    errors.push(`[console] ${text}`);
  });
  return errors;
}

/** Collects only JS page errors (not console.errors), for tests that verify
 *  the frontend doesn't crash regardless of backend errors. */
export function collectPageErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(err.message));
  return errors;
}

// ── Custom Test ───────────────────────────────────────────────────────────

export const test = base;
export { expect };

// ── Session Persistence Helpers ───────────────────────────────────────────

export async function createSessionWithMessages(request: any, messages: any[]) {
  const session = makeTestSession();
  session.messages = messages;
  const res = await request.post(`${API_URL}/api/sessions/save`, {
    headers: { ...authHeaders() },
    data: session,
  });
  expect(res.status()).toBe(200);
  return session;
}

export async function selectSession(page: Page, title: string) {
  const sessionBtn = page.locator("button", { hasText: title });
  await expect(sessionBtn).toBeVisible({ timeout: 10000 });
  await sessionBtn.click();
  await page.waitForTimeout(500);
}

export async function deleteSessionViaAPI(request: any, id: string) {
  const res = await request.delete(`${API_URL}/api/sessions/${id}`, {
    headers: { ...authHeaders() },
  });
  expect(res.status()).toBe(200);
}
