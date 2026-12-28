import { test, expect } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const url = pathToFileURL(resolve("output/v2-agreement.html")).href;

test("offline filters keep the control fixed and leave unsupported address cells unmeasured", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", request => { if (request.url() !== url) requests.push(request.url()); });
  await page.goto(url);
  const summary = page.getByRole("region", { name: "Agreement" });
  await expect(summary).toContainText("29 / 40");
  await expect(summary).toContainText("72.5%");
  await page.getByLabel("Drawing").check();
  await expect(summary).toContainText("21 / 40");
  await expect(summary).toContainText("8 lost");
  await page.getByLabel("Drawing").uncheck();
  await page.getByLabel("Display").uncheck();
  await expect(summary).toContainText("36 / 40");
  await expect(summary).toContainText("7 gained");
  await expect(page.getByLabel("Region")).toBeDisabled();
  await page.getByRole("button", { name: "Reset" }).click();
  await expect(summary).toContainText("29 / 40");
  await expect(page.getByLabel("Region")).toBeEnabled();
  await page.getByLabel("Observed address").selectOption("diff");
  await expect(summary).toContainText("3 / 3");
  await expect(page.getByRole("row", { name: /iOS Safari/ })).toContainText("Unmeasured");
  await page.getByLabel("Second return").check();
  await expect(summary).toContainText("5 / 5");
  await expect(page.getByRole("row", { name: /Desktop Firefox/ })).toContainText("1 / 1");
  await page.getByLabel("Observed address").selectOption({ label: "Same IP address" });
  await expect(summary).toContainText("26 / 35");
  await page.getByLabel("First return").check();
  await expect(summary).toContainText("26 / 37");
  expect(requests).toEqual([]);
});

test("the mobile report fits and retains labels for both starting modes", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto(url);
  await expect(page.getByRole("columnheader", { name: /Normal/ })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: /Private/ })).toBeVisible();
  expect(await page.locator("html").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
});
