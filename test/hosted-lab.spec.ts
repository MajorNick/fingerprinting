import { expect, test, type BrowserContext, type Request } from "@playwright/test";
import { build } from "vite";
import { labConfig } from "../ops/build-lab.mjs";
import { headers } from "../worker/policy.mjs";
import { observeReads } from "./observe-reads";

test.use({ offline: true, serviceWorkers: "block", viewport: { width: 320, height: 568 } });

async function labAssets() {
  // Build in memory so this test also works in a clean checkout without a hosted lab or dist-lab.
  const compiled = await build({ ...labConfig, logLevel: "silent", build: { ...labConfig.build, write: false } });
  if (!("output" in compiled)) throw new Error("Expected a single lab build.");
  return new Map(compiled.output.map(file => [
    file.fileName === "index.html" ? "/" : "/" + file.fileName,
    file.type === "chunk" ? file.code : Buffer.from(file.source),
  ]));
}

const origin = "https://fieldbook.invalid";

const valid = "b".repeat(32);
const receipt = "c".repeat(32);

async function mockLab(context: BrowserContext, gates: { check?: Promise<void>; module?: Promise<void>; receipt?: Promise<void> }) {
  const assets = await labAssets();
  const calls: string[] = [];
  const checks: Request[] = [];
  const visits: Request[] = [];
  const measurements: string[] = [];
  const unexpected: string[] = [];
  await context.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin === origin && !url.search) {
      const path = url.pathname;
      const body = assets.get(path);
      if (request.method() === "GET" && body !== undefined) {
        if (path.startsWith("/assets/measure-")) {
          calls.push("module");
          measurements.push(path);
          await gates.module;
        }
        const contentType = path === "/" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
        return route.fulfill({ headers, contentType, body });
      }
      if (request.method() === "POST" && path === "/v1/check") {
        calls.push("check");
        checks.push(request);
        if (request.postDataJSON().ticket !== valid) return route.fulfill({ status: 403 });
        await gates.check;
        return route.fulfill({ status: 204 });
      }
      if (request.method() === "POST" && path === "/v1/visits") {
        calls.push("submit");
        visits.push(request);
        await gates.receipt;
        return route.fulfill({ status: 201, json: { receipt } });
      }
    }
    unexpected.push(request.url());
    return route.abort();
  });

  return { checks, visits, measurements, unexpected, calls };
}

