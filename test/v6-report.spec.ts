import { test, expect, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";

test.use({ offline: true, serviceWorkers: "block" });
const url = pathToFileURL("output/v6.html").href;
const tab = (page: Page, name: string) => page.getByRole("tab", { name, exact: true });

async function layout(page: Page) {
  for (const width of [320, 390, 768, 1360]) {
    await page.setViewportSize({ width, height: 810 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
}

test("offline recount has keyboard tabs, labels, no external requests or console output", async ({ page }) => {
  const unexpected: string[] = [];
  page.on("request", r => { if (r.url().split("#")[0] !== url) unexpected.push("extra request"); });
  page.on("console", () => unexpected.push("console message"));
  page.on("pageerror", () => unexpected.push("script failure"));
  await page.goto(url);
  const first = tab(page, "Historical");
  await expect(first).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#history")).toContainText("B26");
  await expect(page.locator("#history")).toContainText("8 wrong links avoided");
  await expect(page.locator("#history")).toContainText("2 new wrong links");
  await expect(page.locator("#history")).toContainText("18/30");
  await expect(page.locator("#history")).toContainText("7/16");
  await layout(page);
  await first.focus();
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, "Synthetic")).toBeFocused();
  await expect(page.locator("#synthetic")).toBeVisible();
  await layout(page);
  await page.keyboard.press("End");
  await expect(tab(page, "Supervised")).toBeFocused();
  await expect(page.locator("#supervised")).toContainText("not_run");
  await layout(page);
  await page.keyboard.press("Home");
  await expect(first).toBeFocused();
  await expect(page.locator("#synthetic")).toBeHidden();
  expect(await page.context().cookies()).toEqual([]);
  expect(unexpected).toEqual([]);
  expect(await page.content()).not.toMatch(/PRIVATE_CANARY|[a-f0-9]{32}/);
});

test("named examples keep scopes, time bands, controls, missingness and harms visible", async ({ page }) => {
  await page.goto(url + "#synthetic");
  const scenario = page.getByLabel("Scenario", { exact: true });
  const scope = page.getByLabel("Replay", { exact: true });
  const outcome = page.locator("#interpretation");
  await expect(scenario).toHaveValue("android/complete");
  await expect(outcome).toContainText("simulation_only");
  await expect(page.locator("#pair-table tbody tr")).toHaveCount(10);
  await expect(page.locator("#sim-positions tbody tr")).toHaveCount(48);
  await expect(page.locator("#case-table tbody tr")).toHaveCount(15);
  await scope.selectOption("fold_A_withheld");
  await expect(page.locator("#case-table tbody tr")).toHaveCount(1);
  await expect(page.locator("#case-table")).toContainText("FS4");
  await expect(page.locator("#case-table")).toContainText("B10-H");
  await scope.selectOption("unbanded");
  await expect(page.locator("#case-table tbody tr")).toHaveCount(0);
  await expect(page.locator("#replay")).toContainText("No queries");
  await scenario.selectOption("android/hidden-harm");
  await expect(outcome).toContainText("do_not_advance");
  await expect(outcome).toContainText("B26-P");
  await scope.selectOption("remove_own");
  await expect(page.locator("#change-table")).toContainText("B29-P");
  await scenario.selectOption("android/missing-rival");
  await scope.selectOption("full");
  await expect(page.locator("#case-table")).toContainText("missing rival major");
  await expect(outcome).toContainText("inconclusive");
  await scenario.selectOption("android/unstable");
  await expect(outcome).toContainText("B02-P");
  await scenario.selectOption("android/interrupted");
  await expect(page.locator("#sim-positions")).toContainText("continuity lost");
  await scope.selectOption("fold_A_returns");
  const interrupted = page.locator("#case-table tbody tr").filter({ hasText: "B01-P" });
  await expect(interrupted).toContainText("2/5");
  await expect(interrupted).toContainText("fold unavailable (0 readable)");
  await scenario.selectOption("safari-normal/display-drift");
  await expect(scope).toHaveValue("fold_A_returns");
  await expect(page.locator("#replay")).toContainText("No queries");
  await expect(page.locator("#case-table tbody tr")).toHaveCount(0);
  await scope.selectOption("pair_1_chronological");
  await expect(page.locator("#case-table")).toContainText("SN02-P");
  await expect(page.locator("#case-table")).not.toContainText("SN01-P");
  await expect(page.locator("#differences")).toContainText("resolution");
  await expect(page.locator("#case-table")).not.toContainText("FS4");
  await scenario.selectOption("safari-private/all-tied");
  await expect(page.locator("#sim-positions tbody tr")).toHaveCount(18);
  await expect(page.locator("#case-table")).toContainText("tie");
  await layout(page);
});

test("unrun panels preserve the empty withheld filter and every planned row", async ({ page }) => {
  await page.goto(url + "#supervised");
  const positions = page.locator("#planned tbody tr");
  await expect(positions).toHaveCount(48);
  await page.getByLabel("Visit type").selectOption("H");
  await expect(positions).toHaveCount(3);
  await page.getByLabel("Panel", { exact: true }).selectOption("safari-private");
  await expect(positions).toHaveCount(0);
  await expect(page.locator("#supervised")).toContainText("No planned visits");
  await page.getByLabel("Visit type").selectOption("all");
  await expect(positions).toHaveCount(18);
  await expect(positions.last()).toContainText("SP06-P");
  await page.getByLabel("Panel", { exact: true }).selectOption("safari-normal");
  await expect(positions).toHaveCount(18);
  await expect(positions.last()).toContainText("SN06-P");
});

test("blank printable schedules work offline without scripting", async ({ page }) => {
  for (const [panel, pages, visits] of [["android",6,48], ["safari-normal",2,18], ["safari-private",2,18]] as const) {
    await page.goto(pathToFileURL("docs/study/v6/" + panel + ".html").href);
    await expect(page.locator("script")).toHaveCount(0);
    await expect(page.locator("section")).toHaveCount(pages);
    await expect(page.locator("tbody tr")).toHaveCount(visits);
    await layout(page);
    await page.emulateMedia({ media:"print" });
    await expect(page.locator("section").first()).toHaveCSS("break-after","page");
    await page.emulateMedia({ media:"screen" });
  }
});
