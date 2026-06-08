import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });

await page.goto("http://localhost:3000", { waitUntil: "networkidle" });
await page.waitForSelector("input[type='text']", { timeout: 15000 });
await page.locator("button", { hasText: /Routines/i }).click();
await page.waitForTimeout(2000);

await page.locator('input[placeholder="Name"]').fill("Debug Routine");
await page.locator('textarea[placeholder="Prompt/Instructions"]').fill("Debug prompt");
await page.locator("main select").selectOption("Every 1 hour");

const before = await (await fetch("http://localhost:8000/api/routines")).json();
console.log("Before:", before.routines.length);
console.log("Button:", await page.getByText("Create Routine").textContent());

await page.getByText("Create Routine").click();
await page.waitForTimeout(2000);

const after = await (await fetch("http://localhost:8000/api/routines")).json();
console.log("After:", after.routines.length);
const match = after.routines.find(r => r.name === "Debug Routine");
console.log("Found:", match ? match.id : "NOT FOUND");

// Check console errors
page.on("pageerror", err => console.log("PAGE ERROR:", err.message));
page.on("console", msg => { if (msg.type() === "error") console.log("CONSOLE ERROR:", msg.text()); });

await browser.close();
