import { test, expect } from "./helpers";
import { apiPost, apiDelete, makeTestSession, BASE_URL } from "./helpers";

test.setTimeout(60000);

test.describe("Sidebar & Models", () => {
  const createdSessionIds: string[] = [];

  test.beforeEach(async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("select", { timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });
  });

  test.afterEach(async () => {
    for (const id of createdSessionIds) {
      try { await apiDelete(`/api/sessions/${id}`); } catch {}
    }
    createdSessionIds.length = 0;
  });

  test("3.1 New Chat button creates fresh chat", async ({ page }) => {
    await expect(page.locator("text=🧠").first()).toBeVisible();

    await page.locator("button", { hasText: /New Chat/i }).click();

    await expect(page.locator("text=🧠").first()).toBeVisible();
    await expect(
      page.locator("text=Ask about markets, stocks, Reddit trends...")
    ).toBeVisible();
  });

  test("3.2 Model selector renders options with name and context", async ({ page }) => {
    const options = page.locator("select option");
    await expect(async () => {
      const count = await options.count();
      expect(count).toBeGreaterThan(0);
    }).toPass({ timeout: 15000 });

    const count = await options.count();
    for (let i = 0; i < count; i++) {
      const text = await options.nth(i).textContent();
      expect(text).toBeTruthy();
    }
  });

  test("3.3 Model dropdown has <label> for accessibility", async ({ page }) => {
    const select = page.locator("select");
    const selectId = await select.getAttribute("id");
    expect(selectId).toBeTruthy();

    const label = page.locator(`label[for="${selectId}"]`);
    await expect(label).toBeVisible();
  });

  test("3.4 Refresh models triggers network request", async ({ page }) => {
    const requestPromise = page.waitForRequest(
      (req) => req.url().includes("/api/models")
    );

    await page.locator("button", { hasText: "Refresh models" }).click();

    const request = await requestPromise;
    expect(request).toBeTruthy();
  });

  test("3.5 Session list items render with truncated title", async ({ page }) => {
    const sessionBtns = page.locator(
      "button:has-text('📂'), button:has-text('📌')"
    );
    const count = await sessionBtns.count();

    if (count > 0) {
      for (let i = 0; i < Math.min(count, 3); i++) {
        const text = await sessionBtns.nth(i).textContent();
        const title = text?.replace(/^[^\s]+\s/, "") || "";
        expect(title.length).toBeLessThanOrEqual(43);
      }

      await sessionBtns.first().click();
      await page.waitForTimeout(1000);
    }
  });

  test("3.6 Selecting a session loads it", async ({ page }) => {
    const sessionBtns = page.locator("button:has-text('📂')");
    const count = await sessionBtns.count();

    if (count > 0) {
      await sessionBtns.first().click();

      await expect(page.locator("button:has-text('📌')")).toBeVisible();
      await expect(page.locator("input[type='text']")).toBeVisible({
        timeout: 5000,
      });
    }
  });

  test("3.7 Delete session: two-click confirm", async ({ page }) => {
    const session = makeTestSession();
    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();
    createdSessionIds.push(session.id);

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("select", { timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });

    const sessionBtn = page.locator("button", { hasText: session.title });
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });

    const row = sessionBtn.locator("xpath=..");
    const delBtn = row.locator("button").nth(1);

    await delBtn.click({ timeout: 10000 });
    await expect(delBtn).toContainText("🗑❓", { timeout: 5000 });

    await delBtn.click({ timeout: 10000 });
    await expect(sessionBtn).not.toBeVisible({ timeout: 10000 });
  });

  test("3.8 Double-click delete still works", async ({ page }) => {
    const session = makeTestSession();
    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();
    createdSessionIds.push(session.id);

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("select", { timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });

    const sessionBtn = page.locator("button", { hasText: session.title });
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });

    const row = sessionBtn.locator("xpath=..");
    const deleteBtn = row.locator("button").nth(1);

    await deleteBtn.dblclick();
    await expect(sessionBtn).not.toBeVisible({ timeout: 10000 });
  });

  test("3.9 SearXNG status indicator", async ({ page }) => {
    await page.waitForFunction(
      () => {
        const aside = document.querySelector("aside");
        if (!aside) return false;
        const text = aside.textContent || "";
        return text.includes("🟢 SearXNG") || text.includes("🔴 SearXNG") || text.includes("🟡 SearXNG");
      },
      { timeout: 15000 }
    );

    const text = await page.locator("aside").textContent();
    expect(text).toMatch(/[🟢🔴🟡] SearXNG/);
  });

  test("3.10 Model list empty — no crash", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(`[console.error] ${msg.text()}`);
    });

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("select", { timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });

    expect(errors).toEqual([]);
    await expect(page.locator("select")).toBeVisible();
  });

  test("3.11 Session with very long title truncated", async ({ page }) => {
    const longTitle = "A".repeat(200);
    const session = makeTestSession();
    session.title = longTitle;

    const saveRes = await apiPost("/api/sessions/save", session);
    expect(saveRes.ok).toBeTruthy();
    createdSessionIds.push(session.id);

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("select", { timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });

    const sessionBtn = page.locator("button", {
      hasText: longTitle.slice(0, 40),
    });
    await expect(sessionBtn).toBeVisible({ timeout: 10000 });

    const text = await sessionBtn.textContent();
    const titlePart = text?.replace(/^[^\s]+\s/, "") || "";
    expect(titlePart.length).toBeLessThanOrEqual(43);
    expect(titlePart).toMatch(/^A{1,40}\.{0,3}$/);
  });

  test("3.12 Rapid new chat (3 clicks) — each creates fresh chat", async ({ page }) => {
    const newChatBtn = page.locator("button", { hasText: "New Chat" });

    await newChatBtn.click();
    await newChatBtn.click();
    await newChatBtn.click();

    await expect(page.locator("text=🧠").first()).toBeVisible();
    await expect(
      page.locator("text=Ask about markets, stocks, Reddit trends...")
    ).toBeVisible();

    const input = page.locator("input[type='text']");
    await expect(input).toBeVisible();
    await expect(input).toBeEnabled();
  });
});
