import { test, expect } from "@playwright/test";

test.describe("Chat", () => {
  test("user message appears after sending", async ({ page }) => {
    // Capture all console messages
    const logs: string[] = [];
    page.on("console", (msg) => {
      logs.push(`[${msg.type()}] ${msg.text()}`);
    });
    page.on("pageerror", (err) => logs.push(`[PAGE_ERROR] ${err.message}`));

    await page.goto("http://localhost:3000", { waitUntil: "networkidle" });

    // Wait for the input to be visible
    const input = page.locator("input[type='text']");
    await expect(input).toBeVisible({ timeout: 10000 });

    // Type and send a message
    await input.fill("hi");
    await input.press("Enter");

    // Wait a moment for the message to process
    await page.waitForTimeout(2000);

    // Print logs
    console.log("=== Console Logs ===");
    logs.forEach((l) => console.log(l));
    console.log("=== End Logs ===");

    // Take a screenshot
    await page.screenshot({ path: "/tmp/chat-after-send.png", fullPage: true });

    // Check if the user's "hi" appears somewhere in the DOM
    const pageContent = await page.content();
    console.log("=== Page Contains 'hi':", pageContent.includes("hi"));

    // Check for the message element
    const messageElements = page.locator('[class*="markdown-content"]');
    console.log("Message elements count:", await messageElements.count());
    for (let i = 0; i < await messageElements.count(); i++) {
      console.log(`  Element ${i}:`, await messageElements.nth(i).textContent());
    }
  });
});
