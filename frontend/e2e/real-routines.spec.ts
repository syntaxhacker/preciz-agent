import { test, expect, API_URL } from "./helpers";
import type { APIRequestContext } from "@playwright/test";
import { makeTestRoutine } from "./helpers";

test.describe("Real Routines & Models", () => {
  test("T1: List models returns valid data", async ({ request }) => {
    test.setTimeout(60_000);
    const res = await request.get(`${API_URL}/api/models`);
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    expect(Array.isArray(body.models)).toBeTruthy();
    expect(body.models.length).toBeGreaterThan(0);
    for (const m of body.models) {
      expect(m.id).toBeTruthy();
      expect(m.name).toBeTruthy();
      expect(typeof m.context).toBe("number");
    }
    expect(typeof body.last_model).toBe("string");
    expect(body.last_model.length).toBeGreaterThan(0);
  });

  test("T2: Default model is a valid model id", async ({ request }) => {
    const res = await request.get(`${API_URL}/api/models`);
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    const modelIds = body.models.map((m: any) => m.id);
    expect(modelIds).toContain(body.last_model);
  });

  test("T3: Create routine with valid data", async ({ request }) => {
    const routine = makeTestRoutine();
    const createRes = await request.post(`${API_URL}/api/routines`, {
      data: routine,
    });
    expect(createRes.ok()).toBeTruthy();
    const created = await createRes.json();
    expect(created.id).toBeTruthy();
    expect(created.name).toBe(routine.name);
    expect(created.prompt).toBe(routine.prompt);
    expect(created.created_at).toBeTruthy();
    expect(typeof created.enabled).toBe("boolean");

    const listRes = await request.get(`${API_URL}/api/routines`);
    expect(listRes.ok()).toBeTruthy();
    const listBody = await listRes.json();
    const found = listBody.routines.find((r: any) => r.id === created.id);
    expect(found).toBeTruthy();

    await request.delete(`${API_URL}/api/routines/${created.id}`);
  });

  test("T4: Create routine with min interval (15 min)", async ({ request }) => {
    const routine = { ...makeTestRoutine(), interval_minutes: 15 };
    const res = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(res.ok()).toBeTruthy();
    const created = await res.json();
    expect(created.interval_minutes).toBe(15);
    await request.delete(`${API_URL}/api/routines/${created.id}`);
  });

  test("T5: Create routine with max interval (1440 min)", async ({ request }) => {
    const routine = { ...makeTestRoutine(), interval_minutes: 1440 };
    const res = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(res.ok()).toBeTruthy();
    const created = await res.json();
    expect(created.interval_minutes).toBe(1440);
    await request.delete(`${API_URL}/api/routines/${created.id}`);
  });

  test("T6: Routine execution produces summary", async ({ request }) => {
    test.setTimeout(300_000);
    const routine = {
      ...makeTestRoutine(),
      prompt: "What is 2+2? Answer in one word.",
    };
    const createRes = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(createRes.ok()).toBeTruthy();
    const created = await createRes.json();

    try {
      const runRes = await request.post(`${API_URL}/api/routines/${created.id}/run`, { data: {} });
      expect(runRes.ok()).toBeTruthy();
      const result = await runRes.json();
      expect(result.ok).toBe(true);
      expect(result.summary).toBeTruthy();
      expect(result.summary.length).toBeGreaterThan(0);
      const lower = result.summary.toLowerCase();
      expect(lower.includes("four") || lower.includes("4")).toBeTruthy();

      const getRes = await request.get(`${API_URL}/api/routines`);
      const listBody = await getRes.json();
      const updated = listBody.routines.find((r: any) => r.id === created.id);
      expect(updated.last_run).toBeTruthy();
    } finally {
      await request.delete(`${API_URL}/api/routines/${created.id}`);
    }
  });

  test("T7: Routine execution with longer prompt", async ({ request }) => {
    test.setTimeout(300_000);
    const routine = {
      ...makeTestRoutine(),
      prompt:
        "Explain the difference between a stack and a queue data structure. Include at least 3 sentences about each, with examples.",
    };
    const createRes = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(createRes.ok()).toBeTruthy();
    const created = await createRes.json();

    try {
      const runRes = await request.post(`${API_URL}/api/routines/${created.id}/run`, { data: {} });
      expect(runRes.ok()).toBeTruthy();
      const result = await runRes.json();
      expect(result.ok).toBe(true);
      expect(result.summary.length).toBeGreaterThan(50);

      const getRes = await request.get(`${API_URL}/api/routines`);
      const listBody = await getRes.json();
      const updated = listBody.routines.find((r: any) => r.id === created.id);
      expect(Array.isArray(updated.results)).toBeTruthy();
      expect(updated.results.length).toBeGreaterThanOrEqual(1);
    } finally {
      await request.delete(`${API_URL}/api/routines/${created.id}`);
    }
  });

  test("T8: Routine execution stores results", async ({ request }) => {
    test.setTimeout(300_000);
    const routine = {
      ...makeTestRoutine(),
      prompt: "Say hello in one word.",
    };
    const createRes = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(createRes.ok()).toBeTruthy();
    const created = await createRes.json();

    try {
      await request.post(`${API_URL}/api/routines/${created.id}/run`, { data: {} });
      await request.post(`${API_URL}/api/routines/${created.id}/run`, { data: {} });

      const getRes = await request.get(`${API_URL}/api/routines`);
      const listBody = await getRes.json();
      const updated = listBody.routines.find((r: any) => r.id === created.id);
      expect(Array.isArray(updated.results)).toBeTruthy();
      expect(updated.results.length).toBe(2);
      for (const entry of updated.results) {
        expect(entry.ran_at).toBeTruthy();
        expect(entry.summary).toBeTruthy();
      }
    } finally {
      await request.delete(`${API_URL}/api/routines/${created.id}`);
    }
  });

  test("T9: Delete routine removes it", async ({ request }) => {
    const routine = makeTestRoutine();
    const createRes = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(createRes.ok()).toBeTruthy();
    const created = await createRes.json();

    const delRes = await request.delete(`${API_URL}/api/routines/${created.id}`);
    expect(delRes.ok()).toBeTruthy();

    const listRes = await request.get(`${API_URL}/api/routines`);
    const listBody = await listRes.json();
    const found = listBody.routines.find((r: any) => r.id === created.id);
    expect(found).toBeFalsy();
  });

  test("T10: Routine with very long prompt (2000 chars)", async ({ request }) => {
    const routine = {
      ...makeTestRoutine(),
      prompt: "A".repeat(2000),
    };
    const res = await request.post(`${API_URL}/api/routines`, { data: routine });
    expect(res.ok()).toBeTruthy();
    const created = await res.json();
    expect(created.prompt.length).toBe(2000);
    await request.delete(`${API_URL}/api/routines/${created.id}`);
  });

  test("T11: Health check", async ({ request }) => {
    const res = await request.get(`${API_URL}/api/health`);
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    expect(body.status).toBe("ok");
    expect(typeof body.searxng).toBe("boolean");
  });

  test("T12: CORS headers on routine endpoints", async ({ request }) => {
    const res = await request.fetch(`${API_URL}/api/routines`, {
      method: "OPTIONS",
      headers: {
        Origin: "http://localhost:3000",
        "Access-Control-Request-Method": "POST",
      },
    });
    const headers = res.headers();
    expect(
      headers["access-control-allow-origin"] || headers["Access-Control-Allow-Origin"]
    ).toBeTruthy();
    expect(
      headers["access-control-allow-methods"] || headers["Access-Control-Allow-Methods"]
    ).toBeTruthy();
  });
});
