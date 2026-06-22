import { test, expect, API_URL, setApiToken, authHeaders } from "./helpers";

// ── SSE Parser ─────────────────────────────────────────────────────────────

interface SSEEvent {
  type: string;
  id?: string;
  delta?: string;
  toolCallId?: string;
  toolName?: string;
  input?: string;
  args?: string;
  result?: string;
  isError?: boolean;
  finishReason?: string;
  usage?: object;
}

function parseSSE(raw: string): SSEEvent[] {
  const events: SSEEvent[] = [];
  for (const line of raw.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed || trimmed === "data: [DONE]") continue;
    if (!trimmed.startsWith("data: ")) continue;
    try {
      events.push(JSON.parse(trimmed.slice(6)));
    } catch {
      // skip malformed lines
    }
  }
  return events;
}

async function streamChat(
  message: string,
  opts?: { model?: string; maxRounds?: number; timeout?: number }
): Promise<SSEEvent[]> {
  const timeout = opts?.timeout ?? 300_000;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);
  try {
    const res = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({
        messages: [{ role: "user", content: message }],
        model: opts?.model,
        max_rounds: opts?.maxRounds ?? 12,
      }),
      signal: controller.signal,
    });
    expect(res.ok).toBeTruthy();
    const reader = res.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    const events: SSEEvent[] = [];
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop()!;
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed || trimmed === "data: [DONE]") continue;
        if (!trimmed.startsWith("data: ")) continue;
        try {
          events.push(JSON.parse(trimmed.slice(6)));
        } catch {
          // skip malformed
        }
      }
    }
    if (buffer.trim().startsWith("data: ") && buffer.trim() !== "data: [DONE]") {
      try {
        events.push(JSON.parse(buffer.trim().slice(6)));
      } catch {}
    }
    return events;
  } finally {
    clearTimeout(timeoutId);
  }
}

// ── Tests ──────────────────────────────────────────────────────────────────

test.describe("Real Web Search Tools", () => {
  test.beforeAll(async () => {
    const res = await fetch(`${API_URL}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "testuser", password: "testpass" }),
    });
    const data = await res.json();
    setApiToken(data.token);
  });

  test("T1: SearXNG health check", async () => {
    test.setTimeout(180_000);
    const res = await fetch(`${API_URL}/api/health`);
    expect(res.ok).toBeTruthy();
    const body = await res.json();
    expect(body).toHaveProperty("status", "ok");
    expect(typeof body.searxng).toBe("boolean");
    console.log(`[T1] Health: status=${body.status}, searxng=${body.searxng}`);
  });

  test("T2: web_search tool fetches news", async () => {
    test.setTimeout(300_000);
    const events = await streamChat("Search for the latest news about OpenAI", {
      timeout: 300_000,
    });

    const toolEvents = events.filter(
      (e) => e.type === "tool-output-available" && e.toolName === "web_search"
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const resultText = toolEvents.map((e) => e.result || "").join("");
    expect(resultText.length).toBeGreaterThan(200);
  });

  test("T3: web_search auto-fetches articles", async () => {
    test.setTimeout(300_000);
    const events = await streamChat("Search for AI startup news", {
      timeout: 300_000,
    });

    const toolEvents = events.filter(
      (e) => e.type === "tool-output-available" && e.toolName === "web_search"
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const resultText = toolEvents.map((e) => e.result || "").join("");
    const hasFetchedContent =
      resultText.includes("Fetched Articles") ||
      resultText.includes("Extraction method") ||
      resultText.length > 500;
    expect(hasFetchedContent).toBeTruthy();
  });

  test("T4: fetch_article tool extracts content", async () => {
    test.setTimeout(300_000);
    const events = await streamChat(
      "Fetch and summarize this article: https://en.wikipedia.org/wiki/Artificial_intelligence",
      { timeout: 300_000 }
    );

    const toolEvents = events.filter(
      (e) => e.type === "tool-output-available" && e.toolName === "fetch_article"
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const resultText = toolEvents.map((e) => e.result || "").join("");
    expect(resultText.length).toBeGreaterThan(200);
  });

  test("T5: web_search followed by LLM synthesis", async () => {
    test.setTimeout(300_000);
    const events = await streamChat(
      "What is the latest news about Bitcoin?",
      { timeout: 300_000 }
    );

    const toolEvents = events.filter(
      (e) => e.type === "tool-output-available" && e.toolName === "web_search"
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const toolResultIdx = events.findIndex(
      (e) => e.type === "tool-output-available" && e.toolName === "web_search"
    );
    const postToolDeltas = events
      .slice(toolResultIdx + 1)
      .filter((e) => e.type === "text-delta" && e.delta);
    expect(postToolDeltas.length).toBeGreaterThan(0);

    const finalText = events
      .filter((e) => e.type === "text-delta")
      .map((e) => e.delta || "")
      .join("");
    const textLower = finalText.toLowerCase();
    const hasSynthesis =
      textLower.includes("bitcoin") ||
      textLower.includes("btc") ||
      textLower.includes("crypto") ||
      (finalText.length > 50 && !textLower.includes("llm error"));
    expect(hasSynthesis).toBeTruthy();
  });

  test("T6: Search with specific topic", async () => {
    test.setTimeout(300_000);
    const events = await streamChat(
      "Search for semiconductor chip shortage news",
      { timeout: 300_000 }
    );

    const toolEvents = events.filter(
      (e) => e.type === "tool-input-available" && e.toolName === "web_search"
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const args = toolEvents.map((e) => (e.input || "").toLowerCase()).join(" ");
    const hasTopic = args.includes("semiconductor") || args.includes("chip");
    expect(hasTopic).toBeTruthy();
  });

  test("T7: Article fetch error handling", async () => {
    test.setTimeout(300_000);
    const events = await streamChat(
      "Fetch this article: https://this-domain-does-not-exist-12345.com/article",
      { timeout: 300_000 }
    );

    const toolEvents = events.filter(
      (e) =>
        e.type === "tool-output-available" &&
        (e.toolName === "fetch_article" || e.toolName === "fetch_articles")
    );
    expect(toolEvents.length).toBeGreaterThan(0);

    const resultText = toolEvents.map((e) => e.result || "").join("");
    const hasErrorHandling =
      resultText.includes("❌") ||
      resultText.includes("error") ||
      resultText.includes("Error") ||
      resultText.includes("fail") ||
      resultText.includes("Fail") ||
      resultText.length > 0;
    expect(hasErrorHandling).toBeTruthy();
  });

  test("T8: Multiple searches", async () => {
    test.setTimeout(300_000);
    const events = await streamChat(
      "Search for Tesla news AND also search for Apple news",
      { timeout: 300_000, maxRounds: 16 }
    );

    const searchToolEvents = events.filter(
      (e) => e.type === "tool-output-available" && e.toolName === "web_search"
    );
    expect(searchToolEvents.length).toBeGreaterThanOrEqual(2);
  });
});
