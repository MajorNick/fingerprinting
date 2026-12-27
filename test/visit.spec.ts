import { expect, test as base, type Page, type Request } from "@playwright/test";

const ticket = "0123456789abcdef".repeat(2);
const receipt = "fedcba9876543210".repeat(2);

// Intercept only the future intake. Load the built participant app over HTTP.
const test = base.extend<{ traffic: Request[] }>({
  traffic: [async ({ page, baseURL }, use) => {
    const requests: Request[] = [];
    page.on("request", request => requests.push(request));
    await page.route("**/*", route => new URL(route.request().url()).origin === baseURL
      ? route.continue() : route.abort());
    await page.route("**/v1/visits", route => route.fulfill({ status: 201, json: { receipt } }));
    await use(requests);
    for (const request of requests) {
      expect(new URL(request.url()).origin).toBe(baseURL);
      expect(request.url()).not.toContain(ticket);
      expect(request.url()).not.toContain("?");
    }
  }, { auto: true }],
});

async function observeReads(page: Page) {
  await page.addInitScript(() => {
    const reads: string[] = [];
    Object.assign(window, { reads });
    for (const [obj, fields] of [
      [Navigator.prototype, ["platform", "vendor", "maxTouchPoints", "hardwareConcurrency", "languages"]],
      [Screen.prototype, ["width", "height", "colorDepth"]],
      [Document.prototype, ["cookie"]],
    ] as const) {
      for (const field of fields) {
        const descriptor = Object.getOwnPropertyDescriptor(obj, field)!;
        Object.defineProperty(obj, field, {
          ...descriptor, get() { reads.push(field); return descriptor.get!.call(this); },
        });
      }
    }
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = new Proxy(getContext, {
      apply(fn, self, args) { reads.push("drawing"); return Reflect.apply(fn, self, args); },
    });
  });
}

async function expectIdle(page: Page, traffic: Request[]) {
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
  expect(await page.context().cookies()).toEqual([]);
  expect((await page.context().storageState({ indexedDB: true })).origins).toEqual([]);
  expect(await page.evaluate(() => sessionStorage.length)).toBe(0);
  expect(traffic.filter(r => r.method() !== "GET" || r.url().includes("/measure-"))).toEqual([]);
}

async function agree(page: Page) {
  await page.getByRole("button", { name: "I agree and continue" }).click();
  const code = page.getByLabel("One-use code");
  await expect(code).toHaveAttribute("autocomplete", "off");
  await code.fill(ticket);
}

async function submit(page: Page) {
  await agree(page);
  await page.getByRole("button", { name: "Submit visit" }).click();
}

test("declineHasNoEffects", async ({ page, traffic }) => {
  await observeReads(page);
  await page.goto("/");
  await expect(page.getByLabel(/Include a canvas drawing/)).not.toBeChecked();
  await expect(page.getByLabel("One-use code")).toBeHidden();
  await expectIdle(page, traffic);
  await page.getByLabel(/Include a canvas drawing/).check();
  await page.getByRole("button", { name: "Decline" }).click();
  await expect(page.getByRole("heading", { name: /declined/i })).toBeVisible();
  await expectIdle(page, traffic);
});

test("cancelling code entry leaves no code or side effects", async ({ page, traffic }) => {
  await observeReads(page);
  await page.goto("/");
  await agree(page);
  await expectIdle(page, traffic);
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByLabel("One-use code")).toHaveValue("");
  await expect(page.getByRole("heading", { name: /cancelled/i })).toBeVisible();
  await expectIdle(page, traffic);
});

test("onlyApprovedGroupsLeavePage", async ({ page, traffic }) => {
  await observeReads(page);
  await page.goto("/");
  await submit(page);
  await expect(page.locator("#receipt")).toHaveText(receipt);
  await expect(page.getByLabel("One-use code")).toHaveValue("");
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).not.toContain("drawing");
  const posts = traffic.filter(r => r.method() !== "GET");
  expect(posts).toHaveLength(1);
  expect(posts[0].method()).toBe("POST");
  expect(new URL(posts[0].url()).pathname).toBe("/v1/visits");
  expect(posts[0].headers()["content-type"]).toBe("application/json");
  expect(await posts[0].headerValue("cookie")).toBeNull();
  const origin = new URL(page.url()).origin;
  expect(await posts[0].headerValue("referer")).toBe(origin + "/");
  expect(await posts[0].headerValue("origin")).toBe(origin);
  const available = { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) };
  expect(posts[0].postDataJSON()).toEqual({
    ticket, consent: { revision: "study-v1", accepted: true, canvas: false },
    freshness: "fresh",
    observation: { version: 1, groups: [available, available, available, available, { status: "skipped" }] },
  });
  expect(await page.context().cookies()).toEqual([
    expect.objectContaining({ value: "1", expires: -1, sameSite: "Strict" }),
  ]);
});

