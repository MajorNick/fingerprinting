import { expect, test, type Request } from "@playwright/test";
import { build } from "vite";
import { labConfig } from "../ops/build-lab.mjs";
import { headers } from "../worker/policy.mjs";

test.use({ offline: true, serviceWorkers: "block", viewport: { width: 320, height: 568 } });

test("lab waits for consent and code approval, then clears the completed visit", async ({ page, context }) => {
  // Build in memory so this test also works in a clean checkout without a hosted lab or dist-lab.
  const compiled = await build({ ...labConfig, logLevel: "silent", build: { ...labConfig.build, write: false } });
  if (!("output" in compiled)) throw new Error("Expected a single lab build.");
  const assets = new Map(compiled.output.map(file => [
    file.fileName === "index.html" ? "/" : "/" + file.fileName,
    file.type === "chunk" ? file.code : Buffer.from(file.source),
  ]));
  const origin = "https://fieldbook.invalid";
  const rejected = "a".repeat(32);
  const valid = "b".repeat(32);
  const receipt = "c".repeat(32);
  const checks: Request[] = [];
  const visits: Request[] = [];
  const measurements: string[] = [];
  const unexpected: string[] = [];
  let approve!: () => void;
  const pending = new Promise<void>(resolve => { approve = resolve; });

  await context.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin === origin && !url.search) {
      const path = url.pathname;
      const body = assets.get(path);
      if (request.method() === "GET" && body !== undefined) {
        if (path.startsWith("/assets/measure-")) measurements.push(path);
        const contentType = path === "/" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
        return route.fulfill({ headers, contentType, body });
      }
      if (request.method() === "POST" && path === "/v1/check") {
        checks.push(request);
        if (request.postDataJSON().ticket !== valid) return route.fulfill({ status: 403 });
        await pending;
        return route.fulfill({ status: 204 });
      }
      if (request.method() === "POST" && path === "/v1/visits") {
        visits.push(request);
        return route.fulfill({ status: 201, json: { receipt } });
      }
    }
    unexpected.push(request.url());
    return route.abort();
  });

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
