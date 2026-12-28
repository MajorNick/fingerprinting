import { test, expect } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const url = pathToFileURL(resolve("output/v2-mobile.html")).href;

for (const width of [360, 1280]) {
  test(`V2 mobile results keep the two return orders and start modes separate at ${width}px`, async ({ page }) => {
    const external: string[] = [];
    page.on("request", request => {
      if (request.url() !== url) external.push(request.url());
    });
    await page.setViewportSize({ width, height: 850 });
    await page.goto(url);
    const rows = page.locator("#grid tbody tr");
    await expect(rows).toHaveCount(8);
    await expect(rows.first()).toContainText("iPhone 16");
    await expect(rows.first()).toContainText("305 s");
    await expect(rows.first().getByText("Changed", { exact: true })).toHaveCount(2);
    const summary = page.getByRole("status");
    await expect(summary).toContainText("7 of 8");
    await expect(summary).toContainText("6 of 8");
    await expect(rows.filter({ hasText: "M07" })).toContainText("Marker present");
    await page.getByRole("checkbox", { name: "Fresh starts only" }).check();
    await expect(rows.filter({ hasText: "M07" })).toHaveCount(0);
    await expect(summary).toContainText("6 of 7");
    await expect(summary).toContainText("5 of 7");
    await expect(rows.first()).toContainText("iPhone 16");
    await page.getByRole("checkbox", { name: "Fresh starts only" }).uncheck();
    await expect(rows).toHaveCount(8);
    await page.getByRole("button", { name: "Second return" }).click();
    await expect(rows.first()).toContainText("367 s");
    await page.getByRole("combobox", { name: "Start mode" }).selectOption("private");
    await expect(rows).toHaveCount(4);
    await expect(rows.first()).toContainText("Pixel 9");
    await expect(rows.first()).toContainText("389 s");
    await expect(rows.first().getByText("Same", { exact: true })).toHaveCount(5);
    await page.getByRole("combobox", { name: "Browser" }).selectOption("Safari");
    await expect(rows).toHaveCount(2);
    await page.getByRole("button", { name: "First return" }).click();
    await expect(rows).toHaveCount(2);
    await expect(rows.first()).toContainText("iPhone 14 Pro");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(rows).toHaveCount(8);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    expect(external).toEqual([]);
  });
}
