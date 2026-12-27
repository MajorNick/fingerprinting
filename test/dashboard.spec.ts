import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { expect, test as base, type Page } from "@playwright/test";

const test = base.extend<{ study: { operator: string; participant: string } }>({
  study: async ({ context }, use) => {
    // Playwright's webServer builds the participant assets before these tests.
    const child = spawn("python3", ["-m", "ops.dashboard"], { stdio: ["ignore", "pipe", "pipe"] });
    const exited = once(child, "exit");
    const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
    try {
      const operator = (await lines.next()).value?.split(" ")[1] ?? "";
      const participant = (await lines.next()).value?.split(" ")[1] ?? "";
      for (const origin of [operator, participant]) {
        expect(origin).toMatch(/^http:\/\/127\.0\.0\.1:\d+$/);
      }
      const unexpected: string[] = [];
      await context.route("**/*", route => {
        const url = new URL(route.request().url());
        if ([operator, participant].includes(url.origin) && !url.search && !url.hash) {
          return route.continue();
        }
        unexpected.push("unexpected request");
        return route.abort();
      });
      await use({ operator, participant });
      expect(unexpected).toEqual([]);
    } finally {
      child.kill("SIGTERM");
      expect((await exited)[0]).toBe(0);
    }
  },
});

const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name });
const code = (page: Page) => page.getByLabel("One-use code");
const receipt = (page: Page) => page.getByLabel("Participant receipt");
const heading = (page: Page, name: RegExp) => page.getByRole("heading", { name });

async function reveal(page: Page) {
  await button(page, "Reveal code").click();
  await expect(code(page)).toHaveText(/^[0-9a-f]{32}$/);
  return (await code(page).textContent())!;
}

async function submit(page: Page, participant: string) {
  const ticket = await reveal(page);
  const link = page.getByRole("link", { name: "Open participant page" });
  await expect(link).toHaveAttribute("href", participant);
  const opened = page.context().waitForEvent("page");
  await link.click();
  const volunteer = await opened;
  await volunteer.waitForURL(participant + "/");
  expect(await volunteer.evaluate(() => [document.referrer, window.opener])).toEqual(["", null]);
  await button(volunteer, "I agree and continue").click();
  await code(volunteer).fill(ticket);
  await button(volunteer, "Submit visit").click();
  await expect(volunteer.getByLabel("Visit receipt")).toHaveText(/^[0-9a-f]{32}$/);
  const copy = await volunteer.getByLabel("Visit receipt").textContent();
  await volunteer.close();
  await button(page, "Sync visits").click();
  await expect(receipt(page)).toHaveText(copy!);
  expect(await page.content().then(html => html.includes(ticket))).toBe(false);
  return copy!;
}

async function completeReview(page: Page, checks: number) {
  const boxes = page.getByRole("checkbox");
  await expect(boxes).toHaveCount(checks);
  for (const box of await boxes.all()) {
    await expect(box).not.toBeChecked();
    await expect(button(page, "Save checklist")).toBeDisabled();
    await box.check();
  }
  await button(page, "Save checklist").click();
}

