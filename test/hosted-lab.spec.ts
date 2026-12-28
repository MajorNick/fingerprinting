import { expect, test, type BrowserContext, type Request } from "@playwright/test";
import { createHash, createHmac } from "node:crypto";
import { build } from "vite";
import { labConfig, v4LabConfig } from "../ops/build-lab.mjs";
import { headers } from "../worker/policy.mjs";
import { observeReads } from "./observe-reads";

test.use({ offline: true, serviceWorkers: "block", viewport: { width: 320, height: 568 } });

async function labAssets(v4 = false) {
  // Build in memory so this test also works in a clean checkout without a hosted lab or dist-lab.
  const config = v4 ? v4LabConfig : labConfig;
  const compiled = await build({ ...config, logLevel: "silent", build: { ...config.build, write: false } });
  if (!("output" in compiled)) throw new Error("Expected a single lab build.");
  return new Map(compiled.output.map(file => [
    file.fileName === "index.html" ? (v4 ? "/v4" : "/") : "/" + file.fileName,
    file.type === "chunk" ? file.code : Buffer.from(file.source),
  ]));
}

const origin = "https://fieldbook.invalid";

const valid = "b".repeat(32);
const receipt = "c".repeat(32);
const operatorCode = "0123456789abcdef".repeat(2) + "d".repeat(32);
const v3Codes = [operatorCode, "b".repeat(32) + "d".repeat(32), "b".repeat(32) + "e".repeat(32)];
const v3Tickets = v3Codes.map(code => createHash("sha256").update("fieldbook:lab-v3:" + code).digest("hex").slice(0, 32));

