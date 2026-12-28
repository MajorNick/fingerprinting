import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { expect, test as base, type Page } from "@playwright/test";
import { startDiagnostics } from "../ops/diagnostics.mjs";
import { observeReads } from "./observe-reads";

type App = { url: string; codes: string[]; reports: object[] };
const test = base.extend<{ app: App }>({
  app: async ({}, use) => {
    const codes: string[] = [], reports: object[] = [];
    const server = await startDiagnostics({
      onCode: (code: string) => codes.push(code),
      onReport: (result: object) => reports.push(result),
    });
    try {
      await use({ url: server.url, codes, reports });
    } finally {
      await server.stop();
    }
  },
});

async function submit(page: Page, code: string) {
  await page.getByRole("button", { name: "I agree and continue" }).click();
  await page.getByLabel("One-use code").fill(code);
  await page.getByRole("button", { name: "Run check" }).click();
}

test("a narrow screen shows both choices, declining leaves the study idle", async ({ page, app }) => {
  await page.setViewportSize({ width: 320, height: 568 });
  const posts: string[] = [];
  page.on("request", r => { if (r.method() === "POST") posts.push(r.url()); });
  await observeReads(page);
  await page.goto(app.url);
  expect(await page.locator("html").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
  const decline = page.getByRole("button", { name: "Decline" });
  await expect(page.getByRole("button", { name: "I agree and continue" })).toBeInViewport({ ratio: 1 });
  await expect(decline).toBeInViewport({ ratio: 1 });
  await decline.click();
  await expect(page.getByRole("heading", { name: "Check declined" })).toBeVisible();
  expect(posts).toEqual([]);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  expect(await page.context().cookies()).toEqual([]);
  expect(app.codes).toHaveLength(1);
});

test("checks one-use codes before loading readers and compares two separate contexts", async ({ browser, app }) => {
  for (const step of ["invalid", "first", "reuse", "second"]) {
    const next = step === "second";
    const context = await browser.newContext({
      screen: { width: next ? 1440 : 1230, height: 800 },
      viewport: { width: 980, height: 700 },
    });
    try {
      const page = await context.newPage();
      const paths: string[] = [];
      const submissions: string[] = [];
      await observeReads(page);
      page.on("request", request => {
        const url = new URL(request.url());
        paths.push(url.origin === app.url ? url.pathname : "external");
        if (url.pathname === "/finish") submissions.push(request.postData()!);
      });
      await page.goto(app.url);
      expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
      await submit(page, step === "invalid" ? "0".repeat(32) : app.codes[next ? 1 : 0]);
      if (step === "invalid" || step === "reuse") {
        await expect(page.getByRole("alert")).toContainText("Code unavailable");
        expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
        expect(paths).not.toContain("/readings.js");
        expect(submissions).toEqual([]);
        continue;
      }
      await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
      expect(paths).not.toContain("external");
      expect(paths.indexOf("/readings.js")).toBeGreaterThan(paths.indexOf("/start"));
      expect(submissions).toHaveLength(1);
      const body = JSON.parse(submissions[0]);
      expect(Object.keys(body).sort()).toEqual(["permit", "phase", "values"]);
      expect(Object.values(body.values)).toHaveLength(8);
      for (const value of Object.values(body.values)) expect(value).toMatch(/^[a-f0-9]{64}$/);
      expect(submissions[0]).not.toContain(app.codes[next ? 1 : 0]);
      expect(await page.evaluate(() => Reflect.get(window, "reads"))).not.toContain("drawing");
      expect(await context.cookies()).toEqual([]);
      expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
      expect(app.codes).toHaveLength(2);
    } finally {
      await context.close();
    }
  }
  expect(app.reports).toHaveLength(1);
  expect(app.reports[0]).toMatchObject({
    phases: ["complete", "complete"],
    comparisons: { resolution: { result: "different" }, depth: { result: "same" } },
  });
  expect(JSON.stringify(app.reports)).not.toMatch(/[a-f0-9]{32}/);
});

test("operator withdrawal cancels subsequent use of the pair", async ({ page, app }) => {
  await page.goto(app.url);
  await submit(page, app.codes[0]);
  await page.getByRole("button", { name: "Withdraw pair" }).click();
  await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
  expect(app.reports).toEqual([]);
  const next = await fetch(app.url + "/start", {
    method: "POST", headers: { Origin: app.url, "Content-Type": "application/json" },
    body: JSON.stringify({ code: app.codes[1], consent: "components-v2" }),
  }).catch(() => null);
  expect(next?.ok ?? false).toBe(false);
});

test("the loopback page sends no study state and only accepts bounded same-origin submissions", async ({ app }) => {
  const page = await fetch(app.url);
  expect(page.headers.get("Cache-Control")).toContain("no-store");
  expect(page.headers.get("Content-Security-Policy")).toContain("frame-ancestors 'none'");
  expect(await page.text()).not.toContain(app.codes[0]);
  expect((await fetch(app.url + "/report")).status).toBe(404);
  const body = JSON.stringify({ code: app.codes[0], consent: "components-v2" });
  for (const [origin, data, status] of [
    ["https://unrelated.invalid", body, 403],
    [app.url, "{", 400],
    [app.url, "a".repeat(8192), 413],
    [app.url, '{"code":"wrong",' + body.slice(1), 400],
  ] as const) {
    const response = await fetch(app.url + "/start", {
      method: "POST", headers: { Origin: origin, "Content-Type": "application/json" }, body: data,
    });
    expect(response.status).toBe(status);
    expect(await response.text()).not.toContain(app.codes[0]);
  }
  const send = () => fetch(app.url + "/start", {
    method: "POST", headers: { Origin: app.url, "Content-Type": "application/json" }, body,
  });
  const responses = await Promise.all([send(), send()]);
  expect(responses.map(r => r.status).sort()).toEqual([200, 403]);
});

test("the project launcher runs a disposable pair and stops after the second check", async ({ browser }) => {
  const child = spawn("./start-study", ["--diagnostics"], { stdio: ["ignore", "pipe", "pipe"] });
  const exit = once(child, "exit");
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  try {
    expect((await lines.next()).value).toContain("Local component check");
    await lines.next();
    const first = (await lines.next()).value?.split(" ").pop() ?? "";
    const url = (await lines.next()).value?.split(" ").pop() ?? "";
    for (const step of [1, 2]) {
      const context = await browser.newContext();
      try {
        const page = await context.newPage();
        await page.goto(url);
        const code = step === 1 ? first : ((await lines.next()).value?.split(" ").pop() ?? "");
        await submit(page, code);
        await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
      } finally {
        await context.close();
      }
    }
    let report = "";
    for (let line = await lines.next(); !line.done; line = await lines.next()) report += line.value;
    expect(report).toContain("resolution");
    expect(report).toContain("same");
    expect(report).not.toMatch(/[0-9a-f]{32}/);
    expect((await exit)[0]).toBe(0);
  } finally {
    if (child.exitCode === null) child.kill("SIGINT");
    await exit;
  }
});

test("a delayed reader module cannot start after cancellation", async ({ page, app }) => {
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let loaded!: () => void;
  const requested = new Promise<void>(resolve => { loaded = resolve; });
  const completions: string[] = [];
  await observeReads(page);
  page.on("request", req => {
    if (req.url().endsWith("/finish")) completions.push(req.url());
  });
  await page.route("**/readings.js", async route => {
    loaded();
    await gate;
    await route.continue();
  });
  await page.goto(app.url);
  try {
    await submit(page, app.codes[0]);
    await requested;
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("heading", { name: "Check cancelled" })).toBeVisible();
  } finally {
    release();
  }
  await page.evaluate(async () => { await import("/readings.js" as string); });
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  expect(completions).toHaveLength(0);
  expect(app.codes).toHaveLength(1);
});

test("a failed module is visibly unpaired and never reported as a setting change", async ({ browser, app }) => {
  for (const step of [0, 1]) {
    const context = await browser.newContext();
    try {
      const page = await context.newPage();
      await observeReads(page);
      if (!step) await page.route("**/readings.js", route => route.abort());
      await page.goto(app.url);
      await submit(page, app.codes[step]);
      await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
      if (!step) expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
    } finally {
      await context.close();
    }
  }
  expect(app.reports[0]).toMatchObject({
    phases: ["module_error", "complete"],
    comparisons: { timezone: { result: "unpaired", first: "error", second: "available" } },
  });
});
