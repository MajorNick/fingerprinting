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
  await expect(outcome).toContainText("reduced-gallery diagnostics");
  await expect(outcome).not.toContainText("correct full-gallery selections");
  await expect(page.locator("#evidence")).not.toContainText("both uniquely correct in the full pool");
  await scenario.selectOption("android/unstable");
  await expect(outcome).toContainText("B02-P");
  await scenario.selectOption("android/interrupted");
  await expect(page.locator("#sim-positions")).toContainText("continuity lost");
  const interruptedVisit=page.locator("#sim-positions tbody tr").filter({hasText:"B05-P"});
  await expect(interruptedVisit.locator("td").nth(0)).toHaveText("Yes");
  await expect(interruptedVisit.locator("td").nth(1)).toHaveText("Unknown");
  await expect(outcome).toContainText("Known attempts");
  await expect(outcome).toContainText("Attempt unknown");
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

test("complete and reduced comparisons stay separate on narrow screens", async ({ page }) => {
  await page.setViewportSize({width:320, height:780});
  await page.goto(url + "#synthetic");
  const scenario = page.getByLabel("Scenario", {exact:true});
  const scope = page.getByLabel("Replay", {exact:true});
  await expect(scenario.locator('option[value="android/reduced-gallery"]')).toHaveCount(1);
  await scenario.selectOption("android/reduced-gallery");
  const card = page.getByRole("article", {name:"C4 comparison coverage", exact:true});
  await expect(card).toContainText("15/15 comparable");
  await expect(card).toContainText("0/15 complete");
  await expect(card).toContainText("15/15 reduced");
  await expect(card).toContainText("Full-set accuracy —");
  await expect(card).toContainText("1 wrong");
  const lost = page.locator("#case-table tbody tr").filter({hasText:"B05-P"});
  await expect(lost).toContainText("wrong → B01 (14 readable)");
  await expect(lost).toContainText("reduced");
  await expect(page.locator("#interpretation")).toContainText("inconclusive");
  await expect(page.locator("#interpretation")).toContainText("reduced-gallery diagnostics");
  await layout(page);
  await scenario.selectOption("android/interrupted");
  await scope.selectOption("chronological");
  await expect(lost).toContainText("0/2");
  await expect(lost).toContainText("time unresolved");
  await scope.selectOption("full");
  await scenario.selectOption("android/complete");
  await expect(card).toContainText("15/15 complete");
  await expect(card).toContainText("Full-set accuracy 20.0%");
});

test("new harms and errors shared by both methods stay beside the decision", async ({ page }) => {
  await page.goto(url + "#synthetic");
  const scenario = page.getByLabel("Scenario", {exact:true});
  const outcome = page.locator("#interpretation");
  await expect(scenario.locator('option[value="android/three-symbol"]')).toHaveCount(1);
  await scenario.selectOption("android/three-symbol");
  await expect(outcome).toContainText("do_not_advance");
  await expect(outcome).toContainText("B26-P");
  await expect(outcome).toContainText("B29-P");
  const errors = outcome.getByRole("table", {name:"Feature checks"});
  const row = (name:string) => errors.locator("tbody tr").filter({hasText:name}).locator("td");
  await expect(row("Remove own start")).toHaveText(["8/15","2","8","0","2/15"]);
  await scenario.selectOption("android/retained-errors");
  await expect(outcome).toContainText("simulation_only");
  await expect(outcome).toContainText("replicate_feature");
  await expect(row("Withheld models")).toHaveText(["3/3","0","0","3","3/3"]);
  await expect(outcome).toContainText("B10-H");
  await page.getByLabel("Replay", {exact:true}).selectOption("withheld");
  const card = page.getByRole("article", {name:"C4M comparison coverage", exact:true});
  await expect(card).toContainText("3/3 complete");
  await expect(card).toContainText("Full-set wrong links 3/3");
  await expect(card).not.toContainText("accuracy");
  await layout(page);
});

test("unrun panels preserve the empty withheld filter and every planned row", async ({ page }) => {
  await page.goto(url + "#supervised");
  const supervised = page.locator("#supervised");
  await expect(supervised.getByText("Unverified marker cleanup requires retirement, even after withdrawal.")).toBeVisible();
  await expect(supervised.getByText("Pause for a shared failure or repeated private restrictions.")).toBeVisible();
  const positions = page.locator("#planned tbody tr");
  await expect(positions).toHaveCount(48);
  await page.getByLabel("Visit type").selectOption("H");
  await expect(positions).toHaveCount(3);
  await page.getByLabel("Panel", { exact: true }).selectOption("safari-private");
  await expect(positions).toHaveCount(0);
  await expect(supervised).toContainText("No planned visits");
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