async function mockLab(context: BrowserContext, gates: { check?: Promise<void>; module?: Promise<void>; receipt?: Promise<void> }, v4 = false) {
  const assets = await labAssets(v4);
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
        const contentType = path === "/" || path === "/v4" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
        return route.fulfill({ headers, contentType, body });
      }
      if (request.method() === "POST" && path === "/v1/check") {
        calls.push("check");
        checks.push(request);
        if (![valid, ...v3Tickets].includes(request.postDataJSON().ticket)) return route.fulfill({ status: 403 });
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

test("V4 accepts only single visits and leaves receipt details closed", async ({page,context}) => {
  const {calls,visits,unexpected} = await mockLab(context,{},true);
  await observeReads(page);
  await page.goto(origin+"/v4");
  await expect(page.locator("#parts,#canvas")).toHaveCount(0);
  for (const width of [320,375,393,440,900,1180]) {
    await page.setViewportSize({width,height:670});
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expect(page.locator("#decline")).toBeInViewport({ratio:1});
  }
  await page.locator("#decline").click();
  expect(calls).toEqual([]);
  await expect(page.locator("#proof")).toBeHidden();
  await page.setViewportSize({ width: 393, height: 659 });
  await page.locator("#restart").click();
  await page.locator("#agree").click();
  await expect(page.locator("#code")).toHaveCSS("-webkit-text-security", "disc");
  await page.locator("#code").fill(operatorCode);
  await page.locator("#submit").click();
  await expect(page.locator("#code:invalid")).toBeVisible();
  await page.locator("#cancel").click();
  await expect(page.locator("#result h2")).toHaveText("Visit cancelled");
  await expect(page.locator("#code")).toHaveValue("");
  expect(calls).toEqual([]);
  expect(await context.cookies()).toEqual([]);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  await page.locator("#restart").click();
  await page.locator("#agree").click();
  await page.locator("#code").fill("a".repeat(32));
  await page.locator("#submit").click();
  await expect(page.locator("#result h2")).toContainText("Code invalid");
  expect(calls).toEqual(["check"]);
  expect(await context.cookies()).toEqual([]);
  expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual([]);
  await page.locator("#restart").click();
  await page.locator("#agree").click();
  await page.locator("#code").fill(valid);
  await page.locator("#submit").click();
  await expect(page.locator("#result h2")).toHaveText("Visit received");
  expect(calls).toEqual(["check","check","module","submit"]);
  expect(visits).toHaveLength(1);
  const posted = visits[0].postDataJSON();
  expect(posted.consent).toEqual({accepted:true,revision:"study-v1",canvas:false});
  expect(posted.observation.groups[4]).toEqual({status:"skipped"});
  expect(posted.observation).not.toHaveProperty("displayParts");
  expect(await page.evaluate(()=>Reflect.get(window,"reads"))).not.toContain("drawing");
  await expect(page.locator("#receipt")).toBeHidden();
  await page.locator("#proof summary").click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  await page.locator("#restart").click();
  await expect(page.locator("#receipt")).toHaveText("");
  await expect(page.locator("#proof")).not.toHaveAttribute("open");
  expect(unexpected).toEqual([]);
});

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
    const parts = page.getByLabel(/Compare display parts/);
    await expect(parts).toBeInViewport({ ratio: 1 });
    await expect(parts).not.toBeChecked();
    await expect(page.getByLabel(/Include a canvas drawing/)).toBeInViewport({ ratio: 1 });
    await agree.tap({ trial: true });
    await parts.check();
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
  await expect(page.getByLabel(/Compare display parts/)).toBeInViewport({ ratio: 1 });
  await expect(drawing).toBeInViewport({ ratio: 1 });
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

test("V3 validates one code, reads the screen once and clears the opt-in after submission", async ({ page, context }) => {
  const { checks, visits, calls, unexpected } = await mockLab(context, {});
  await observeReads(page);
  await page.goto(origin);
  const parts = page.getByLabel(/Compare display parts/);
  const drawing = page.getByLabel(/Include a canvas drawing/);
  const agree = page.locator("#agree");
  const code = page.getByLabel("One-use code");
  const submit = page.locator("#submit");
  await expect(parts).toBeVisible();
  await expect(parts).not.toBeChecked();
  await parts.check();
  await agree.click();
  await expect(page.locator("#format")).toContainText("64");
  for (const invalid of [valid, operatorCode.toUpperCase()]) {
    await code.fill(invalid);
    await submit.click();
    await expect(code).toBeEditable();
    expect(await code.evaluate((el: HTMLInputElement) => el.validity.patternMismatch)).toBe(true);
  }
  expect(calls).toEqual([]);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  await code.fill(operatorCode);
  await submit.click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  expect(calls).toEqual(["check", "module", "submit"]);
  expect(checks[0].postDataJSON()).toEqual({ ticket: v3Tickets[0] });
  const available = { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) };
  expect(visits[0].postDataJSON()).toEqual({
    ticket: v3Tickets[0], consent: { revision: "study-v1", accepted: true, canvas: false, displayParts: true },
    freshness: "fresh", observation: {
      version: 1, groups: [available, available, available, available, { status: "skipped" }],
      displayParts: { resolution: available, depth: available },
    },
  });
  for (const request of [...checks, ...visits]) {
    const wire = JSON.stringify([request.url(), request.headers(), request.postData()]);
    expect(wire).not.toContain(operatorCode.slice(0, 32));
    expect(wire).not.toContain(operatorCode.slice(32));
  }
  const reads: string[] = await page.evaluate(() => Reflect.get(window, "reads"));
  expect(reads.filter(name => ["width", "height", "colorDepth", "drawing"].includes(name)))
    .toEqual(["width", "height", "colorDepth"]);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
  await page.locator("#restart").click();
  await expect(parts).not.toBeChecked();
  await expect(drawing).not.toBeChecked();
  await expect(code).toHaveValue("");
  await agree.click();
  await expect(page.locator("#format")).toContainText("32");
  await code.fill(operatorCode);
  await submit.click();
  expect(await code.evaluate((el: HTMLInputElement) => el.validity.patternMismatch)).toBe(true);
  expect(calls).toEqual(["check", "module", "submit"]);
  expect(unexpected).toEqual([]);
});