test("reconcile real consent, review independent checks and remove an entire slot", async ({ page, study }) => {
  await page.goto(study.operator);
  await expect(heading(page, /P01.*iOS Safari/)).toBeVisible();
  await expect(button(page, "Reveal code")).toBeInViewport();
  await expect(page.getByLabel("Pending visits")).toHaveText("140");
  await expect(page.getByText(/this computer/)).toBeVisible();
  const copy = await submit(page, study.participant);
  await expect(page.getByLabel("Visits to review")).toHaveText("1");
  await expect(page.getByRole("checkbox", { name: /full receipt/ })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /physical device/ })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /installation and profile/ })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /normal mode/ })).toBeVisible();
  await completeReview(page, 4);
  await expect(page.getByLabel("Checked visits")).toHaveText("1");
  await expect(heading(page, /Checklist complete/)).toBeVisible();
  await button(page, /Return 1/).click();
  await expect(page.getByText(/network.*unverified/i).first()).toBeVisible();
  await page.getByText("Record an exception", { exact: true }).click();
  await page.getByLabel("Reason").selectOption("interrupted");
  await button(page, "Save exception").click();
  await expect(heading(page, /Unverified/)).toBeVisible();
  await button(page, "All counts").click();
  await expect(page.getByRole("dialog").getByText("2", { exact: true })).toBeVisible();
  await button(page, "Close summary").click();
  await button(page, "Withdraw slot").click();
  await button(page, "Cancel").click();
  await expect(page.getByLabel("Checked visits")).toHaveText("1");
  await button(page, "Withdraw slot").click();
  await button(page, "Confirm withdrawal").click();
  await expect(heading(page, /Slot withdrawn/)).toBeVisible();
  await expect(page.getByLabel("Checked visits")).toHaveText("0");
  await expect(page.getByLabel("Pending visits")).toHaveText("137");
  await page.reload();
  await expect(page.getByLabel("Pending visits")).toHaveText("137");
  expect((await page.content()).includes(copy)).toBe(false);
  await button(page, /P01.*iOS Safari/).click();
  await expect(button(page, "Reveal code")).toHaveCount(0);
  await expect(button(page, "Withdraw slot")).toHaveCount(0);
});

test("a return received before anchor review keeps its receipt until the anchor is resolved", async ({ page, study }) => {
  await page.goto(study.operator);
  const anchor = await submit(page, study.participant);
  await button(page, /Return 1/).click();
  const followup = await submit(page, study.participant);
  await expect(page.getByLabel("Visits to review")).toHaveText("2");
  await expect(button(page, "Save checklist")).toHaveCount(0);
  await button(page, "Review anchor first").click();
  await expect(receipt(page)).toHaveText(anchor);
  await completeReview(page, 4);
  await expect(page.getByLabel("Visits to review")).toHaveText("1");
  await button(page, /Return 1/).click();
  await expect(receipt(page)).toHaveText(followup);
  await expect(page.getByRole("checkbox", { name: /private.*closed/ })).toBeVisible();
  await completeReview(page, 5);
  await expect(heading(page, /Deviation/)).toBeVisible();
  await expect(page.getByLabel("Checked visits")).toHaveText("1");
  await expect(page.getByLabel("Visits to review")).toHaveText("0");
});

test("reload and Back clear codes and do not change the study", async ({ page, study }) => {
  await page.goto(study.operator);
  const ticket = await reveal(page);
  await page.reload();
  await expect(button(page, "Reveal code")).toBeVisible();
  expect((await page.content()).includes(ticket)).toBe(false);
  expect((await reveal(page)) === ticket).toBe(true);
  await page.goto(study.participant);
  await page.goBack();
  await expect(button(page, "Reveal code")).toBeVisible();
  await expect(page.getByLabel("Pending visits")).toHaveText("140");
  expect((await page.content()).includes(ticket)).toBe(false);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie]))
    .toEqual([0, 0, ""]);
});

test("a phone offers reload after the initial state fails and resumes the same rehearsal", async ({ page, study }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route(study.operator + "/api/state", route => route.abort(), { times: 1 });
  await page.goto(study.operator);
  const alert = page.getByRole("alert");
  await expect(alert).toBeInViewport();
  await expect(alert).toContainText(/reload/i);
  await page.reload();
  await expect(button(page, "Reveal code")).toBeInViewport();
  await expect(page.getByLabel("Pending visits")).toHaveText("140");
  await page.route(study.operator + "/api/sync", route => route.abort(), { times: 1 });
  await button(page, "Sync visits").click();
  await expect(alert).toContainText(/sync visits/i);
  await button(page, "Sync visits").click();
  await expect(page.getByText(/visits synced/i)).toBeVisible();
});

