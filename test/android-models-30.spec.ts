import { expect, test } from "@playwright/test";
import { pathToFileURL } from "node:url";

const report = pathToFileURL("output/android-models-30.html").href;
test.use({ offline: true, serviceWorkers: "block" });

for (const width of [320, 1350]) {
  test("30-model report keeps all rivals visible at " + width + "px", async ({ page }) => {
    const unexpected: string[] = [];
    page.on("pageerror", e => unexpected.push(e.message));
    page.on("request", request => {
      if (request.url() !== report) unexpected.push(request.url());
    });
    await page.setViewportSize({ width, height: 880 });
    await page.goto(report);

    await expect(page.locator("#matrix button")).toHaveCount(30);
    await expect(page.locator("#matrix .tie")).toHaveCount(12);
    await expect(page.locator("#matrix .related")).toHaveCount(3);
    await expect(page.locator("#inspect")).toContainText("Galaxy A34");
    await page.locator('#matrix button[aria-pressed="true"]').focus();
    await page.keyboard.press("Home");
    await expect(page.locator("#model")).toHaveValue("B05");
    await page.keyboard.press("ArrowRight");
    await expect(page.locator("#model")).toHaveValue("B06");
    await expect(page.locator("#inspect")).toContainText("Vivo V30");
    await page.keyboard.press("ArrowDown");
    await expect(page.locator("#model")).toHaveValue(width === 320 ? "B21" : "B04");

    await page.locator("#model").selectOption("B17");
    await page.locator("#scope").selectOption("Vivo");
    await expect(page.locator("#full")).toHaveText("1 / 2");
    await expect(page.locator("#subset")).toHaveText("2 / 2");
    await expect(page.locator("#inspect")).toContainText("Pixel 7");
    await expect(page.locator("#matrix .related")).toHaveCount(1);
    await page.locator('#matrix button[title^="B24"]').click();
    await expect(page.locator("#inspect")).toContainText("Unique in this panel");
    await expect(page.locator("#matrix .related")).toHaveCount(0);
    await page.locator("#scope").selectOption("Oppo");
    await expect(page.locator("#full")).toHaveText("0 / 2");
    await page.locator("#scope").selectOption("All");
    await expect(page.locator("#full")).toHaveText("18 / 30");
    await expect(page.locator("#subset")).toHaveText("18 / 30");
    await expect(page.locator(".totals")).toContainText("10/435");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);

    await page.emulateMedia({ media: "print" });
    await expect(page.locator("#scope")).toBeHidden();
    await expect(page.locator(".tieTable tbody tr")).toHaveCount(5);
    await expect(page.locator(".signals")).toBeVisible();
    expect(unexpected).toEqual([]);
    expect(await page.context().cookies()).toEqual([]);
    expect(page.url()).toBe(report);
  });
}
