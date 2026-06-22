import {
  test,
  expect,
  API_URL,
  BASE_URL,
  makeTestSession,
  apiPost,
  apiDelete,
  apiGet,
  mockChatAPI,
  sendMessage,
  waitForAssistantResponse,
  setApiToken,
  getApiToken,
} from "./helpers";

test.describe("Real Session Persistence", () => {
  const cleanupIds: string[] = [];

  test.beforeAll(async () => {
    const res = await fetch("http://localhost:8000/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "testuser", password: "testpass" }),
    });
    const data = await res.json();
    setApiToken(data.token);
  });

  test.beforeEach(async ({ page }) => {
    const token = getApiToken();
    if (token) {
      await page.addInitScript(`localStorage.setItem("preciz-token", "${token}");`);
    }
  });

  test.afterEach(async () => {
    for (const id of cleanupIds) {
      try {
        await apiDelete(`/api/sessions/${id}`);
      } catch {}
    }
    cleanupIds.length = 0;
  });

  // ── T1: Create session via API, verify in list ─────────────────────────

  test("T1: Create session via API appears in list", async ({ request }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const listRes = await apiGet("/api/sessions");
    expect(listRes.ok).toBeTruthy();
    const data = await listRes.json();
    const found = data.sessions.find((s: any) => s.id === session.id);
    expect(found).toBeDefined();
    expect(found.title).toBe(session.title);
  });

  // ── T2: Create session, fetch by ID, verify messages ───────────────────

  test("T2: Fetch session by ID returns correct messages", async ({
    request,
  }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();
    session.messages = [
      { role: "user", content: "What is Redis?" },
      { role: "assistant", content: "Redis is an in-memory data store." },
    ];
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    expect(fetchRes.ok).toBeTruthy();
    const data = await fetchRes.json();
    expect(data.id).toBe(session.id);
    expect(data.messages).toHaveLength(2);
    expect(data.messages[0].content).toBe("What is Redis?");
    expect(data.messages[1].content).toBe(
      "Redis is an in-memory data store."
    );
  });

  // ── T3: Delete session removes it ──────────────────────────────────────

  test("T3: Deleted session is gone and returns 404", async ({ request }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const delRes = await apiDelete(`/api/sessions/${session.id}`);
    expect(delRes.ok).toBeTruthy();

    const listRes = await apiGet("/api/sessions");
    const data = await listRes.json();
    const found = data.sessions.find((s: any) => s.id === session.id);
    expect(found).toBeUndefined();

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    expect(fetchRes.status).toBe(404);
  });

  // ── T4: Session list sorted by updated (newest first) ──────────────────

  test("T4: Sessions sorted by updated descending", async ({ request }) => {
    test.setTimeout(15_000);

    const s1 = makeTestSession();
    s1.updated = new Date(Date.now() - 3000).toISOString();
    const s2 = makeTestSession();
    s2.updated = new Date(Date.now() - 2000).toISOString();
    const s3 = makeTestSession();
    s3.updated = new Date(Date.now() - 1000).toISOString();
    cleanupIds.push(s1.id, s2.id, s3.id);

    await apiPost("/api/sessions/save", s1);
    await apiPost("/api/sessions/save", s2);
    await apiPost("/api/sessions/save", s3);

    const listRes = await apiGet("/api/sessions");
    const data = await listRes.json();

    const ids = data.sessions.map((s: any) => s.id);
    const i1 = ids.indexOf(s1.id);
    const i2 = ids.indexOf(s2.id);
    const i3 = ids.indexOf(s3.id);
    expect(i3).toBeLessThan(i2);
    expect(i2).toBeLessThan(i1);
  });

  // ── T5: Session with empty messages ────────────────────────────────────

  test("T5: Session with empty messages saves correctly", async ({
    request,
  }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();
    session.messages = [];
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    expect(fetchRes.ok).toBeTruthy();
    const data = await fetchRes.json();
    expect(data.messages).toEqual([]);
  });

  // ── T6: Session with special characters in title ───────────────────────

  test("T6: Special characters in title preserved", async ({ request }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();
    session.title = 'Quotes "double" & \'single\' — Unicode 日本語\nNewline';
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    const data = await fetchRes.json();
    expect(data.title).toBe(session.title);
  });

  // ── T7: UI — session appears in sidebar ────────────────────────────────

  test("T7: Session created via API appears in sidebar", async ({ page }) => {
    test.setTimeout(30_000);
    const session = makeTestSession();
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("textarea", { timeout: 15000 });

    const sessionBtn = page.locator("button", { hasText: session.title }).first();
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });
  });

  // ── T8: UI — clicking session loads it ─────────────────────────────────

  test("T8: Clicking sidebar session loads messages", async ({ page }) => {
    test.setTimeout(30_000);
    const session = makeTestSession();
    session.messages = [
      { role: "user", content: "Hello from sidebar test" },
      { role: "assistant", content: "Sidebar response loaded" },
    ];
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    // Verify session is accessible via API
    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    expect(fetchRes.ok).toBeTruthy();
    const fetchData = await fetchRes.json();
    expect(fetchData.messages.length).toBe(2);

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("textarea", { timeout: 15000 });

    const sessionBtn = page.locator("button", { hasText: session.title }).first();
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });
    await sessionBtn.click();
    await page.waitForTimeout(2000);

    await expect(
      page.locator("text=Hello from sidebar test")
    ).toBeVisible({ timeout: 10000 });
    await expect(
      page.locator("text=Sidebar response loaded")
    ).toBeVisible({ timeout: 10000 });
  });

  // ── T9: UI — delete session from sidebar ───────────────────────────────

  test("T9: Delete session via sidebar two-click confirm", async ({
    page,
  }) => {
    test.setTimeout(30_000);
    const session = makeTestSession();
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("textarea", { timeout: 15000 });

    const sessionBtn = page.locator("button", { hasText: session.title }).first();
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });

    const row = sessionBtn.locator("xpath=..");
    const delBtn = row.locator("button").last();

    await delBtn.click({ timeout: 10000 });
    await expect(delBtn).toContainText("🗑❓", { timeout: 5000 });

    await delBtn.click({ timeout: 10000 });
    await expect(sessionBtn).not.toBeVisible({ timeout: 10000 });

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    expect(fetchRes.status).toBe(404);
    cleanupIds.length = 0;
  });

  // ── T10: Concurrent session creation ───────────────────────────────────

  test("T10: Five sessions created rapidly all appear", async ({
    request,
  }) => {
    test.setTimeout(20_000);
    const sessions = Array.from({ length: 5 }, () => makeTestSession());
    for (const s of sessions) cleanupIds.push(s.id);

    const results = await Promise.all(
      sessions.map((s) => apiPost("/api/sessions/save", s))
    );
    for (const r of results) expect(r.ok).toBeTruthy();

    const listRes = await apiGet("/api/sessions");
    const data = await listRes.json();

    for (const s of sessions) {
      const found = data.sessions.find((x: any) => x.id === s.id);
      expect(found).toBeDefined();
    }
  });

  // ── T11: Session with long title (500 chars) ──────────────────────────

  test("T11: 500-character title preserved correctly", async ({
    request,
  }) => {
    test.setTimeout(15_000);
    const session = makeTestSession();
    session.title = "X".repeat(500);
    cleanupIds.push(session.id);

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();

    const fetchRes = await apiGet(`/api/sessions/${session.id}`);
    const data = await fetchRes.json();
    expect(data.title).toBe("X".repeat(500));
    expect(data.title.length).toBe(500);
  });

  // ── T12: Auto-save from frontend chat ─────────────────────────────────

  test("T12: Sending message in UI creates session via API", async ({
    page,
  }) => {
    test.setTimeout(60_000);
    await mockChatAPI(page);

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("textarea", { timeout: 15000 });

    await sendMessage(page, "Auto-save test message");
    await waitForAssistantResponse(page);

    const listRes = await apiGet("/api/sessions");
    const data = await listRes.json();
    const found = data.sessions.find((s: any) =>
      s.title?.includes("Hello! I am an AI assistant") ||
      s.title?.toLowerCase().includes("auto-save") ||
      s.id?.startsWith("session-")
    );
    expect(found).toBeDefined();

    if (found) {
      cleanupIds.push(found.id);
      const fetchRes = await apiGet(`/api/sessions/${found.id}`);
      const session = await fetchRes.json();
      expect(session.messages.length).toBeGreaterThan(0);
    }
  });
});