test("narrow roster filters, unseen checks and withdrawal stay usable by keyboard", async ({ page, study }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(study.operator);
  await expect(button(page, "Reveal code")).toBeInViewport();
  await button(page, "Device roster").click();
  await page.getByRole("searchbox").fill("P09");
  await button(page, "Filters").click();
  await page.getByRole("combobox", { name: "Browser" }).selectOption({ label: "iOS Safari" });
  await page.getByRole("combobox", { name: "Role" }).selectOption("unseen");
  await page.getByRole("combobox", { name: "Progress" }).selectOption("pending");
  await expect(button(page, /P01.*iOS Safari/)).toHaveCount(0);
  await button(page, /P09.*iOS Safari/).press("Enter");
  await expect(heading(page, /P09.*iOS Safari/)).toBeVisible();
  await expect(button(page, /Return 1/)).toHaveCount(0);
  await submit(page, study.participant);
  await expect(page.getByRole("checkbox", { name: /all.*pools/ })).toBeVisible();
  await completeReview(page, 6);
  await expect(heading(page, /Checklist complete/)).toBeVisible();
  await button(page, "Withdraw slot").press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("find a completed visit by its full receipt and forget the search on withdrawal", async ({ page, study }) => {
  await page.goto(study.operator);
  const copy = await submit(page, study.participant);
  await completeReview(page, 4);
  await expect(heading(page, /Checklist complete/)).toBeVisible();
  const search = page.getByRole("searchbox");
  await button(page, /P02.*iOS Safari/).click();
  await search.fill(copy);
  await expect(button(page, /P01.*iOS Safari/)).toBeVisible();
  await expect(button(page, /P02.*iOS Safari/)).toHaveCount(0);
  await page.reload();
  await expect(search).toHaveValue("");
  await search.fill(copy);
  await button(page, /P01.*iOS Safari/).click();
  await expect(heading(page, /Checklist complete/)).toBeVisible();
  await expect(receipt(page)).toHaveText(copy);
  await button(page, "Withdraw slot").click();
  await button(page, "Confirm withdrawal").click();
  await expect(heading(page, /Slot withdrawn/)).toBeVisible();
  await expect(search).toHaveValue("");
  expect((await page.content()).includes(copy)).toBe(false);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length, history.state]))
    .toEqual([0, 0, null]);
  expect(page.url()).toBe(study.operator + "/");
});

test("offer a manual copy without requiring clipboard access", async ({ page, study }) => {
  await page.addInitScript(() => Object.defineProperty(navigator, "clipboard", { value: undefined }));
  await page.goto(study.operator);
  const ticket = await reveal(page);
  await button(page, "Copy code").click();
  await expect(page.getByText(/copy the selected code/i)).toBeVisible();
  expect((await page.evaluate(() => getSelection()?.toString())) === ticket).toBe(true);
  await button(page, "Hide code").click();
  expect((await page.content()).includes(ticket)).toBe(false);
});

test("a stale console cannot silently close a newly received attempt", async ({ page, study }) => {
  await page.goto(study.operator);
  const stale = await page.context().newPage();
  await stale.goto(study.operator);
  await stale.getByText("Record an exception", { exact: true }).click();
  await stale.getByRole("combobox", { name: "Reason" }).selectOption("interrupted");
  const copy = await submit(page, study.participant);
  await button(stale, "Save exception").click();
  await expect(stale.getByRole("alert")).toBeVisible();
  await button(stale, "Sync visits").click();
  await expect(receipt(stale)).toHaveText(copy);
  await expect(button(stale, "Save checklist")).toBeDisabled();
});

test("missing identity proof cannot undo a prior marker deviation", async ({ page, study }) => {
  await page.goto(study.operator);
  await submit(page, study.participant);
  await completeReview(page, 4);
  await expect(heading(page, /Checklist complete/)).toBeVisible();
  await button(page, /Return 1/).click();
  // Keep the same test context open so the participant actually sees the prior marker.
  const followup = await submit(page, study.participant);
  await expect(page.getByText(/Previous marker found/)).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /physical device/ })).not.toBeChecked();
  await expect(button(page, "Save checklist")).toBeDisabled();
  await page.getByText("Record an exception", { exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Reason" })).toHaveCount(0);
  await button(page, "Save deviation").click();
  await expect(heading(page, /Deviation/)).toBeVisible();
  await expect(page.getByText(/previous session marker was present/i)).toBeVisible();
  await expect(receipt(page)).toHaveText(followup);
  await expect(page.getByText(/I verified the assigned physical device/)).toHaveCount(0);
  await expect(page.getByLabel("Checked visits")).toHaveText("1");
  await expect(page.getByLabel("Visits to review")).toHaveText("0");
});