test("V3 scopes the normalized screen size to its booking even when the browser blocks color depth", async ({ page, context }) => {
  const { checks, visits, unexpected } = await mockLab(context, {});
  await page.addInitScript(() => {
    Object.defineProperties(screen, {
      width: { value: 800 }, height: { value: 600 },
      colorDepth: { get() { throw new DOMException("", "SecurityError"); } },
    });
  });
  await page.goto(origin);
  for (const [i, code] of v3Codes.entries()) {
    await expect(page.locator("#parts")).toBeVisible();
    await page.locator("#parts").check();
    await page.locator("#agree").click();
    await page.locator("#code").fill(code);
    await page.locator("#submit").click();
    await expect(page.locator("#receipt")).toHaveText(receipt);
    expect(checks[i].postDataJSON()).toEqual({ ticket: v3Tickets[i] });
    const { observation } = visits[i].postDataJSON();
    const token = createHmac("sha256", code.slice(32)).update('["display-v3","resolution",[600,800]]').digest("hex");
    expect(observation.groups[1]).toEqual({ status: "blocked" });
    expect(observation.displayParts).toEqual({
      resolution: { status: "available", token }, depth: { status: "blocked" },
    });
    await page.locator("#restart").click();
  }
  expect(unexpected).toEqual([]);
});

for (const action of ["cancel", "pagehide"] as const) {
  test(`V3 clears pending approval on ${action} without late reads`, async ({ page, context }) => {
    let release!: () => void;
    const check = new Promise<void>(resolve => { release = resolve; });
    const { checks, calls, unexpected } = await mockLab(context, { check });
    await observeReads(page);
    await page.goto(origin);
    const parts = page.locator("#parts");
    await expect(parts).toBeVisible();
    await parts.check();
    await page.locator("#canvas").check();
    await page.locator("#agree").click();
    await page.locator("#code").fill(operatorCode);
    try {
      await page.locator("#submit").click();
      await expect.poll(() => checks.length).toBe(1);
      await expect(page.locator("#code")).toHaveValue("");
      if (action === "cancel") {
        await page.locator("#cancel").click();
        await expect(page.getByRole("heading", { name: "Visit cancelled" })).toBeVisible();
        await page.locator("#restart").click();
      } else {
        await page.evaluate(() => {
          window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
          window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
        });
      }
    } finally {
      release();
    }
    await expect(parts).toBeEnabled();
    await expect(parts).not.toBeChecked();
    await expect(page.locator("#canvas")).not.toBeChecked();
    await expect(page.locator("#code")).toHaveValue("");
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
    expect(await context.cookies()).toEqual([]);
    expect(calls).toEqual(["check"]);
    expect(unexpected).toEqual([]);
  });
}

test("a stalled V3 tag keeps every completed group and the other tag at the same deadline", async ({ page, context }) => {
  const { calls, visits, unexpected } = await mockLab(context, {});
  await page.addInitScript(() => {
    const sign = crypto.subtle.sign.bind(crypto.subtle);
    crypto.subtle.sign = (algorithm, key, bytes) => {
      const [, name] = JSON.parse(new TextDecoder().decode(bytes));
      if (name === "depth") return new Promise<ArrayBuffer>(() => {});
      return sign(algorithm, key, bytes);
    };
  });
  await page.goto(origin);
  await expect(page.locator("#parts")).toBeVisible();
  await page.locator("#parts").check();
  await page.locator("#canvas").check();
  await page.locator("#agree").click();
  await page.locator("#code").fill(operatorCode);
  await page.locator("#submit").click();
  await expect(page.locator("#receipt")).toHaveText(receipt, { timeout: 10000 });
  expect(calls).toEqual(["check", "module", "submit"]);
  const available = { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) };
  expect(visits[0].postDataJSON().observation).toEqual({
    version: 1, groups: Array(5).fill(available),
    displayParts: { resolution: available, depth: { status: "timeout" } },
  });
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
