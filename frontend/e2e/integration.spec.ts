import { test, expect } from "./helpers";
import {
  API_URL,
  BASE_URL,
  makeTestSession,
  makeTestRoutine,
  sendMessage,
  mockChatAPI,
  collectConsoleErrors,
  deleteSessionViaAPI,
  authHeaders,
  setApiToken,
  getApiToken,
} from "./helpers";
import type { APIRequestContext } from "@playwright/test";

test.describe("Integration & API", () => {
  test.beforeAll(async () => {
    const res = await fetch("http://localhost:8000/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "testuser", password: "testpass" }),
    });
    const data = await res.json();
    setApiToken(data.token);
  });

  // ── Shared Helpers ──────────────────────────────────────────────────────

  async function parseSSE(text: string): Promise<any[]> {
    const events: any[] = [];
    for (const line of text.split("\n")) {
      if (line.startsWith("data: ")) {
        const json = line.slice(6).trim();
        if (json) events.push(JSON.parse(json));
      }
    }
    return events;
  }

  async function createSessionViaAPI(request: APIRequestContext) {
    const session = makeTestSession();
    const res = await request.post(`${API_URL}/api/sessions/save`, {
      headers: { ...authHeaders() },
      data: session,
    });
    expect(res.status()).toBe(200);
    return session;
  }

  async function createRoutineViaAPI(request: APIRequestContext) {
    const data = makeTestRoutine();
    const res = await request.post(`${API_URL}/api/routines`, {
      headers: { ...authHeaders() },
      data,
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    return { id: body.id as string, data };
  }

  async function deleteRoutineViaAPI(
    request: APIRequestContext,
    id: string,
  ) {
    const res = await request.delete(`${API_URL}/api/routines/${id}`, {
      headers: { ...authHeaders() },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.ok).toBe(true);
  }

  // ── UI Tests (need browser) ────────────────────────────────────────────

  test.describe("UI", () => {
    test.beforeEach(async ({ page }) => {
      const token = getApiToken();
      if (token) {
        await page.addInitScript(`localStorage.setItem("preciz-token", "${token}");`);
      }
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
    });

    // ── 5.1 Tab switching ────────────────────────────────────────────────

    test("5.1 Tab switching: Chat ↔ Routines", async ({ page }) => {
      await page.waitForSelector("input[type='text']", { timeout: 15000 });
      await expect(
        page.locator("input[type='text']"),
      ).toBeVisible();

      // Click Routines tab
      await page.getByText("Routines").click();

      // Verify RoutinesManager is visible
      await expect(
        page.getByRole("button", { name: "+ New" }),
      ).toBeVisible({ timeout: 5000 });

      // Verify chat empty state is NOT visible (use chat-specific marker)
      await expect(
        page.getByText("Ask about markets"),
      ).not.toBeVisible();

      // Click Chat tab
      await page.locator('a[href="#/chat"]').click();

      // Verify chat input IS visible again
      await expect(
        page.locator("textarea"),
      ).toBeVisible({ timeout: 5000 });
    });

    // ── 5.13 Tab switch while stream active ──────────────────────────────

    test("5.13 Tab switch while stream active — clean unmount", async ({
      page,
    }) => {
      // Intercept the chat API call with a valid slow SSE stream
      await page.route("**/api/chat", async (route) => {
        const body =
          `data: {"type":"text-start","id":"test-13"}\n\ndata: {"type":"text-delta","id":"test-13","delta":"Hello"}\n\n`;
        await route.fulfill({
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
          body,
        });
      });

      const errors: string[] = [];
      page.on("pageerror", (err) => errors.push(err.message));
      page.on("console", (msg) => {
        if (msg.type() === "error")
          errors.push(`[console.error] ${msg.text()}`);
      });

      await page.waitForSelector("input[type='text']", { timeout: 15000 });

      // Send a message
      const input = page.locator("input[type='text']");
      await input.fill("tell me about stocks");
      await input.press("Enter");

      // Briefly let the stream start, then immediately switch tabs
      await page.waitForTimeout(800);

      // Click Routines tab while stream is active
      await page.getByText("Routines").click();

      // Let any async errors propagate
      await page.waitForTimeout(2000);

      // Verify no console errors occurred during the switch
      expect(errors.length).toBe(0);

      // Verify RoutinesManager is visible
      await expect(
        page.getByText("+ New"),
      ).toBeVisible({ timeout: 5000 });

      // Switch back to Chat
      await page.locator('a[href="#/chat"]').click();

      // Verify chat is in a clean state (empty state + input visible)
      await expect(
        page.locator("textarea"),
      ).toBeVisible({ timeout: 5000 });

      await expect(
        page.getByText("Ask about markets"),
      ).toBeVisible({ timeout: 5000 });

      // Clean up route interception
      await page.unroute("**/api/chat");
    });

    // ── 5.16 SSE malformed event — error display ─────────────────────────

    test("5.16 SSE with malformed event", async ({ page }) => {
      // Intercept the chat API call and return malformed SSE (invalid JSON in data)
      await page.route("**/api/chat", async (route) => {
        await route.fulfill({
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
          body: 'data: {invalid json here}\n\ndata: [DONE]\n\n',
        });
      });

      const pageErrors: string[] = [];
      page.on("pageerror", (err) => pageErrors.push(err.message));

      await page.waitForSelector("input[type='text']", { timeout: 15000 });

      // Send a message that will trigger the intercepted error
      const input = page.locator("input[type='text']");
      await input.fill("hi");
      await input.press("Enter");

      // Wait for processing to complete
      await page.waitForTimeout(3000);

      // The page should NOT crash — input should still be usable
      await expect(input).toBeVisible({ timeout: 5000 });

      // No unhandled JS errors should have crashed the page
      const crashErrors = pageErrors.filter(
        (e) => !e.includes("JSON") && !e.includes("parse") && !e.includes("Unexpected token"),
      );
      expect(crashErrors.length).toBe(0);

      // Clean up route interception
      await page.unroute("**/api/chat");
    });

    // ── 5.17 Session persistence: mock session with messages ───────────────

    test("5.17 Mock session with messages appears and loads correctly", async ({ request, page }) => {
      const session = await createSessionViaAPI(request);
      session.messages = [
        { role: "user", content: "Hello from test" },
        { role: "assistant", content: "Hi there! This is a test response." },
      ];
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session });

      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);

      await expect(page.locator("text=Hello from test").last()).toBeVisible({ timeout: 10000 });
      await expect(page.locator("text=Hi there!").last()).toBeVisible({ timeout: 10000 });

      await deleteSessionViaAPI(request, session.id);
    });

    // ── 5.18 Message persists after switching between sessions ─────────────

    test("5.18 Message persists after switching between sessions", async ({ request, page }) => {
      const session1 = await createSessionViaAPI(request);
      session1.title = "Session One";
      session1.messages = [{ role: "user", content: "First session message" }];
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session1 });

      const session2 = await createSessionViaAPI(request);
      session2.title = "Session Two";
      session2.messages = [{ role: "user", content: "Second session message" }];
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session2 });

      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session1.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=First session message")).toBeVisible();

      await page.locator("button", { hasText: session2.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=Second session message")).toBeVisible();
      await expect(page.locator("text=First session message")).not.toBeVisible();

      await page.locator("button", { hasText: session1.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=First session message")).toBeVisible();
      await expect(page.locator("text=Second session message")).not.toBeVisible();

      await deleteSessionViaAPI(request, session1.id);
      await deleteSessionViaAPI(request, session2.id);
    });

    // ── 5.19 Send message, leave, return — message persists ────────────────

    test("5.19 Chat message persists after leaving and returning", async ({ page, request }) => {
      test.setTimeout(90000);
      const errors = collectConsoleErrors(page);
      await mockChatAPI(page);

      const session = await createSessionViaAPI(request);
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);

      await sendMessage(page, "test message");
      await page.waitForTimeout(3000);

      await expect(page.locator("text=test message").last()).toBeVisible();
      await expect(page.locator("text=Hello! I am an AI assistant.").last()).toBeVisible();

      await page.locator("button", { hasText: "New Chat" }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=What can I help with?")).toBeVisible();

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=test message").last()).toBeVisible();
      await expect(page.locator("text=Hello! I am an AI assistant.").last()).toBeVisible();
      expect(errors).toHaveLength(0);

      await page.unroute("**/api/chat");
      await deleteSessionViaAPI(request, session.id);
    });

    // ── 5.20 Loading state / SSE tokens visible during streaming ─────────────

    test("5.20 Loading state and SSE tokens visible during streaming", async ({ page, request }) => {
      test.setTimeout(60000);
      await page.route("**/api/chat", async (route) => {
        const body = [
          'data: {"type":"text-start","id":"slow"}',
          "",
          'data: {"type":"text-delta","id":"slow","delta":"Hello"}',
          "",
          'data: {"type":"text-delta","id":"slow","delta":"!"}',
          "",
          'data: {"type":"text-end","id":"slow"}',
          "",
          "data: [DONE]",
          "",
        ].join("\n");
        await new Promise((r) => setTimeout(r, 3000));
        await route.fulfill({
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
          body,
        });
      });

      const session = await createSessionViaAPI(request);
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);

      await sendMessage(page, "trigger streaming");
      await expect(page.locator("textarea")).toBeDisabled({ timeout: 10000 });
      await expect(page.locator("textarea")).toBeEnabled({ timeout: 45000 });
      await expect(page.locator("text=Hello!").last()).toBeVisible();

      await page.unroute("**/api/chat");
      await deleteSessionViaAPI(request, session.id);
    });

    // ── 5.21 Switch session while streaming — message persists on return ────

    test("5.21 Switch session while streaming, return and see messages", async ({ page, request }) => {
      test.setTimeout(90000);
      const errors = collectConsoleErrors(page);
      await page.route("**/api/chat", async (route) => {
        const body = [
          'data: {"type":"text-start","id":"switch-test"}',
          "",
          'data: {"type":"text-delta","id":"switch-test","delta":"Partial"}',
          "",
        ].join("\n");
        await route.fulfill({
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
          body,
        });
      });

      const session1 = await createSessionViaAPI(request);
      session1.title = "Active Session";
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session1 });

      const session2 = await createSessionViaAPI(request);
      session2.title = "Other Session";
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session2 });

      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session1.title }).click();
      await page.waitForTimeout(500);
      await sendMessage(page, "switch test");
      await page.waitForTimeout(1000);

      await page.locator("button", { hasText: session2.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=Other Session")).toBeVisible();

      await page.locator("button", { hasText: session1.title }).click();
      await page.waitForTimeout(500);
      await expect(page.locator("text=switch test")).toBeVisible();
      expect(errors).toHaveLength(0);

      await page.unroute("**/api/chat");
      await deleteSessionViaAPI(request, session1.id);
      await deleteSessionViaAPI(request, session2.id);
    });

    // ── 5.22 Multiple rapid session switches — no crash ────────────────────

    test("5.22 Multiple rapid session switches — no crash", async ({ page, request }) => {
      test.setTimeout(60000);
      const errors = collectConsoleErrors(page);
      const sessions = [];
      for (let i = 0; i < 5; i++) {
        const s = await createSessionViaAPI(request);
        s.title = `Rapid Session ${i + 1}`;
        s.messages = [{ role: "user", content: `Message ${i + 1}` }];
        await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: s });
        sessions.push(s);
      }

      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      for (let i = 0; i < 10; i++) {
        const idx = i % sessions.length;
        await page.locator("button", { hasText: sessions[idx].title }).click();
      }

      await page.waitForTimeout(1000);
      expect(errors).toHaveLength(0);

      for (const s of sessions) {
        await deleteSessionViaAPI(request, s.id);
      }
    });

    // ── 5.23 Network disconnection during streaming — error state ──────────

    test("5.23 Network disconnection during streaming — error state", async ({ page, request }) => {
      test.setTimeout(60000);
      const errors = collectConsoleErrors(page);
      await page.route("**/api/chat", async (route) => {
        await route.abort("failed");
      });

      const session = await createSessionViaAPI(request);
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);

      await sendMessage(page, "network test");
      await page.waitForTimeout(3000);

      await expect(page.locator("text=network test")).toBeVisible();
      await expect(page.locator("textarea")).toBeVisible();
      expect(errors.length).toBeLessThanOrEqual(2);

      await page.unroute("**/api/chat");
      await deleteSessionViaAPI(request, session.id);
    });

    // ── 5.24 Empty session — no crash, shows empty state ───────────────────

    test("5.24 Empty session — no crash, shows empty state", async ({ page, request }) => {
      const errors = collectConsoleErrors(page);
      const session = await createSessionViaAPI(request);
      session.messages = [];
      await request.post(`${API_URL}/api/sessions/save`, { headers: { ...authHeaders() }, data: session });

      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      await page.waitForSelector("textarea", { timeout: 15000 });

      await page.locator("button", { hasText: session.title }).click();
      await page.waitForTimeout(500);

      await expect(page.locator("text=What can I help with?")).toBeVisible({ timeout: 5000 });
      expect(errors).toHaveLength(0);

      await deleteSessionViaAPI(request, session.id);
    });
  });

  // ── API: Health & Chat ─────────────────────────────────────────────────

  // ── 5.2 GET /api/health ────────────────────────────────────────────────

  test("5.2 GET /api/health returns correct response", async ({
    request,
  }) => {
    const res = await request.get(`${API_URL}/api/health`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.status).toBe("ok");
    expect(typeof body.searxng).toBe("boolean");
  });

  // ── 5.3 POST /api/chat valid body ─────────────────────────────────────

  test(
    "5.3 POST /api/chat with valid body returns SSE stream",
    async ({ request }) => {
      test.setTimeout(60000);
      const res = await request.post(`${API_URL}/api/chat`, {
        headers: { ...authHeaders() },
        data: {
          messages: [{ role: "user", content: "hi" }],
          model: "openrouter/owl-alpha",
          max_rounds: 12,
        },
      });
      expect(res.status()).toBe(200);
      const contentType = res.headers()["content-type"] || "";
      expect(contentType).toContain("text/event-stream");

      const text = await res.text();
      const events = await parseSSE(text);
      expect(events.length).toBeGreaterThanOrEqual(3);
      expect(events[0].type).toBe("text-start");
      expect(events[events.length - 1].type).toBe("finish");
    });

  // ── 5.4 POST /api/chat tool-triggering ────────────────────────────────

  test(
    "5.4 POST /api/chat with tool-triggering query",
    async ({ request }) => {
      test.setTimeout(60000);
      const res = await request.post(`${API_URL}/api/chat`, {
        headers: { ...authHeaders() },
        data: {
          messages: [
            { role: "user", content: "search for AI news" },
          ],
          model: "openrouter/owl-alpha",
          max_rounds: 5,
        },
      });
      expect(res.status()).toBe(200);

      const text = await res.text();
      const events = await parseSSE(text);

      // Verify tool events exist (conditional — LLM may not always use tools)
      const toolInputStarts = events.filter(
        (e) => e.type === "tool-input-available",
      );
      const toolResults = events.filter((e) => e.type === "tool-output-available");
      if (toolInputStarts.length > 0) {
        expect(toolResults.length).toBeGreaterThanOrEqual(1);
      }

      // Verify finish event at the end
      expect(events[events.length - 1].type).toBe("finish");
    });

  // ── 5.14 CORS ──────────────────────────────────────────────────────────

  test("5.14 CORS headers on OPTIONS preflight", async ({
    request,
  }) => {
    const res = await request.fetch(`${API_URL}/api/chat`, {
      method: "OPTIONS",
      headers: {
        Origin: "http://localhost:3000",
        "Access-Control-Request-Method": "POST",
      },
    });
    expect(res.status()).toBe(200);
    const headers = res.headers();
    const allowOrigin =
      headers["access-control-allow-origin"] || "";
    expect(
      allowOrigin === "http://localhost:3000" ||
        allowOrigin === "*",
    ).toBe(true);
    const allowMethods =
      headers["access-control-allow-methods"] || "";
    expect(allowMethods).toContain("POST");
    const allowHeaders =
      headers["access-control-allow-headers"] || "";
    // allowHeaders may be empty if the backend uses a wildcard or default config
    if (allowHeaders) {
      expect(allowHeaders).toContain("Content-Type");
    }
  });

  // ── 5.15 Backend unreachable ──────────────────────────────────────────

  test("5.15 Backend unreachable — error state shown", async ({
    request,
  }) => {
    // Send a malformed request to the Next.js proxy route,
    // which will forward it to the backend. The backend should
    // reject this, and the proxy returns a synthetic SSE error.
    const res = await request.post(`${BASE_URL}/api/chat`, {
      headers: { ...authHeaders() },
      data: {},
    });
    expect(res.status()).toBe(200);
    const contentType = res.headers()["content-type"] || "";
    expect(contentType).toContain("text/event-stream");

    const text = await res.text();
    const events = await parseSSE(text);

    // Verify the error event format
    const errorEvent = events.find((e) => e.type === "error");
    expect(errorEvent).toBeDefined();
    expect(errorEvent.errorText).toBeTruthy();

    const finishEvent = events.find((e) => e.type === "finish");
    expect(finishEvent).toBeDefined();
    expect(finishEvent.finishReason).toBe("error");
  });

  // ── API: Sessions ──────────────────────────────────────────────────────

  // ── 5.5 GET /api/sessions ──────────────────────────────────────────────

  test("5.5 GET /api/sessions returns list", async ({ request }) => {
    const res = await request.get(`${API_URL}/api/sessions`, {
      headers: { ...authHeaders() },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("sessions");
    expect(Array.isArray(body.sessions)).toBe(true);
    // If the array is non-empty, each session must have id, title, created, updated
    if (body.sessions.length > 0) {
      for (const s of body.sessions) {
        expect(s).toHaveProperty("id");
        expect(s).toHaveProperty("title");
        expect(s).toHaveProperty("created");
        expect(s).toHaveProperty("updated");
      }
    }
  });

  // ── 5.6 GET /api/sessions/:id ──────────────────────────────────────────

  test("5.6 GET /api/sessions/:id returns session or 404", async ({
    request,
  }) => {
    // Fetch non-existent session
    const notFound = await request.get(
      `${API_URL}/api/sessions/nonexistent-id-12345`,
      { headers: { ...authHeaders() } },
    );
    expect(notFound.status()).toBe(404);

    // Create a session
    const session = await createSessionViaAPI(request);

    // Fetch by ID
    const found = await request.get(
      `${API_URL}/api/sessions/${session.id}`,
      { headers: { ...authHeaders() } },
    );
    expect(found.status()).toBe(200);
    const body = await found.json();
    expect(body.id).toBe(session.id);
    expect(body.messages).toEqual(session.messages);

    // Clean up
    await deleteSessionViaAPI(request, session.id);
  });

  // ── 5.7 POST /api/sessions/save ────────────────────────────────────────

  test("5.7 POST /api/sessions/save writes a session", async ({
    request,
  }) => {
    const session = makeTestSession();

    // Save the session
    const saveRes = await request.post(
      `${API_URL}/api/sessions/save`,
      { headers: { ...authHeaders() }, data: session },
    );
    expect(saveRes.status()).toBe(200);
    const saveBody = await saveRes.json();
    expect(saveBody.ok).toBe(true);

    // Fetch it back
    const fetchRes = await request.get(
      `${API_URL}/api/sessions/${session.id}`,
      { headers: { ...authHeaders() } },
    );
    expect(fetchRes.status()).toBe(200);
    const fetchBody = await fetchRes.json();
    expect(fetchBody.messages).toEqual(session.messages);

    // Clean up
    await deleteSessionViaAPI(request, session.id);
  });

  // ── 5.8 DELETE /api/sessions/:id ───────────────────────────────────────

  test("5.8 DELETE /api/sessions/:id deletes a session", async ({
    request,
  }) => {
    const session = await createSessionViaAPI(request);

    // Delete it
    const delRes = await request.delete(
      `${API_URL}/api/sessions/${session.id}`,
      { headers: { ...authHeaders() } },
    );
    expect(delRes.status()).toBe(200);
    const delBody = await delRes.json();
    expect(delBody.ok).toBe(true);

    // Verify it's gone
    const afterDel = await request.get(
      `${API_URL}/api/sessions/${session.id}`,
      { headers: { ...authHeaders() } },
    );
    expect(afterDel.status()).toBe(404);
  });

  // ── API: Routines ──────────────────────────────────────────────────────

  // ── 5.9 GET /api/routines ──────────────────────────────────────────────

  test("5.9 GET /api/routines returns list", async ({ request }) => {
    const res = await request.get(`${API_URL}/api/routines`, {
      headers: { ...authHeaders() },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("routines");
    expect(Array.isArray(body.routines)).toBe(true);
  });

  // ── 5.10 POST /api/routines ────────────────────────────────────────────

  test("5.10 POST /api/routines creates a routine", async ({
    request,
  }) => {
    const { id, data } = await createRoutineViaAPI(request);

    // Verify the created routine appears in the list
    const listRes = await request.get(`${API_URL}/api/routines`, {
      headers: { ...authHeaders() },
    });
    expect(listRes.status()).toBe(200);
    const listBody = await listRes.json();
    const found = listBody.routines.find((r: any) => r.id === id);
    expect(found).toBeDefined();
    expect(found.name).toBe(data.name);
    expect(found.prompt).toBe(data.prompt);
    expect(found.enabled).toBe(true);
    expect(found).toHaveProperty("created_at");

    // Clean up
    await deleteRoutineViaAPI(request, id);
  });

  // ── 5.11 POST /api/routines/:id/run ────────────────────────────────────

  test(
    "5.11 POST /api/routines/:id/run executes a routine",
    async ({ request }) => {
      test.setTimeout(60000);
      const { id } = await createRoutineViaAPI(request);

      // Run the routine (synchronous — returns when execution completes)
      const runRes = await request.post(
        `${API_URL}/api/routines/${id}/run`,
        { headers: { ...authHeaders() }, data: {} },
      );
      expect(runRes.status()).toBe(200);
      const runBody = await runRes.json();
      expect(runBody.ok).toBe(true);
      expect(typeof runBody.summary).toBe("string");

      // Verify last_run is now set
      const checkRes = await request.get(
        `${API_URL}/api/routines`,
        { headers: { ...authHeaders() } },
      );
      const checkBody = await checkRes.json();
      const found = checkBody.routines.find((r: any) => r.id === id);
      expect(found).toBeDefined();
      expect(found.last_run).not.toBeNull();

      // Clean up
      await deleteRoutineViaAPI(request, id);
    });

  // ── 5.12 DELETE /api/routines/:id ──────────────────────────────────────

  test("5.12 DELETE /api/routines/:id deletes a routine", async ({
    request,
  }) => {
    const { id } = await createRoutineViaAPI(request);

    // Delete it
    const delRes = await request.delete(
      `${API_URL}/api/routines/${id}`,
      { headers: { ...authHeaders() } },
    );
    expect(delRes.status()).toBe(200);
    const delBody = await delRes.json();
    expect(delBody.ok).toBe(true);

    // Verify it's gone from the list
    const listRes = await request.get(`${API_URL}/api/routines`, {
      headers: { ...authHeaders() },
    });
    expect(listRes.status()).toBe(200);
    const listBody = await listRes.json();
    const found = listBody.routines.find((r: any) => r.id === id);
    expect(found).toBeUndefined();
  });
});
