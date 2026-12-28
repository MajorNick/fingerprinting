import { spawn } from "node:child_process";
import { channel } from "node:diagnostics_channel";
import { once } from "node:events";
import type { IncomingMessage } from "node:http";
import { createInterface } from "node:readline";
import { expect, test as base, type APIResponse, type Page } from "@playwright/test";
import { startDisplayCheck } from "../ops/display-check.mjs";
import { startDiagnostics } from "../ops/diagnostics.mjs";
import { observeReads } from "./observe-reads";

type App = { url: string; codes: string[]; reports: object[]; stop: () => void };
const test = base.extend<{ app: App }>({
  app: async ({}, use) => {
    const codes: string[] = [], reports: object[] = [];
    const { url, stop } = await startDisplayCheck({
      onCode: code => codes.push(code), onReport: report => reports.push(report),
    });
    try {
      await use({ url, codes, reports, stop });
    } finally {
      stop();
    }
  },
});

async function instrument(page: Page) {
  await observeReads(page);
  await page.addInitScript(() => {
    for (const [obj, method] of [[Intl.DateTimeFormat.prototype, "resolvedOptions"],
      [SubtleCrypto.prototype, "digest"]] as const) {
      const original = Reflect.get(obj, method);
      Reflect.set(obj, method, new Proxy(original, {
        apply(fn, self, args) {
          Reflect.get(window, "reads").push(method);
          return Reflect.apply(fn, self, args);
        },
      }));
    }
  });
}

async function submit(page: Page, code: string) {
  await page.getByRole("button", { name: "I agree and continue" }).click();
  const input = page.getByLabel("One-use code");
  await expect(input).toBeFocused();
  await input.fill(code);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  await page.getByRole("button", { name: "Run check" }).click();
}

for (const [name, start] of [["display", startDisplayCheck], ["V2 diagnostic", startDiagnostics]] as const) {
  test(`${name} POSTs identify only the approved origin even from a page with a path and query`, async ({ page }) => {
    const codes: string[] = [];
    const app = await start({ onCode: code => codes.push(code), onReport: () => {} });
    // Inspect the actual incoming headers. The browser can omit headers for an aborted watch.
    const requests = channel("http.server.request.start");
    const posts: { path?: string; origin?: string; referer?: string }[] = [];
    function capture(event: unknown) {
      const { request } = event as { request: IncomingMessage };
      const { host, origin, referer } = request.headers;
      if (host === new URL(app.url).host && request.method === "POST") posts.push({ path: request.url, origin, referer });
    }
    requests.subscribe(capture);
    try {
      await instrument(page);
      await page.goto(app.url);
      await page.evaluate(() => history.replaceState(null, "", "/review?fixture=path"));
      await submit(page, codes[0]);
      await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
      await page.getByRole("button", { name: "Withdraw pair" }).click();
      await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
      for (const { origin, referer } of posts) {
        expect({ origin, referer }).toEqual({ origin: app.url, referer: app.url + "/" });
      }
      expect(new Set(posts.map(p => p.path))).toEqual(new Set(["/start", "/active", "/watch", "/finish", "/withdraw"]));
    } finally {
      requests.unsubscribe(capture);
      app.stop();
    }
  });
}

test("the display launcher compares rotated screens from fresh contexts only in the terminal", async ({ browser }) => {
  const child = spawn(process.execPath, ["ops/display-check.mjs"], { stdio: ["ignore", "pipe", "pipe"] });
  const exit = once(child, "exit");
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  const line = async () => (await lines.next()).value ?? "";
  try {
    expect(await line()).toContain("Display check");
    await line();
    const first = (await line()).split(" ").pop()!;
    const url = (await line()).split(" ").pop()!;
    expect(url).toMatch(/^http:\/\/127\.0\.0\.1:\d+$/);
    for (const second of [false, true]) {
      const dimensions = second ? { width: 844, height: 390 } : { width: 390, height: 844 };
      const context = await browser.newContext({ screen: dimensions, viewport: dimensions });
      try {
        const page = await context.newPage();
        await instrument(page);
        if (second) await page.addInitScript(() => {
          const depth = Object.getOwnPropertyDescriptor(Screen.prototype, "colorDepth")!.get!;
          Object.defineProperty(Screen.prototype, "colorDepth", {
            get() { depth.call(this); throw new DOMException("", "SecurityError"); },
          });
        });
        const paths: string[] = [];
        const bodies: object[] = [];
        page.on("request", req => {
          const path = new URL(req.url());
          paths.push(path.origin === url && !path.search ? path.pathname : "unexpected");
          if (path.pathname === "/finish") bodies.push(req.postDataJSON());
        });
        await page.goto(url);
        const code = second ? (await line()).split(" ").pop()! : first;
        if (second) expect(code).not.toBe(first);
        await submit(page, code);
        await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
        expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual(["width", "height", "colorDepth"]);
        expect(paths.filter(p => !["/", "/main.js", "/visit.css", "/local.css", "/watch"].includes(p)))
          .toEqual(["/start", "/readings.js", "/active", "/finish"]);
        expect(bodies).toEqual([{
          permit: expect.stringMatching(/^[a-f0-9]{32}$/), phase: "complete",
          values: { resolution: expect.stringMatching(/^[a-f0-9]{64}$/),
            depth: second ? "blocked" : expect.stringMatching(/^[a-f0-9]{64}$/) },
        }]);
        expect(await context.cookies()).toEqual([]);
        expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
      } finally {
        await context.close();
      }
    }
    let report = "";
    for (let row = await lines.next(); !row.done; row = await lines.next()) report += row.value + "\n";
    expect(report).toMatch(/resolution.*available.*available.*same/);
    expect(report).toMatch(/depth.*available.*blocked.*unpaired/);
    expect(report).not.toMatch(/[0-9a-f]{32}|platform|vendor|processors|timezone|language|touch|canvas/);
    expect((await exit)[0]).toBe(0);
  } finally {
    if (child.exitCode === null) child.kill("SIGINT");
    await exit;
  }
});

