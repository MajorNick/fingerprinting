import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { expect, test as base, type Page } from "@playwright/test";
import { startDisplayCheck } from "../ops/display-check.mjs";
import { observeReads } from "./observe-reads";

type App = { url: string; codes: string[]; reports: object[] };
const test = base.extend<{ app: App }>({
  app: async ({}, use) => {
    const codes: string[] = [], reports: object[] = [];
    const { url, stop } = await startDisplayCheck({
      onCode: code => codes.push(code), onReport: report => reports.push(report),
    });
    try {
      await use({ url, codes, reports });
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
      await instrument(page);
      const finishes: string[] = [];
      page.on("request", req => { if (req.url().endsWith("/finish")) finishes.push(req.url()); });
      await page.route("**/readings.js", async route => {
        const response = await route.fetch();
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
        await page.clock.setFixedTime(Date.now() + 1_800_000);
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

for (const end of ["expiry", "completion"]) {
  test(`the first tab clears withdrawal access on ${end}`, async ({ page, browser, app }) => {
    if (end === "expiry") await page.clock.install();
    await instrument(page);
    await page.goto(app.url);
    await submit(page, app.codes[0]);
    const withdraw = page.getByRole("button", { name: "Withdraw pair" });
    await expect(withdraw).toBeVisible();
    if (end === "expiry") await page.clock.fastForward(1_800_000);
    else {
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
    expect(app.reports).toHaveLength(end === "expiry" ? 0 : 1);
  });
}
