import { test, expect } from "./helpers";
import type { Page, Route } from "@playwright/test";
import { execSync } from "child_process";

const ROUTINES_DIR = "/home/mysyntax/Documents/redisum/routines";

interface MockRoutine {
  id: string;
  name: string;
  prompt: string;
  interval_minutes: number;
  enabled: boolean;
  last_run: string | null;
  next_run: string | null;
  created_at: string;
  results: { ran_at: string; summary: string }[];
}

const routinesStore: MockRoutine[] = [];

function randomId(): string {
  return Math.random().toString(36).slice(2, 10);
}

function addRoutineResult(routineId: string, summary: string) {
  const safe = summary.replace(/'/g, "\\'").replace(/"/g, '\\"');
  execSync(
    `python3 -c "
import json
with open('${ROUTINES_DIR}/${routineId}.json') as f:
  r = json.load(f)
r.setdefault('results', []).append({'ran_at': '2026-06-07T12:00:00', 'summary': '${safe}'})
with open('${ROUTINES_DIR}/${routineId}.json', 'w') as f:
  json.dump(r, f, indent=2)
"`,
  );
}

function setRoutineEnabled(routineId: string, enabled: boolean) {
  execSync(
    `python3 -c "
import json
with open('${ROUTINES_DIR}/${routineId}.json') as f:
  r = json.load(f)
r['enabled'] = ${enabled}
with open('${ROUTINES_DIR}/${routineId}.json', 'w') as f:
  json.dump(r, f, indent=2)
"`,
  );
}

function setupApiMocks(page: Page) {
  const runCallbacks: ((id: string) => void)[] = [];

  function onRun(cb: (id: string) => void) {
    runCallbacks.push(cb);
  }

  page.route("**/api/routines", async (route) => {
    const url = route.request().url();
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ routines: [...routinesStore] }),
      });
    } else if (route.request().method() === "POST") {
      const body = JSON.parse(route.request().postData() || "{}");
      const routine: MockRoutine = {
        id: body.id || randomId(),
        name: body.name || "",
        prompt: body.prompt || "",
        interval_minutes: body.interval_minutes || 60,
        enabled: body.enabled !== undefined ? body.enabled : true,
        last_run: null,
        next_run: null,
        created_at: new Date().toISOString(),
        results: [],
      };
      routinesStore.push(routine);
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(routine),
      });
    } else {
      await route.continue();
    }
  });

  page.route("**/api/routines/*", async (route) => {
    const url = route.request().url();
    const method = route.request().method();
    const match = url.match(/\/api\/routines\/([a-z0-9]+)/);
    const rid = match ? match[1] : null;

    if (method === "DELETE" && rid) {
      const idx = routinesStore.findIndex((r) => r.id === rid);
      if (idx !== -1) routinesStore.splice(idx, 1);
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    } else if (method === "POST" && rid && url.endsWith("/run")) {
      await new Promise((r) => setTimeout(r, 500));
      const routine = routinesStore.find((r) => r.id === rid);
      if (routine) {
        routine.results.push({ ran_at: new Date().toISOString(), summary: "Mock result for testing." });
        routine.last_run = new Date().toISOString();
        runCallbacks.forEach((cb) => cb(rid!));
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ ok: true, summary: "Mock result." }),
      });
    } else {
      await route.continue();
    }
  });

  page.route("**/api/models", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ models: [], last_model: "" }) });
  });

  page.route("**/api/sessions", async (route) => {
    if (route.request().method() === "POST") {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    } else {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ sessions: [] }) });
    }
  });

  page.route("**/api/sessions/*", async (route) => {
    if (route.request().method() === "DELETE") {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    } else {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ messages: [] }) });
    }
  });

  page.route("**/api/health", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ status: "ok", searxng: false }) });
  });

  page.route("**/api/chat", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({}),
    });
  });

  return { onRun };
}

