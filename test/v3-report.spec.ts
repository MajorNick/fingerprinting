import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const url = pathToFileURL(resolve("output/v3.html")).href;

test("the evidence view keeps bookings, filters, repeat checks and missing IP changes distinct", async ({ page }) => {
  const external: string[] = [];
  const errors: string[] = [];
  page.on("request", request => { if (request.url() !== url) external.push(request.url()); });
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(url);
  const agreement = page.getByRole("region", { name: "Group agreement" });
  await expect(agreement).toContainText("1 / 16");
  await expect(agreement).toContainText("9 / 16");
  await expect(agreement).toContainText("16 / 16");
  await expect(page.getByRole("row", { name: /Normal to private/ })).toContainText("7 / 8");
  await expect(page.getByRole("row", { name: /Private to fresh private/ })).toContainText("0 / 8");
  await page.getByLabel("Starting mode").selectOption("normal");
  await expect(agreement).toContainText("0 / 8");
  await expect(agreement).toContainText("1 / 8");
  await expect(agreement).toContainText("8 / 8");
  await expect(page.getByRole("row", { name: /Private to fresh private/ })).toHaveCount(0);
  await page.getByLabel("Starting mode").selectOption("private");
  await expect(agreement).toContainText("1 / 8");
  await expect(page.getByRole("row", { name: /Normal to private/ })).toHaveCount(0);
  await page.getByLabel("Starting mode").selectOption("all");
  await page.getByLabel("Safari sample").selectOption("earlier-macOS");
  await expect(agreement).toContainText("0 / 8");
  await expect(agreement).toContainText("4 / 8");
  await page.getByLabel("Safari sample").selectOption("v2-iOS");
  await expect(agreement).toContainText("2 / 4");
  await expect(agreement).toContainText("3 / 4");
  await page.getByLabel("Fresh starts only").check();
  await expect(agreement).toContainText("1 / 3");
  await expect(agreement).toContainText("2 / 3");
  await expect(agreement).toContainText("3 / 3");
  await page.getByLabel("Repeat return").check();
  await expect(page.getByRole("status")).toContainText("Repeat");
  await expect(agreement).toContainText("1 / 3");
  await page.getByLabel("Observed address").selectOption("diff");
  await expect(agreement).toContainText("Unmeasured");
  await expect(agreement).not.toContainText("0 / 0");
  await expect(page.getByRole("status")).toContainText("No returns");
  await page.getByLabel("Observed address").selectOption("unverified");
  await expect(agreement).toContainText("Unmeasured");
  await page.getByRole("button", { name: "Reset filters" }).click();
  await expect(page.getByLabel("First return")).toBeChecked();
  await expect(page.getByLabel("Starting mode")).toHaveValue("all");
  await expect(page.getByLabel("Fresh starts only")).not.toBeChecked();
  await expect(agreement).toContainText("1 / 16");
  expect(external).toEqual([]);
  expect(errors).toEqual([]);
});

test("synthetic tests show ties, lost distinctions and false links separately", async ({ page }) => {
  await page.goto(url);
  const panel = page.getByRole("region", { name: "Simulated comparisons" });
  const pick = page.getByLabel("Simulated scenario");
  const core = panel.getByRole("row", { name: /Two-state.*Three groups/i });
  await expect(panel).toContainText("Synthetic");
  await expect(pick).toHaveValue("display_only");
  await expect(core.getByLabel("Ties")).toHaveText("2");
  await expect(panel).toContainText("2 correct links lost");
  await pick.selectOption("private_changes");
  await expect(panel).toContainText("1 correct link gained");
  await expect(core.getByLabel("Correct")).toHaveText("2 / 2");
  await expect(panel.getByRole("row", { name: /Two-state.*Four groups/i }).getByLabel("Correct"))
    .toHaveText("1 / 2");
  await pick.selectOption("new_display_only");
  await expect(panel).toContainText("1 false link added");
  await expect(core.getByLabel("False links")).toHaveText("1 / 1");
  await expect(core.getByLabel("Correct")).toHaveText("—");
  await expect(panel.getByRole("row", { name: /Exact.*Four groups/i }).getByLabel("False links"))
    .toHaveText("0 / 1");
  await pick.selectOption("drawing_only");
  await expect(panel.getByRole("row", { name: /Exact.*Five groups/i }).getByLabel("Correct"))
    .toHaveText("2 / 2");
  await pick.selectOption("identical");
  await expect(core.getByLabel("Ties")).toHaveText("2");
  await pick.selectOption("never_enrolled");
  await expect(core.getByLabel("False links")).toHaveText("1 / 1");
  await pick.selectOption("evaluation");
  await expect(panel).toContainText("10 enrollments");
  await expect(panel).toContainText("5 unseen");
  await expect(panel).toContainText("2 correct links gained");
  await expect(panel).toContainText("1 correct link lost");
  await expect(panel.locator("tbody tr")).toHaveCount(8);
  await page.getByRole("link", { name: "How to verify a change" }).click();
  await expect(page.locator("#network ol")).toBeVisible();
  await expect(page.getByRole("region", { name: "Group agreement" })).toContainText("9 / 16");
});

for (const width of [320, 390, 820, 1440]) {
  test(`offline V3 remains keyboard-usable and fits at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 760 });
    await page.goto(url);
    await page.getByLabel("First return").focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByLabel("Repeat return")).toBeChecked();
    await expect(page.getByRole("heading", { name: "Safari private returns" })).toBeVisible();
    await page.getByLabel("Simulated scenario").selectOption("new_display_only");
    await expect(page.getByRole("columnheader", { name: "False links" })).toBeVisible();
    await expect(page.getByText("Recognition off", { exact: true })).toBeVisible();
    const headersFit = await page.locator(".results thead th").evaluateAll(cells =>
      cells.every(cell => cell.scrollWidth <= cell.clientWidth + 1 && cell.clientHeight < 61));
    expect(headersFit).toBe(true);
    expect(await page.locator("html").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
    await page.getByLabel("Observed address").selectOption("diff");
    expect(await page.locator("html").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
  });
}
