import { test, expect, API_URL } from "./helpers";

interface SSEEvent {
  type: string;
  data: any;
}

async function sendChat(
  request: any,
  message: string
): Promise<SSEEvent[]> {
  const response = await request.post(`${API_URL}/api/chat`, {
    data: { messages: [{ role: "user", content: message }] },
  });
  expect(response.ok()).toBeTruthy();
  const text = await response.text();
  const events: SSEEvent[] = [];
  const lines = text.split("\n");
  let currentEvent = "";

  for (const line of lines) {
    if (line.startsWith("event: ")) {
      currentEvent = line.slice(7).trim();
    } else if (line.startsWith("data: ")) {
      const raw = line.slice(6);
      try {
        const data = JSON.parse(raw);
        const eventType = currentEvent || data.type || "";
        events.push({ type: eventType, data });
        currentEvent = "";
      } catch {
        events.push({ type: currentEvent, data: raw });
      }
    }
  }

  return events;
}

function findEvents(events: SSEEvent[], type: string): SSEEvent[] {
  return events.filter((e) => e.type === type);
}

function findToolInputStart(events: SSEEvent[]): SSEEvent[] {
  return events.filter((e) => e.type === "tool-input-available");
}

function findToolResult(events: SSEEvent[]): SSEEvent[] {
  return events.filter((e) => e.type === "tool-output-available");
}

test.describe("Real Reddit Tools", () => {
  test.describe.configure({ timeout: 300_000 });

  test("T1: reddit_top fetches posts with comments", async ({ request }) => {

    const events = await sendChat(
      request,
      "Show me the top posts on r/wallstreetbets this week"
    );

    const toolInputs = findToolInputStart(events);
    const toolNames = toolInputs.map((e) => e.data?.toolName);
    expect(toolNames).toContain("reddit_top");

    const toolResults = findToolResult(events);
    const redditResult = toolResults.find(
      (e) => e.data?.toolName === "reddit_top"
    );
    expect(redditResult).toBeDefined();
    expect(redditResult!.data?.result?.length).toBeGreaterThan(100);
  });

  test("T2: reddit_search finds relevant posts", async ({ request }) => {
    const events = await sendChat(
      request,
      "Search Reddit for discussions about NVIDIA stock"
    );

    const toolInputs = findToolInputStart(events);
    const toolNames = toolInputs.map((e) => e.data?.toolName);
    expect(toolNames.some((n: string) => ["reddit_search", "web_search", "webfetch"].includes(n))).toBeTruthy();
  });

  test("T3: reddit_search all-reddit", async ({ request }) => {
    const events = await sendChat(
      request,
      "What are people saying about inflation on Reddit?"
    );

    const toolInputs = findToolInputStart(events);
    const toolNames = toolInputs.map((e) => e.data?.toolName);
    expect(toolNames).toContain("reddit_search");
  });

  test("T4: multi_reddit fetches from multiple subs", async ({ request }) => {
    const events = await sendChat(
      request,
      "Compare sentiment between r/stocks and r/wallstreetbets"
    );

    const toolInputs = findToolInputStart(events);
    const toolNames = toolInputs.map((e) => e.data?.toolName);
    expect(toolNames).toContain("multi_reddit");
  });

  test("T5: Tool result format is correct", async ({ request }) => {
    const events = await sendChat(
      request,
      "Show me the top posts on r/wallstreetbets this week"
    );

    const toolInputs = findToolInputStart(events);
    expect(toolInputs.length).toBeGreaterThan(0);

    const firstInput = toolInputs[0].data;
    expect(firstInput).toHaveProperty("toolCallId");
    expect(firstInput).toHaveProperty("toolName");
    expect(firstInput).toHaveProperty("input");
    

    const toolResults = findToolResult(events);
    expect(toolResults.length).toBeGreaterThan(0);

    const matchingResult = toolResults.find(
      (e) => e.data?.toolCallId === firstInput.toolCallId
    );
    expect(matchingResult).toBeDefined();
    expect(matchingResult!.data).toHaveProperty("toolName");
    expect(matchingResult!.data).toHaveProperty("result");
    expect(matchingResult!.data).toHaveProperty("isError", false);
  });

  test("T6: Tool call followed by LLM synthesis", async ({ request }) => {
    const events = await sendChat(
      request,
      "Summarize the top 3 posts on r/investing"
    );

    const toolInputs = findToolInputStart(events);
    expect(toolInputs.length).toBeGreaterThan(0);

    const toolResults = findToolResult(events);
    expect(toolResults.length).toBeGreaterThan(0);

    const textDeltas = findEvents(events, "text-delta");
    expect(textDeltas.length).toBeGreaterThan(0);

    const toolResultIndex = events.findIndex(
      (e) => e.type === "tool-output-available"
    );
    const firstTextDeltaIndex = events.findIndex(
      (e) => e.type === "text-delta"
    );
    expect(firstTextDeltaIndex).toBeGreaterThan(toolResultIndex);
  });

  test("T7: Multiple tool calls in one conversation", async ({ request }) => {
    const events = await sendChat(
      request,
      "Search r/stocks for Tesla AND also search r/wallstreetbets for Tesla"
    );

    const toolInputs = findToolInputStart(events);
    expect(toolInputs.length).toBeGreaterThanOrEqual(2);
  });

  test("T8: Reddit tool with time filter", async ({ request }) => {
    const events = await sendChat(
      request,
      "What were the top posts on r/cryptocurrency today?"
    );

    const toolInputs = findToolInputStart(events);
    const toolNames = toolInputs.map((e) => e.data?.toolName);
    expect(toolNames).toContain("reddit_top");
  });
});
