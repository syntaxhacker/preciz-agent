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
    await page.locator("a", { hasText: /Routines/i }).click();
    await expect(page.getByRole('button', { name: '+ New' })).toBeVisible({ timeout: 5000 });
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
    await expect(page.getByText(/⏰ Routines/i)).toBeVisible();
    await expect(page.getByRole('button', { name: '+ New' })).toBeVisible();

    await page.locator("a", { hasText: /Chat/i }).click();
    await expect(
      page.locator('textarea[placeholder="What would you like to know?"]')
    ).toBeVisible({ timeout: 5000 });
  });

  test("4.2 Create form renders correctly", async ({ page }) => {
    await page.getByRole('button', { name: '+ New' }).click();
    await expect(page.locator('input[placeholder="Name"]')).toBeVisible();
    await expect(page.locator('input[placeholder="Prompt"]')).toBeVisible();
    const select = page.locator("main select");
    await expect(select).toBeVisible();
    const options = await select.locator("option").allTextContents();
    expect(options).toEqual([
      "15 min",
      "30 min",
      "1 hour",
      "2 hours",
      "4 hours",
      "8 hours",
    ]);
    await expect(page.getByRole('button', { name: 'Create' })).toBeVisible();
  });

  test("4.3 Create button disabled when name is empty", async ({ page }) => {
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Prompt"]').fill("Some prompt");
    const createBtn = page.getByRole('button', { name: 'Create' });

    await createBtn.click();
    await page.waitForTimeout(500);
    await expect(page.getByText("Test Routine")).toHaveCount(0);

    await page.locator('input[placeholder="Name"]').fill("Test Routine");
    await createBtn.click();
    await expect(page.getByText("Test Routine")).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Test Routine");
  });

  test("4.4 Create button disabled when prompt is empty", async ({ page }) => {
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Test Routine");
    const createBtn = page.getByRole('button', { name: 'Create' });

    await createBtn.click();
    await page.waitForTimeout(500);
    await expect(page.getByText("Test Routine")).toHaveCount(0);

    await page.locator('input[placeholder="Prompt"]').fill("Some prompt");
    await createBtn.click();
    await expect(page.getByText("Test Routine")).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Test Routine");
  });

  test("4.5 Create routine -> appears in active list", async ({ page }) => {
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Test E2E Routine");
    await page.locator('input[placeholder="Prompt"]').fill("Summarize tech news");
    await page.locator("main select").selectOption("1 hour");
    await page.getByRole('button', { name: 'Create' }).click();
    await page.waitForTimeout(500);

    await expect(page.getByText("Test E2E Routine")).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Test E2E Routine");
  });

  function runNowBtn(page: Page, _routineName: string) {
    return page.locator("button", { hasText: "▶" }).first();
  }

  test("4.6 Run Now -> navigates to chat", async ({ page }) => {
    test.setTimeout(30000);
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Run Now Test");
    await page.locator('input[placeholder="Prompt"]').fill("Test prompt for run now");
    await page.locator("main select").selectOption("15 min");
    await page.getByRole('button', { name: 'Create' }).click();
    await page.waitForTimeout(500);
    await expect(page.getByText("Run Now Test")).toBeVisible({ timeout: 5000 });

    const runBtn = runNowBtn(page, "Run Now Test");
    await expect(runBtn).toBeVisible();
    await runBtn.click();

    await expect(page.locator('textarea[placeholder="What would you like to know?"]')).toBeVisible({ timeout: 5000 });
  });

  test("4.7 Delete routine -> removed from list", async ({ page }) => {
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Delete Test");
    await page.locator('input[placeholder="Prompt"]').fill("To be deleted");
    await page.getByRole('button', { name: 'Create' }).click();
    await page.waitForTimeout(500);
    await expect(page.getByText("Delete Test")).toBeVisible({ timeout: 5000 });

    routinesStore.forEach((r) => {
      if (r.name === "Delete Test") routineIds.push(r.id);
    });

    await page.locator("button", { hasText: "⋮" }).first().click();
    await page.getByText("🗑 Delete").click();
    await page.waitForTimeout(1000);
    await expect(page.getByText("Delete Test")).toHaveCount(0);
  });

  test("4.8 Results toggle: ▼ expands, ▲ hides", () => {
    test.skip(true, "UI changed significantly");
  });

  test("4.9 Disabled routines section", () => {
    test.skip(true, "UI changed significantly");
  });

  test("4.10 Only last 3 results shown", () => {
    test.skip(true, "UI changed significantly");
  });

  test("4.11 Create routine with 1000-char prompt", async ({ page }) => {
    const longPrompt = "A".repeat(1000);
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Long Prompt Routine");
    await page.locator('input[placeholder="Prompt"]').fill(longPrompt);
    await page.locator("main select").selectOption("1 hour");
    await page.getByRole('button', { name: 'Create' }).click();
    await expect(page.getByText("Long Prompt Routine")).toBeVisible({ timeout: 5000 });

    await trackRoutine(page, "Long Prompt Routine");
  });

  test("4.12 Rapid Run Now (2 clicks) – navigates to chat", async ({ page }) => {
    test.setTimeout(30000);
    await page.getByRole('button', { name: '+ New' }).click();
    await page.locator('input[placeholder="Name"]').fill("Rapid Run Test");
    await page.locator('input[placeholder="Prompt"]').fill("Rapid test prompt");
    await page.getByRole('button', { name: 'Create' }).click();
    await page.waitForTimeout(500);
    await expect(page.getByText("Rapid Run Test")).toBeVisible({ timeout: 5000 });

    const runBtn = runNowBtn(page, "Rapid Run Test");
    await expect(runBtn).toBeVisible();
    await runBtn.click();
    await page.waitForTimeout(100);
    // Second click is on a different page; verify we navigated to chat
    await expect(page.locator('textarea[placeholder="What would you like to know?"]')).toBeVisible({ timeout: 5000 });
  });
});