test.describe("phone consent", () => {
  // Reserve room for the browser bars on a 393 × 852 portrait screen.
  test.use({ viewport: { width: 393, height: 659 }, isMobile: true, hasTouch: true });

  test("both choices fit and declining triggers no measurements or submissions", async ({ page, context }) => {
    const { calls, unexpected } = await mockLab(context, {});
    await observeReads(page);
    await page.goto(origin);
    const agree = page.getByRole("button", { name: "I agree and continue" });
    const decline = page.getByRole("button", { name: "Decline" });
    const root = page.locator("html");
    expect(await root.evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
    const introBottom = await page.locator(".intro").evaluate(el => el.getBoundingClientRect().bottom);
    const cardTop = await page.locator(".card").evaluate(el => el.getBoundingClientRect().top);
    expect(cardTop).toBeGreaterThanOrEqual(introBottom);
    await expect(agree).toBeInViewport({ ratio: 1 });
    await expect(decline).toBeInViewport({ ratio: 1 });
    await agree.tap({ trial: true });
    await page.getByLabel(/Include a canvas drawing/).check();
    await decline.tap();
    await expect(page.getByRole("heading", { name: "Visit declined" })).toBeVisible();
    expect(calls).toEqual([]);
    expect(unexpected).toEqual([]);
    expect(await context.cookies()).toEqual([]);
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  });
});

test("lab waits for consent and code approval, then clears the completed visit", async ({ page, context }) => {
  const rejected = "a".repeat(32);
  let approve!: () => void;
  const check = new Promise<void>(resolve => { approve = resolve; });
  const { checks, visits, measurements, unexpected } = await mockLab(context, { check });
  const agree = page.getByRole("button", { name: "I agree and continue" });
  const drawing = page.getByLabel(/Include a canvas drawing/);
  const code = page.getByLabel("One-use code");
  const submit = page.getByRole("button", { name: "Submit visit" });
  const restart = page.getByRole("button", { name: "Start another visit" });
  const idle = async () => {
    expect(measurements).toEqual([]);
    expect(visits).toEqual([]);
    expect(await context.cookies()).toEqual([]);
    expect(unexpected).toEqual([]);
  };

  await page.goto(origin);
  await expect(agree).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("button", { name: "Decline" })).toBeInViewport({ ratio: 1 });
  await expect(drawing).not.toBeChecked();
  await expect(code).toBeHidden();
  await idle();
  await agree.click();
  await code.fill(rejected);
  await idle();
  expect(checks).toHaveLength(0);
  await submit.click();
  await expect(page.locator("#result")).toBeVisible();
  await idle();
  expect(checks.map(check => check.postDataJSON())).toEqual([{ ticket: rejected }]);
  await expect(page.getByRole("alert")).toContainText(/no measurements/i);

  await restart.click();
  await drawing.check();
  await agree.click();
  await code.fill(valid);
  await idle();
  expect(checks).toHaveLength(1);
  try {
    await submit.click();
    await expect.poll(() => checks.length).toBe(2);
    expect(checks[1].postDataJSON()).toEqual({ ticket: valid });
    await idle();
  } finally {
    approve();
  }

  await expect(page.locator("#receipt")).toHaveText(receipt);
  expect(measurements).toHaveLength(1);
  expect(visits).toHaveLength(1);
  expect(visits[0].postDataJSON()).toMatchObject({
    ticket: valid, consent: { accepted: true, canvas: true }, freshness: "fresh",
  });
  expect(await context.cookies()).toEqual([
    expect.objectContaining({ name: "fieldbook_session", value: "1", secure: true, sameSite: "Strict", expires: -1 }),
  ]);
  for (const request of [...checks, ...visits]) {
    expect(await request.headerValue("cookie")).toBeNull();
    expect(request.headers()["origin"]).toBe(origin);
  }

  await restart.click();
  await expect(agree).toBeVisible();
  await expect(agree).toBeEnabled();
  await expect(drawing).not.toBeChecked();
  await expect(code).toBeHidden();
  await expect(code).toHaveValue("");
  await expect(page.locator("#receipt")).toHaveText("");
  expect(unexpected).toEqual([]);
});

test("a code check longer than three seconds leaves the collection deadline intact", async ({ page, context }) => {
  let approve!: () => void;
  const check = new Promise<void>(resolve => { approve = resolve; });
  const { checks, visits, measurements, unexpected, calls } = await mockLab(context, { check });
  await page.goto(origin);
  await page.getByLabel(/Include a canvas drawing/).check();
  await page.getByRole("button", { name: "I agree and continue" }).click();
  await page.getByLabel("One-use code").fill(valid);
  try {
    await page.getByRole("button", { name: "Submit visit" }).click();
    await expect.poll(() => checks.length).toBe(1);
    // Hold the check past the real three-second collection window before approving it.
    await page.evaluate(() => new Promise<void>(resolve => setTimeout(resolve, 3100)));
    expect(measurements).toHaveLength(0);
    expect(visits).toHaveLength(0);
    expect(await context.cookies()).toEqual([]);
  } finally {
    approve();
  }
  await expect(page.locator("#receipt")).toHaveText(receipt);
  expect(calls).toEqual(["check", "module", "submit"]);
  expect(visits[0].postDataJSON()).toMatchObject({
    ticket: valid, consent: { accepted: true, canvas: true }, freshness: "fresh",
    observation: { version: 1, groups: Array(5).fill({ status: "available" }) },
  });
  expect(unexpected).toEqual([]);
});

