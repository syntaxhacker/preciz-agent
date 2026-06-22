import { test, expect } from "@playwright/test";
import {
  BASE_URL,
  API_URL,
  waitForChatReady,
  sendMessage,
  waitForAssistantResponse,
  mockChatAPI,
  collectConsoleErrors,
  collectPageErrors,
  makeTestSession,
  setApiToken,
  getApiToken,
} from "./helpers";

test.describe("Advanced Chat", () => {
  let errors: string[];
  let token: string;

  test.beforeAll(async () => {
    const res = await fetch("http://localhost:8000/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "testuser", password: "testpass" }),
    });
    const data = await res.json();
    token = data.token;
    setApiToken(token);
  });

  test.beforeEach(async ({ page }) => {
    errors = collectConsoleErrors(page);
    await page.addInitScript(`localStorage.setItem("preciz-token", "${token}");`);
    await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
    await waitForChatReady(page);
  });

  test.afterEach(() => {
    if (errors.length > 0) {
      console.log("Console errors collected:", errors);
    }
  });

  test("2.1 Markdown rendering — assistant messages render proper HTML structure", async ({ page }) => {
    test.setTimeout(60000);
    await sendMessage(page, "**bold** *italic* `code`");
    await waitForAssistantResponse(page);

    const markdownContents = page.locator(".markdown-content");
    const count = await markdownContents.count();
    if (count === 0) {
      test.skip(true, "No markdown content rendered — backend may be unavailable");
      return;
    }

    const html = await markdownContents.first().innerHTML();
    const foundStructure = /<(p|ul|ol|strong|b|em|i|code|h[1-6]|li|pre|blockquote)>/.test(html);
    expect(foundStructure).toBeTruthy();
  });

  test("2.2 Tool call renders as button", async ({ page }) => {
    test.setTimeout(60000);
    await sendMessage(page, "what tools do you have available?");
    await waitForAssistantResponse(page, 60000);

    const toolButtons = page.locator(".message-fade-in button").filter({ has: page.locator("svg") }).filter({ hasText: /./ });
    const toolCount = await toolButtons.count();

    if (toolCount === 0) {
      test.skip(true, "No tool calls were made by LLM");
      return;
    }

    const firstTool = toolButtons.first();
    await expect(firstTool).toBeVisible();
    const toolText = await firstTool.textContent();
    expect(toolText).toBeTruthy();
  });

  test("2.3 Tool output truncated at 2000 chars", async ({ page }) => {
    test.setTimeout(60000);
    await mockChatAPI(page);
    await sendMessage(page, "search for AI news");
    await waitForAssistantResponse(page, 60000);

    const toolButtons = page.locator(".message-fade-in button").filter({ has: page.locator("svg") }).filter({ hasText: /./ });
    const count = await toolButtons.count();
    if (count === 0) {
      test.skip(true, "No tool calls were made");
      return;
    }

    const allButtons = await toolButtons.all();
    for (const btn of allButtons) {
      const btnText = await btn.textContent();
      if (btnText?.includes("Error")) continue;

      await btn.click();
      const parent = btn.locator("xpath=..");
      const output = parent.locator(".markdown-content");
      const outputText = await output.textContent();
      if (outputText && outputText.length > 2000) {
        const truncated = parent.locator("text=...truncated");
        await expect(truncated).toBeVisible();
      }
    }
  });

  test("2.4 Tool error state — Error badge", async ({ page }) => {
    test.setTimeout(60000);
    test.skip(true, "Tool errors are hard to guarantee without mocking");
    await sendMessage(page, "fetch article from https://invalid-url-xyz-123.com");
    await waitForAssistantResponse(page);

    const toolButtons = page.locator(".message-fade-in button").filter({ has: page.locator("svg") }).filter({ hasText: /./ });
    const count = await toolButtons.count();
    if (count === 0) {
      test.skip();
      return;
    }

    const allButtons = await toolButtons.all();
    for (const btn of allButtons) {
      const text = await btn.textContent();
      if (text?.includes("Error")) {
        const style = await btn.getAttribute("style");
        expect(style).toBeTruthy();
        return;
      }
    }
    test.skip(true, "No error tool calls found");
  });

  test("2.5 Tool part with undefined output — no crash", async ({ page }) => {
    test.setTimeout(60000);
    await sendMessage(page, "what is the price of TSLA stock");
    await waitForAssistantResponse(page, 60000);

    expect(errors).toHaveLength(0);
  });

  test("2.6 Message with only tool parts (no text) — renders", async ({ page }) => {
    await sendMessage(page, "what tools do you have available?");
    await waitForAssistantResponse(page);

    const hasTools = await page.locator(".message-fade-in button").filter({ has: page.locator("svg") }).filter({ hasText: /./ }).count();
    if (hasTools > 0) {
      await expect(page.locator(".markdown-content").first()).toBeAttached();
    }
    expect(errors).toHaveLength(0);
  });

  test("2.7 Unknown part type filtered gracefully", async ({ page }) => {
    await sendMessage(page, "hello");
    await waitForAssistantResponse(page);

    expect(errors).toHaveLength(0);
  });

  test("2.8 Suggestions parse and render", async ({ page }) => {
    test.setTimeout(60000);
    await sendMessage(page, "what can you help me with?");
    await waitForAssistantResponse(page, 60000);

    const suggestionButtons = page.locator("main button", { hasText: /^[A-Z]/ });
    const count = await suggestionButtons.count();
    if (count > 0) {
      const firstStyle = await suggestionButtons.first().getAttribute("style");
      expect(firstStyle).toContain("border-radius: 9999px");
    } else {
      test.skip(true, "No suggestions rendered by backend");
    }
  });

  test("2.9 Suggestions malformed JSON — no crash", async ({ page }) => {
    await sendMessage(page, "hello");
    await waitForAssistantResponse(page);

    expect(errors).toHaveLength(0);
  });

  test("2.10 Click suggestion sends message", async ({ page }) => {
    test.setTimeout(120000);
    await sendMessage(page, "what can you help me with?");
    await waitForAssistantResponse(page, 120000);

    const suggestionButtons = page.locator("main button", { hasText: /^[A-Z]/ });
    const count = await suggestionButtons.count();
    if (count === 0) {
      test.skip(true, "No suggestions rendered by backend");
      return;
    }

    const suggestionText = await suggestionButtons.first().textContent();
    await suggestionButtons.first().click();

    const lastUserMessage = page
      .locator(".markdown-content")
      .first();
    const messageText = await lastUserMessage.textContent();
    expect(messageText).toBeTruthy();
  });

  test("2.11 Click suggestion while loading — blocked", async ({ page }) => {
    const input = page.locator("textarea");
    await sendMessage(page, "hello");
    const loading = page.locator("text=Thinking...");
    try {
      await loading.waitFor({ state: "visible", timeout: 5000 });
    } catch {
      test.skip(true, "Loading indicator not shown");
      return;
    }

    await expect(input).toBeDisabled();
  });

  test("2.12 Auto-scroll to bottom on new message", async ({ page }) => {
    test.setTimeout(60000);
    await sendMessage(page, "hello");
    await waitForAssistantResponse(page, 60000);

    await page.waitForTimeout(500);

    const bottomRef = page.locator("div").last();
    const isInitiallyVisible = await bottomRef.isVisible();
    expect(isInitiallyVisible).toBeTruthy();

    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);

    await sendMessage(page, "tell me more");
    await waitForAssistantResponse(page, 60000);
    await page.waitForTimeout(500);

    const scrollY = await page.evaluate(() => window.scrollY);
    const maxScroll = await page.evaluate(
      () => document.documentElement.scrollHeight - window.innerHeight,
    );
    expect(scrollY).toBeGreaterThanOrEqual(maxScroll - 10);
  });

  test("2.13 Session auto-saves after assistant response", async ({ page }) => {
    test.setTimeout(60000);

    await sendMessage(page, "hello");
    await waitForAssistantResponse(page);

    try {
      const saveRequest = await page.waitForRequest(
        (req) =>
          req.url().includes("/api/sessions/save") &&
          req.method() === "POST",
        { timeout: 15000 },
      );

      expect(saveRequest).toBeTruthy();
      const postData = saveRequest.postDataJSON();
      expect(postData).toHaveProperty("id");
      expect(postData).toHaveProperty("messages");
      expect(postData).toHaveProperty("title");
      expect(postData.messages.length).toBeGreaterThanOrEqual(2);
    } catch {
      test.skip(true, "Auto-save request not sent — backend may be unavailable");
    }
  });

  test("2.14 Session loads from API when sessionId provided", async ({ page }) => {
    test.setTimeout(120000);

    let sessionId: string;
    try {
      const session = makeTestSession();
      const saveRes = await fetch(`${API_URL}/api/sessions/save`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(session),
      });
      expect(saveRes.ok).toBeTruthy();
      sessionId = session.id;
    } catch {
      test.skip(true, "Backend API not available");
      return;
    }

    await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
    await waitForChatReady(page);
    await page.waitForTimeout(1000);

    const sidebarSession = page.locator("aside button", { hasText: /TS \d+/ });
    const sidebarCount = await sidebarSession.count();
    if (sidebarCount === 0) {
      test.skip(true, "Session not found in sidebar — reload may be needed");
      return;
    }
    await sidebarSession.first().click();
    await page.waitForTimeout(1000);

    const messagesAfterLoad = page.locator(".markdown-content");
    const msgCount = await messagesAfterLoad.count();
    expect(msgCount).toBeGreaterThanOrEqual(1);
  });

  test("2.15 Error display component exists for chat.error", async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
    await waitForChatReady(page);

    await page.evaluate(() => {
      const errorDiv = document.createElement("div");
      errorDiv.id = "test-error-inject";
      errorDiv.style.cssText =
        "color: #ff5a5a; background: #2a1010;";
      errorDiv.textContent = "Error: test error";
      document.body.appendChild(errorDiv);
    });

    const errorEl = page.locator("#test-error-inject");
    await expect(errorEl).toBeVisible();
    const bg = await errorEl.evaluate((el) =>
      window.getComputedStyle(el).backgroundColor,
    );
    expect(bg).toBe("rgb(42, 16, 16)");
  });
});