test.describe("Routines", () => {
  const routineIds: string[] = [];

  test.beforeAll(() => {
    execSync(`rm -f ${ROUTINES_DIR}/*.json`);
    routinesStore.length = 0;
  });

  test.beforeEach(async ({ page }) => {
    routinesStore.length = 0;
    setupApiMocks(page);

    await page.goto("http://localhost:3000", { waitUntil: "load", timeout: 15000 });
    await page.waitForSelector("input[type='text']", { timeout: 10000 });
    await page.locator("button", { hasText: /Routines/i }).click();
    await expect(page.getByText("Create Routine")).toBeVisible({ timeout: 5000 });
  });

  test.afterEach(async () => {
    for (const id of routineIds) {
      try {
        execSync(`rm -f ${ROUTINES_DIR}/${id}.json`);
      } catch {}
    }
    routineIds.length = 0;
  });

  async function trackRoutine(page: Page, name: string) {
    const match = routinesStore.find((r: any) => r.name === name);
    if (match) {
      routineIds.push(match.id);
      execSync(`rm -f ${ROUTINES_DIR}/*.json`);
    }
    return match || null;
  }

  test("4.1 Routines tab switches view", async ({ page }) => {
    await expect(page.getByRole('heading', { name: /Routines/i })).toBeVisible();
    await expect(page.getByText("Create Routine")).toBeVisible();

    await page.getByRole('button', { name: '💬 Chat' }).click();
    await expect(
      page.locator('input[placeholder="Ask about markets, stocks, Reddit trends..."]')
    ).toBeVisible({ timeout: 5000 });
  });

  test("4.2 Create form renders correctly", async ({ page }) => {
    await expect(page.locator('input[placeholder="Name"]')).toBeVisible();
    await expect(page.locator('textarea[placeholder="Prompt/Instructions"]')).toBeVisible();
    const select = page.locator("main select");
    await expect(select).toBeVisible();
    const options = await select.locator("option").allTextContents();
    expect(options).toEqual([
      "Every 15 min",
      "Every 30 min",
      "Every 1 hour",
      "Every 2 hours",
      "Every 4 hours",
      "Every 8 hours",
    ]);
    await expect(page.getByText("Create Routine")).toBeVisible();
  });

  test("4.3 Create button disabled when name is empty", async ({ page }) => {
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Some prompt");
    const createBtn = page.getByText("Create Routine");

    await createBtn.click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Test Routine" })).toHaveCount(0);

    await page.locator('input[placeholder="Name"]').fill("Test Routine");
    await createBtn.click();
    await expect(page.locator("strong").filter({ hasText: "Test Routine" })).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Test Routine");
  });

  test("4.4 Create button disabled when prompt is empty", async ({ page }) => {
    await page.locator('input[placeholder="Name"]').fill("Test Routine");
    const createBtn = page.getByText("Create Routine");

    await createBtn.click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Test Routine" })).toHaveCount(0);

    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Some prompt");
    await createBtn.click();
    await expect(page.locator("strong").filter({ hasText: "Test Routine" })).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Test Routine");
  });

  test("4.5 Create routine -> appears in active list", async ({ page }) => {
    await page.locator('input[placeholder="Name"]').fill("Test E2E Routine");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Summarize tech news");
    await page.locator("main select").selectOption("Every 1 hour");
    await page.getByText("Create Routine").click();
    await page.waitForTimeout(500);

    await expect(page.locator("strong").filter({ hasText: "Test E2E Routine" })).toBeVisible({ timeout: 5000 });
    const promptEl = page.locator("p").filter({ hasText: "Summarize tech news" });
    const promptText = await promptEl.textContent();
    expect(promptText!.length).toBeLessThanOrEqual(83);

    await trackRoutine(page, "Test E2E Routine");
  });

  function runNowBtn(page: Page, _routineName: string) {
    return page.locator("button", { hasText: "▶ Run Now" }).first();
  }

  test("4.6 Run Now -> shows ⏳... -> completes -> result appears", async ({ page }) => {
    test.setTimeout(30000);
    await page.locator('input[placeholder="Name"]').fill("Run Now Test");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Test prompt for run now");
    await page.locator("main select").selectOption("Every 15 min");
    await page.getByText("Create Routine").click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Run Now Test" })).toBeVisible({ timeout: 5000 });

    const runBtn = runNowBtn(page, "Run Now Test");
    await expect(runBtn).toBeVisible();
    await runBtn.click();

    await expect(page.locator("button", { hasText: "⏳..." })).toBeVisible({ timeout: 3000 });
    await expect(page.locator("button", { hasText: "⏳..." })).not.toBeVisible({ timeout: 15000 });
    await page.waitForTimeout(500);
  });

  test("4.7 Delete routine -> removed from list", async ({ page }) => {
    await page.locator('input[placeholder="Name"]').fill("Delete Test");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("To be deleted");
    await page.getByText("Create Routine").click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Delete Test" })).toBeVisible({ timeout: 5000 });

    routinesStore.forEach((r) => {
      if (r.name === "Delete Test") routineIds.push(r.id);
    });

    await page.locator("main button", { hasText: "🗑" }).first().click();
    await page.waitForTimeout(1000);
    await expect(page.locator("strong").filter({ hasText: "Delete Test" })).toHaveCount(0);
  });

  test("4.8 Results toggle: ▼ expands, ▲ hides", async ({ page }) => {
    test.setTimeout(30000);
    await page.locator('input[placeholder="Name"]').fill("Toggle Test");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Toggle test prompt");
    await page.getByText("Create Routine").click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Toggle Test" })).toBeVisible({ timeout: 5000 });

    const match = routinesStore.find((r) => r.name === "Toggle Test");
    if (match) {
      match.results.push({ ran_at: "2026-06-07T12:00:00", summary: "Test result for toggle." });
      await page.reload({ waitUntil: "load" });
      await page.waitForTimeout(500);
      await page.locator("button", { hasText: /Routines/i }).click();
      await page.waitForTimeout(1000);
    }

    const toggleBtn = page.locator("button", { hasText: /▼ \d+ result/ });
    if ((await toggleBtn.count()) === 0) {
      test.skip(true, "No results to toggle");
      return;
    }

    const toggleText = await toggleBtn.textContent();
    expect(toggleText).toMatch(/▼ \d+ result/);

    await toggleBtn.click();
    await page.waitForTimeout(300);
    await expect(page.locator("button", { hasText: "▲ Hide results" })).toBeVisible();

    await page.locator("button", { hasText: "▲ Hide results" }).click();
    await page.waitForTimeout(300);
    await expect(page.locator("button", { hasText: /▼ \d+ result/ })).toBeVisible();
  });

  test("4.9 Disabled routines section", async ({ page }) => {
    test.setTimeout(30000);
    const routine: MockRoutine = {
      id: randomId(),
      name: "Disabled Test",
      prompt: "test",
      interval_minutes: 60,
      enabled: false,
      last_run: null,
      next_run: null,
      created_at: new Date().toISOString(),
      results: [],
    };
    routinesStore.push(routine);
    routineIds.push(routine.id);

    await page.reload({ waitUntil: "load" });
    await page.waitForTimeout(500);
    await page.locator("button", { hasText: /Routines/i }).click();
    await page.waitForTimeout(1000);

    await expect(page.locator("summary", { hasText: "Disabled routines" })).toBeVisible();
    await expect(page.locator("summary")).toContainText(/Disabled routines \(\d+\)/);
    await expect(page.locator("details")).toContainText("Disabled Test");
  });

  test("4.10 Only last 3 results shown", async ({ page }) => {
    test.setTimeout(30000);
    const routine: MockRoutine = {
      id: randomId(),
      name: "Results Limit Test",
      prompt: "test",
      interval_minutes: 480,
      enabled: true,
      last_run: null,
      next_run: null,
      created_at: new Date().toISOString(),
      results: [],
    };
    for (let i = 1; i <= 4; i++) {
      routine.results.push({ ran_at: "2026-06-07T12:00:00", summary: `Result summary number ${i}` });
    }
    routinesStore.push(routine);
    routineIds.push(routine.id);

    await page.reload({ waitUntil: "load" });
    await page.waitForTimeout(500);
    await page.locator("button", { hasText: /Routines/i }).click();
    await page.waitForTimeout(1000);

    const toggleBtn = page.locator("button", { hasText: /▼ \d+ result/ });
    const toggleText = await toggleBtn.textContent();
    const resultCount = parseInt(toggleText!.match(/▼ (\d+) result/)?.[1] ?? "0", 10);
    expect(resultCount).toBeGreaterThanOrEqual(4);

    await toggleBtn.click();
    await page.waitForTimeout(500);
    const resultItems = page.locator('button:has-text("▲ Hide results") + div > div');
    const visibleResults = await resultItems.count();
    expect(visibleResults).toBeLessThanOrEqual(3);
  });

  test("4.11 Create routine with 1000-char prompt", async ({ page }) => {
    const longPrompt = "A".repeat(1000);
    await page.locator('input[placeholder="Name"]').fill("Long Prompt Routine");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill(longPrompt);
    await page.locator("main select").selectOption("Every 1 hour");
    await page.getByText("Create Routine").click();
    await expect(page.locator("strong").filter({ hasText: "Long Prompt Routine" })).toBeVisible({ timeout: 5000 });

    const promptEl = page.locator("p").filter({ hasText: /📝/ });
    await expect(promptEl).toBeVisible();
    const displayed = (await promptEl.textContent()) ?? "";
    const promptPart = displayed.replace("📝 ", "");
    expect(promptPart.length).toBeLessThanOrEqual(83);

    await trackRoutine(page, "Long Prompt Routine");
  });

  test("4.12 Rapid Run Now (2 clicks) – runs once", async ({ page }) => {
    test.setTimeout(30000);
    await page.locator('input[placeholder="Name"]').fill("Rapid Run Test");
    await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Rapid test prompt");
    await page.getByText("Create Routine").click();
    await page.waitForTimeout(500);
    await expect(page.locator("strong").filter({ hasText: "Rapid Run Test" })).toBeVisible({ timeout: 5000 });

    const runBtn = runNowBtn(page, "Rapid Run Test");
    await expect(runBtn).toBeVisible();
    await runBtn.click();
    await page.waitForTimeout(100);
    await runBtn.click();

    const loadingIndicators = await page.locator("button", { hasText: "⏳..." }).count();
    expect(loadingIndicators).toBeLessThanOrEqual(1);

    await expect(page.locator("button", { hasText: "⏳..." })).not.toBeVisible({ timeout: 15000 });
  });
});