test("canvas needs separate agreement and a prior session marker is reported", async ({ page, traffic }) => {
  await observeReads(page);
  await page.goto("/");
  await submit(page);
  await expect(page.locator("#receipt")).toHaveText(receipt);
  await page.reload();
  await page.getByLabel(/Include a canvas drawing/).check();
  await agree(page);
  await page.getByLabel("One-use code").fill("2".repeat(32));
  await page.getByRole("button", { name: "Submit visit" }).click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  const submitted = traffic.filter(r => r.method() === "POST")[1].postDataJSON();
  expect(submitted.freshness).toBe("present");
  expect(submitted.consent.canvas).toBe(true);
  expect(submitted.observation.groups[4]).toEqual({
    status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/),
  });
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).toContain("drawing");
});

test("blocked collection does not leak details or retry on intake failure", async ({ page, traffic }) => {
  const messages: string[] = [];
  page.on("console", msg => messages.push(msg.text()));
  page.on("pageerror", err => messages.push(err.message));
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "platform", {
      get() { throw new DOMException("sensitive value", "NotAllowedError"); },
    });
  });
  await page.route("**/v1/visits", route => route.fulfill({ status: 403, json: { error: ticket } }));
  await page.goto("/");
  await submit(page);
  await expect(page.getByRole("alert")).toContainText(/operator/i);
  await expect(page.getByLabel("One-use code")).toHaveValue("");
  const posts = traffic.filter(r => r.method() === "POST");
  expect(posts).toHaveLength(1);
  expect(posts[0].postDataJSON().observation.groups[0]).toEqual({ status: "blocked" });
  expect(posts[0].postData()).not.toContain("sensitive value");
  const exposed = [await page.locator("body").innerText(), ...messages].join("\n");
  expect(exposed).not.toContain(ticket);
  expect(exposed).not.toContain("sensitive value");
});

test("cancelling while collection is pending stops submission", async ({ page, traffic }) => {
  await page.addInitScript(() => {
    crypto.subtle.digest = () => new Promise(() => {});
  });
  await page.goto("/");
  await submit(page);
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("heading", { name: /cancelled/i })).toBeVisible();
  await expect(page.getByLabel("One-use code")).toHaveValue("");
  expect(traffic.filter(r => r.method() === "POST")).toEqual([]);
});

test("a phone can complete the whole visit without horizontal scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const fits = async () => expect(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.goto("/");
  await fits();
  await expect(page.getByRole("contentinfo")).toBeInViewport({ ratio: 0.75 });
  await agree(page);
  await fits();
  await page.getByRole("button", { name: "Submit visit" }).click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  await fits();
});

test("a blocked measurement script records no evidence", async ({ page, traffic }) => {
  await page.route("**/measure-*.js", route => route.abort());
  await page.goto("/");
  await submit(page);
  await expect(page.locator("#receipt")).toHaveText(receipt);
  const posts = traffic.filter(r => r.method() === "POST");
  expect(posts).toHaveLength(1);
  expect(posts[0].postDataJSON().observation.groups).toEqual([
    { status: "error" }, { status: "error" }, { status: "error" },
    { status: "error" }, { status: "skipped" },
  ]);
});

test("a restored checkbox cannot widen the choice after consent", async ({ page, traffic }) => {
  await observeReads(page);
  await page.goto("/");
  await agree(page);
  await page.locator("#canvas").evaluate((input: HTMLInputElement) => { input.checked = true; });
  await page.getByRole("button", { name: "Submit visit" }).click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  const submitted = traffic.find(request => request.method() === "POST")!.postDataJSON();
  expect(submitted.consent.canvas).toBe(false);
  expect(await page.evaluate(() => Reflect.get(window, "reads"))).not.toContain("drawing");
});