for (const viewport of [{ width: 320, height: 568 }, { width: 568, height: 320 },
  { width: 844, height: 390 }, { width: 1280, height: 720 }]) {
  test(`both choices fit at ${viewport.width}px and declining leaves display settings untouched`, async ({ page, app }) => {
    await page.setViewportSize(viewport);
    const posts: string[] = [], errors: string[] = [];
    page.on("request", r => { if (r.method() === "POST") posts.push(r.url()); });
    page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
    await instrument(page);
    await page.goto(app.url);
    const agree = page.getByRole("button", { name: "I agree and continue" });
    const decline = page.getByRole("button", { name: "Decline" });
    await expect(agree).toBeInViewport({ ratio: 1 });
    await expect(decline).toBeInViewport({ ratio: 1 });
    await expect(page.getByLabel("One-use code")).toBeHidden();
    expect(await page.locator("html").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
    await page.keyboard.press("Tab");
    await expect(agree).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(decline).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("heading", { name: "Check declined" })).toBeFocused();
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
    expect(posts).toEqual([]);
    expect(errors).toEqual([]);
    expect(app.codes).toHaveLength(1);
    expect(app.reports).toEqual([]);
  });
}

test("neither an invalid code nor a withdrawn authorization permits reads", async ({ page, app }) => {
  await instrument(page);
  const paths: string[] = [];
  page.on("request", req => { paths.push(new URL(req.url()).pathname); });
  await page.goto(app.url);
  await submit(page, "0".repeat(32));
  await expect(page.getByRole("alert")).toContainText("Code unavailable");
  expect(paths).not.toContain("/readings.js");
  await page.reload();
  await page.route("**/active", route => route.fulfill({ status: 403 }));
  await submit(page, app.codes[0]);
  await expect(page.getByRole("alert")).toContainText("Check interrupted");
  expect(paths).not.toContain("/finish");
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  expect(app.codes).toHaveLength(1);
});

test("a repeated Cancel cannot abort a pending withdrawal or pretend it was confirmed", async ({ page, app }) => {
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await instrument(page);
  await page.route("**/active", async route => { await gate; await route.abort(); });
  await page.route("**/withdraw", async route => { await gate; await route.fulfill({ status: 503 }); });
  try {
    await page.goto(app.url);
    const active = page.waitForRequest(app.url + "/active");
    await submit(page, app.codes[0]);
    await active;
    const cancel = page.getByRole("button", { name: "Cancel" });
    const withdrawing = page.waitForRequest(app.url + "/withdraw");
    await cancel.click();
    await withdrawing;
    await cancel.evaluate(button => (button as HTMLButtonElement).click());
    await expect(page.getByRole("heading", { name: "Check cancelled" })).toHaveCount(0);
    await expect(cancel).toBeDisabled();
    release();
    await expect(page.getByRole("alert")).toContainText("Withdrawal unconfirmed");
    await page.unroute("**/withdraw");
    await page.getByRole("button", { name: "Withdraw pair" }).click();
    await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
    expect(app.reports).toEqual([]);
  } finally {
    release();
  }
});