test("a slow module yields one timeout report and no late reads even after the receipt", async ({ page, context }) => {
  let release!: () => void;
  // Keep the request open while the visible page uses its actual collection deadline.
  const delivery = new Promise<void>(resolve => { release = resolve; });
  const { visits, measurements, unexpected, calls } = await mockLab(context, { module: delivery });
  await page.addInitScript(() => {
    const original = Object.getOwnPropertyDescriptor(Navigator.prototype, "platform")!;
    const state = { reads: 0 };
    Object.assign(window, { measurementTest: state });
    Object.defineProperty(Navigator.prototype, "platform", {
      ...original, get() { state.reads += 1; return original.get!.call(this); },
    });
  });
  await page.goto(origin);
  await page.getByLabel(/Include a canvas drawing/).check();
  await page.getByRole("button", { name: "I agree and continue" }).click();
  await page.getByLabel("One-use code").fill(valid);
  const moduleDone = page.waitForEvent("requestfinished",
    request => new URL(request.url()).pathname.startsWith("/assets/measure-"));
  try {
    await page.getByRole("button", { name: "Submit visit" }).click();
    await expect(page.locator("#receipt")).toHaveText(receipt, { timeout: 10000 });
    expect(calls).toEqual(["check", "module", "submit"]);
    expect(visits.map(r => r.postDataJSON())).toEqual([expect.objectContaining({
      observation: { version: 1, groups: Array(5).fill({ status: "timeout" }) },
    })]);
  } finally {
    release();
  }
  await moduleDone;
  // Await evaluation of the same ES module and its microtasks.
  expect(measurements).toHaveLength(1);
  expect(unexpected).toEqual([]);
  const [modulePath] = measurements;
  const reads = await page.evaluate(async path => {
    await import(path);
    await new Promise(requestAnimationFrame);
    return Reflect.get(window, "measurementTest").reads;
  }, modulePath);
  expect(reads).toBe(0);
  expect(visits).toHaveLength(1);
});

for (const [name, statuses] of [
  ["display", ["available", "timeout", "available", "available", "timeout"]],
  ["canvas", ["available", "available", "available", "available", "timeout"]],
] as const) {
  test(`a stalled ${name} digest keeps the other completed groups in one visit`, async ({ page, context }) => {
    const { checks, visits, calls, unexpected } = await mockLab(context, {});
    await page.addInitScript(heldGroup => {
      const digest = crypto.subtle.digest.bind(crypto.subtle);
      crypto.subtle.digest = (algorithm, bytes) => {
        const [group] = JSON.parse(new TextDecoder().decode(bytes));
        if (group === heldGroup) return new Promise<ArrayBuffer>(() => {});
        return digest(algorithm, bytes);
      };
    }, name);
    await page.goto(origin);
    await page.getByLabel(/Include a canvas drawing/).check();
    await page.getByRole("button", { name: "I agree and continue" }).click();
    await page.getByLabel("One-use code").fill(valid);
    expect(calls).toEqual([]);
    await page.getByRole("button", { name: "Submit visit" }).click();
    await expect(page.locator("#receipt")).toHaveText(receipt, { timeout: 10000 });
    expect(checks).toHaveLength(1);
    expect(visits).toHaveLength(1);
    expect(calls).toEqual(["check", "module", "submit"]);
    expect(unexpected).toEqual([]);
    expect(visits[0].postDataJSON().observation.groups).toEqual(statuses.map(status =>
      status === "available" ? { status, token: expect.stringMatching(/^[a-f0-9]{64}$/) } : { status },
    ));
  });
}

test("a delayed receipt preserves the completed readings without a second submission", async ({ page, context }) => {
  let confirm!: () => void;
  const response = new Promise<void>(resolve => { confirm = resolve; });
  const { visits, unexpected, calls } = await mockLab(context, { receipt: response });
  await page.goto(origin);
  await page.getByLabel(/Include a canvas drawing/).check();
  await page.getByRole("button", { name: "I agree and continue" }).click();
  const code = page.getByLabel("One-use code");
  const submit = page.getByRole("button", { name: "Submit visit" });
  await code.fill(valid);
  try {
    await submit.click();
    await expect.poll(() => visits.length).toBe(1);
    // Hold the response past the collection budget, after the visit has already arrived.
    await page.evaluate(() => new Promise<void>(resolve => setTimeout(resolve, 3100)));
    await expect(page.locator("#receipt")).toBeHidden();
    await expect(submit).toBeVisible();
    await expect(submit).toBeDisabled();
    await expect(code).toHaveValue("");
    await expect(code).toBeDisabled();
    expect(visits[0].postDataJSON()).toMatchObject({
      observation: { version: 1, groups: Array(5).fill({ status: "available" }) },
    });
  } finally {
    confirm();
  }
  await expect(page.locator("#receipt")).toBeVisible();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  expect(calls).toEqual(["check", "module", "submit"]);
  expect(unexpected).toEqual([]);
});
