import {
  test,
  expect,
  waitForChatReady,
  sendMessage,
  collectConsoleErrors,
  mockChatAPI,
} from "./helpers";

const SEND_BUTTON = () => ({ name: "➤" });

test.describe("Basic Chat", () => {
  test.beforeEach(async ({ page }) => {
    await mockChatAPI(page);
    await page.goto("http://localhost:3000", { waitUntil: "load" });
    await waitForChatReady(page);
  });

  test("1.1 Empty state renders placeholder", async ({ page }) => {
    const errors = collectConsoleErrors(page);

    await expect(page.getByText("🧠", { exact: true })).toBeVisible();
    await expect(
      page.getByText("Ask about markets, stocks, Reddit trends..."),
    ).toBeVisible();
    await expect(
      page.locator('[class*="markdown-content"]'),
    ).toHaveCount(0);

    expect(errors).toHaveLength(0);
  });

  test("1.2 User message appears after sending", async ({ page }) => {
    await sendMessage(page, "hi");

    const message = page.locator(".markdown-content").first();
    await expect(message).toContainText("hi", { timeout: 15000 });

    const userContainer = page.locator('div[style*="flex-end"]');
    await expect(userContainer).toBeVisible();
  });

  test("1.3 Send button disabled when input is empty", async ({ page }) => {
    const sendButton = page.getByRole("button", SEND_BUTTON());
    const input = page.locator("input[type='text']");

    await expect(sendButton).toBeDisabled();

    await input.fill("hello");
    await expect(sendButton).not.toBeDisabled();

    await input.fill("");
    await expect(sendButton).toBeDisabled();
  });

  test("1.4 Send button enabled when input has text", async ({ page }) => {
    const input = page.locator("input[type='text']");
    const sendButton = page.getByRole("button", SEND_BUTTON());

    await input.fill("test");
    await expect(sendButton).not.toBeDisabled();
  });

  test("1.5 Input and button disabled during submitted/streaming", async ({
    page,
  }) => {
    test.setTimeout(60000);
    const input = page.locator("input[type='text']");

    await sendMessage(page, "hello");

    await expect(input).toBeDisabled({ timeout: 10000 });

    await expect(input).toBeEnabled({ timeout: 45000 });
  });

  test("1.6 Loading indicator appears while waiting", async ({ page }) => {
    test.setTimeout(60000);
    const input = page.locator("input[type='text']");
    const sendButton = page.getByRole("button", SEND_BUTTON());

    await sendMessage(page, "hello");

    await expect(input).toBeDisabled({ timeout: 10000 });
    await expect(sendButton).toBeDisabled();
  });

  test("1.7 Loading indicator disappears when assistant message arrives", async ({
    page,
  }) => {
    test.setTimeout(60000);
    const input = page.locator("input[type='text']");

    await sendMessage(page, "hello");

    await expect(input).toBeEnabled({ timeout: 45000 });

    await expect(page.locator(".spinner")).not.toBeVisible();
    await expect(page.getByText("Thinking...")).not.toBeVisible();
  });

  test("1.8 Assistant response renders: left-aligned", async ({ page }) => {
    test.setTimeout(60000);

    await sendMessage(page, "hello");

    const input = page.locator("input[type='text']");
    await expect(input).toBeEnabled({ timeout: 45000 });

    const assistantContainer = page
      .locator('div[style*="flex-start"]')
      .first();
    await expect(assistantContainer).toBeVisible();
  });

  test("1.9 Shift+Enter does NOT send (message stays in input)", async ({
    page,
  }) => {
    const input = page.locator("input[type='text']");

    await input.fill("shift test");
    await page.keyboard.press("Shift+Enter");
    await page.waitForTimeout(500);

    await expect(input).toHaveValue("shift test");
    await expect(
      page.locator('[class*="markdown-content"]'),
    ).toHaveCount(0);
  });

  test("1.10 Double-rapid Enter sends only one message", async ({ page }) => {
    test.setTimeout(60000);
    const input = page.locator("input[type='text']");

    await input.pressSequentially("double enter test", { delay: 5 });
    await page.keyboard.press("Enter");
    await page.keyboard.press("Enter");

    await expect(input).toBeDisabled({ timeout: 10000 });

    await expect(input).toBeEnabled({ timeout: 45000 });

    await expect(
      page.locator('[class*="markdown-content"]'),
    ).toHaveCount(2);
  });

  test("1.11 Unicode/emoji messages render correctly", async ({ page }) => {
    test.setTimeout(60000);

    await sendMessage(page, "🚀 moon mission");

    const message = page.locator(".markdown-content").first();
    await expect(message).toContainText("🚀", { timeout: 15000 });
  });

  test("1.12 Very long message (5000 chars) sends and renders", async ({
    page,
  }) => {
    test.setTimeout(120000);

    const longText = "A".repeat(5000) + "END";
    await sendMessage(page, longText);

    const message = page.locator(".markdown-content").first();
    await expect(message).toContainText("END", { timeout: 15000 });

    const input = page.locator("input[type='text']");
    await expect(input).toBeEnabled({ timeout: 90000 });
  });

  test("1.13 Whitespace-only input does NOT send", async ({ page }) => {
    const input = page.locator("input[type='text']");

    await input.fill("   ");
    await input.press("Enter");
    await page.waitForTimeout(500);

    await expect(
      page.locator('[class*="markdown-content"]'),
    ).toHaveCount(0);
    await expect(input).toHaveValue("   ");
  });

  test("1.14 Mutation test: whitespace guard", async ({ page }) => {
    const input = page.locator("input[type='text']");

    await input.fill("   ");
    await input.press("Enter");
    await page.waitForTimeout(500);

    await expect(
      page.locator('[class*="markdown-content"]'),
    ).toHaveCount(0);
  });
});
