import { createHash, randomBytes } from "node:crypto";
import { expect, test } from "@playwright/test";
import { startParticipant } from "../worker/rehearsal.mjs";

test("participant assets submit once to local D1 with no reads of the time zone before submitting", async ({page}) => {
  const app = await startParticipant({studyKey: randomBytes(32).toString("hex")});
  try {
    const code = randomBytes(16).toString("hex");
    const digest = createHash("sha256").update(code).digest("hex");
    const now = Math.floor(Date.now() / 1000);
    await app.db.prepare("INSERT INTO tickets VALUES (?, ?, ?)").bind(digest, now - 30, now + 120).run();
    const traffic: string[] = [];
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      traffic.push(url.origin);
      return url.origin === app.url ? route.continue() : route.abort();
    });
    await page.addInitScript(() => {
      const proto = Intl.DateTimeFormat.prototype;
      const reads: number[] = [];
      Object.assign(window, { reads });
      proto.resolvedOptions = new Proxy(proto.resolvedOptions, {
        apply(fn, self, args) { reads.push(1); return Reflect.apply(fn, self, args); },
      });
    });
    await page.goto(app.url);
    await page.getByRole("button", { name: "I agree and continue" }).click();
    await page.getByLabel("One-use code").fill(code);
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([]);
    await page.getByRole("button", { name: "Submit visit" }).click();
    await expect(page.locator("#receipt")).toHaveText(/^[0-9a-f]{32}$/);
    expect(await page.evaluate(() => Reflect.get(window, "reads"))).toEqual([1]);
    const receipt = await page.locator("#receipt").textContent();
    expect(await app.db.prepare("SELECT * FROM redemptions").first()).toEqual({ digest, receipt });
    expect(await app.db.prepare("SELECT address_tag,operator_tag,freshness FROM quality").first())
      .toEqual({ address_tag: null, operator_tag: null, freshness: "fresh" });
    expect(new Set(traffic)).toEqual(new Set([app.url]));
  } finally {
    await app.close();
  }
});