for (const stop of ["cancel", "page exit", "withdrawal", "expiry"]) {
  test(`a delayed display module cannot read or submit after ${stop}`, async ({ page, browser, app }) => {
    const first = stop === "withdrawal" ? await browser.newPage() : null;
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    let fetched!: () => void;
    const ready = new Promise<void>(resolve => { fetched = resolve; });
    try {
      if (first) {
        await instrument(first);
        await first.goto(app.url);
        await submit(first, app.codes[0]);
        await expect(first.getByRole("button", { name: "Withdraw pair" })).toBeVisible();
      }
      if (stop === "expiry") await page.clock.install({ time: Date.now() - 95 * 60_000 });
      await instrument(page);
      const finishes: string[] = [];
      page.on("request", req => { if (req.url().endsWith("/finish")) finishes.push(req.url()); });
      // WebKit can fetch the test's second import after the listener has already stopped.
      let reader: Promise<APIResponse> | undefined;
      await page.route("**/readings.js", async route => {
        const response = await (reader ??= route.fetch());
        fetched();
        await gate;
        await route.fulfill({ response });
      });
      await page.goto(app.url);
      await submit(page, app.codes.at(-1)!);
      await ready;
      if (first) {
        await first.getByRole("button", { name: "Withdraw pair" }).click();
        await expect(first.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
        await expect(page.getByRole("heading", { name: "Pair ended" })).toBeVisible();
      } else if (stop === "expiry") {
        await page.clock.fastForward(1_800_000);
      } else if (stop === "page exit") {
        await page.evaluate(() => {
          window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
          window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
        });
        await expect(page.getByRole("button", { name: "I agree and continue" })).toBeVisible();
      } else {
        await page.getByRole("button", { name: "Cancel" }).click();
        await expect(page.getByRole("heading", { name: "Check cancelled" })).toBeVisible();
      }
      release();
      await page.evaluate(async () => { await import("/readings.js" as string); });
      if (stop === "expiry") await expect(page.getByRole("alert")).toBeVisible();
      expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
      expect(finishes).toEqual([]);
      expect(app.reports).toEqual([]);
      if (stop === "cancel" || first) expect((await fetch(app.url).catch(() => null))?.ok ?? false).toBe(false);
    } finally {
      release();
      await first?.close();
    }
  });
}

for (const offset of [2, 95, -95]) {
  test(`a ${offset} minute phone clock offset preserves a real withdrawal at minute 28`, async ({ page, app }) => {
    await page.clock.install({ time: Date.now() + offset * 60_000 });
    await instrument(page);
    await page.goto(app.url);
    await submit(page, app.codes[0]);
    const withdraw = page.getByRole("button", { name: "Withdraw pair" });
    await expect(withdraw).toBeVisible();
    await page.clock.fastForward(28 * 60_000 + 800);
    await expect(page.getByRole("heading", { name: "Check received" })).toBeVisible();
    await withdraw.click();
    await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
    expect(app.reports).toEqual([]);
  });
}

test("a delayed grant consumes the pair budget before any reader can run", async ({ page, app }) => {
  await page.clock.install({ time: Date.now() - 95 * 60_000 });
  await instrument(page);
  const paths: string[] = [];
  page.on("request", req => { paths.push(new URL(req.url()).pathname); });
  await page.route("**/start", async route => {
    const response = await route.fetch();
    await page.clock.fastForward(2000);
    await route.fulfill({ response, json: { ...await response.json(), remainingMs: 1000 } });
  });
  await page.goto(app.url);
  await submit(page, app.codes[0]);
  await expect(page.getByRole("alert")).toContainText(/operator/i);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  expect(paths).not.toContain("/readings.js");
  expect(paths).not.toContain("/finish");
  await page.getByRole("button", { name: "Withdraw pair" }).click();
  await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
});

test("a lost waiting watch keeps withdrawal available until the server acknowledges it", async ({ page, app }) => {
  await instrument(page);
  let active = true;
  await page.route("**/watch", route => {
    if (!active) return route.abort();
    active = false;
    return route.continue();
  });
  await page.goto(app.url);
  await submit(page, app.codes[0]);
  await expect(page.getByRole("alert")).toContainText(/operator/i);
  await page.getByRole("button", { name: "Withdraw pair" }).click();
  await expect(page.getByRole("heading", { name: "Pair withdrawn" })).toBeVisible();
});

for (const end of ["delayed confirmation", "completion"]) {
  test(`the first tab clears withdrawal access only after ${end}`, async ({ page, browser, app }) => {
    if (end === "delayed confirmation") await page.clock.install({ time: Date.now() - 95 * 60_000 });
    await instrument(page);
    await page.goto(app.url);
    await submit(page, app.codes[0]);
    const withdraw = page.getByRole("button", { name: "Withdraw pair" });
    await expect(withdraw).toBeVisible();
    if (end === "delayed confirmation") {
      // Only the phone has reached its read cutoff. The real server's watch remains pending.
      await page.clock.fastForward(1_800_000);
      await expect(page.getByRole("alert")).toContainText(/operator/i);
      await expect(withdraw).toBeEnabled();
      await expect(page.getByRole("heading", { name: "Pair ended" })).toHaveCount(0);
      app.stop();
    } else {
      const other = await browser.newPage();
      try {
        await instrument(other);
        await other.goto(app.url);
        await submit(other, app.codes[1]);
        await expect(other.getByRole("heading", { name: "Check received" })).toBeVisible();
      } finally {
        await other.close();
      }
    }
    await expect(page.getByRole("heading", { name: "Pair ended" })).toBeVisible();
    await expect(withdraw).toBeHidden();
    expect(app.reports).toHaveLength(end === "completion" ? 1 : 0);
  });
}
