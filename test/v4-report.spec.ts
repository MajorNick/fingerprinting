import { test, expect } from "@playwright/test"
import { execFileSync } from "node:child_process"
import { pathToFileURL } from "node:url"

test.use({ offline: true, serviceWorkers: "block" })

test("real Safari release checks keep blocked bookings separate from measured returns", async ({ page }) => {
  const external: string[] = []
  page.on("request", request => { if (!request.url().startsWith("file:")) external.push(request.url()) })
  await page.goto(pathToFileURL("output/v4-safari.html").href)
  const planned = page.locator("section").filter({ hasText: "Planned bookings" })
  const extra = page.locator("section").filter({ hasText: "Additional bookings" })
  await expect(planned.locator("article")).toHaveCount(4)
  await expect(planned.locator("article").filter({ hasText: "Private browsing unavailable" })).toHaveCount(2)
  await expect(planned.locator("time")).toHaveCount(4)
  await expect(extra.locator("article")).toHaveCount(2)
  await expect(page.locator("footer")).toContainText("Recognition off")
  for (const width of [320, 393, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 740 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  await page.locator("summary").focus()
  await page.keyboard.press("Space")
  await expect(page.locator("details")).not.toHaveAttribute("open")
  await page.keyboard.press("Enter")
  await expect(page.locator("details")).toContainText("false links remain unmeasured")
  expect(external).toEqual([])
})

test("V4 distinguishes collisions, unknowns and false links offline", async ({ page }) => {
  const requests: string[] = []
  page.on("request", r => { if (!r.url().startsWith("file:")) requests.push(r.url()) })
  await page.goto(pathToFileURL("output/v4.html").href)
  await expect(page.locator("#source")).toHaveText(/Synthetic rehearsal/)
  await expect(page.locator("#ceiling")).toHaveText("50%")
  await page.locator("#normal").focus()
  await page.keyboard.press("Space")
  await expect(page.locator("#ceiling")).toHaveText("25%")
  await expect(page.locator("#ambiguous")).toHaveText("3")
  await page.locator("#private").click()
  await expect(page.locator("#ceiling")).toHaveText("75%")
  await expect(page.locator("#all")).toHaveAttribute("aria-pressed", "false")
  await page.locator("#show-outcomes").click()
  await expect(page.locator("#cases tr")).toHaveCount(5)
  await expect(page.locator("#false-links")).toHaveText("1 / 4")
  await expect(page.locator("#details")).toContainText("Tie")
  await page.locator("#show-sheet").click()
  await expect(page.locator("#visits tr")).toHaveCount(28)
  await page.locator("#trio").selectOption("T3")
  await expect(page.locator("#visits tr")).toHaveCount(7)
  await page.locator("#stage").selectOption("first")
  await expect(page.locator("#visits tr")).toHaveCount(2)
  await expect(page.locator("#visits")).toContainText("Cellular")
  await page.locator("#clear").click()
  await expect(page.locator("#visits tr")).toHaveCount(28)
  for (const width of [320, 390, 820, 1280]) {
    await page.setViewportSize({ width, height: 830 })
    for (const tab of ["sheet", "outcomes", "enrollment"]) {
      await page.locator("#show-" + tab).click()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
  }
  expect(requests).toEqual([])
})

test("printing includes all blank visits and restores the coordinator's filters", async ({page}) => {
  await page.goto(pathToFileURL("output/v4.html").href)
  await page.locator("#show-sheet").click()
  await page.locator("#stage").selectOption("unseen")
  await page.locator("#trio").selectOption("T2")
  await expect(page.locator("#sheet-count")).toHaveText("1 of 28 visits")
  await page.emulateMedia({media:"print"})
  await page.evaluate(() => window.dispatchEvent(new Event("beforeprint")))
  await expect(page.locator("#visits tr")).toHaveCount(28)
  await expect(page.locator("#visits tr").last()).toContainText("T4C-0")
  await expect(page.locator("#visits .print-only").first()).toBeVisible()
  await expect(page.locator("#source")).toBeHidden()
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")))
  await page.emulateMedia({media:"screen"})
  await expect(page.locator("#visits tr")).toHaveCount(1)
  await expect(page.locator("#visits")).toContainText("T2C-0")
})

// Exercise the renderer with invented, independently adjudicated observations.
const report = (state: "preflight" | "incomplete" | "complete" | "failed") => execFileSync("python3", ["-c", `
import sys
from ops import v4, v4_report
panel, readings = v4._example()
state = sys.argv[1]
if state == "incomplete":
    panel["visits"][0]["continuity"] = None
if state == "failed":
    failed = next(row for row in panel["visits"] if row["visit"] == "T3A-1")
    failed["outcome"] = "collection_failed"
    del readings[failed["visit"]]
else:
    for row in panel["visits"][-4:]:
        row["newness"] = None
print(v4_report.html(v4._report(panel, readings, "operator", state == "preflight")))
`, state], {encoding:"utf8"})

test("a verified collection failure stays in the valid denominator as an unscored unknown", async ({page}) => {
  await page.setContent(report("failed"))
  await page.locator("#show-outcomes").click()
  const condition = "Normal · same IP"
  const results = page.locator("#cases tr").filter({hasText: condition})
  await expect(results.locator("td")).toHaveText([condition, "4", "4", "4", "3", "0", "0", "4", "4 / 4"])
  const reasons = page.locator("#reasons tr").filter({hasText: condition})
  await expect(reasons.locator("td")).toHaveText([condition, "3", "0", "0", "1"])
  await expect(page.locator("#correct")).toHaveText("4 / 16")
  const coverage = page.locator("#findings p").filter({hasText: condition})
  await expect(coverage).toContainText("1 collection failed")
  await expect(coverage).toContainText("3 collected")
})

test("operator report keeps incomplete and unmeasured cases distinct from zero errors", async ({page}) => {
  await page.setContent(report("preflight"))
  await expect(page.locator("#source")).toHaveText("Enrollment check")
  await page.locator("#show-outcomes").click()
  await expect(page.locator("#cases")).toBeHidden()
  await expect(page.locator("#summary")).toBeHidden()
  await page.goto("about:blank")
  await page.setContent(report("incomplete"))
  await expect(page.locator("#warning")).toContainText("incomplete")
  await expect(page.locator("#ceiling")).toHaveText("—")
  await page.locator("#show-outcomes").click()
  await expect(page.locator("#summary")).toBeHidden()
  await expect(page.locator("#cases tr")).toHaveCount(5)
  await page.goto("about:blank")
  await page.setContent(report("complete"))
  await expect(page.locator("#source")).toHaveText("Operator review")
  await page.locator("#show-outcomes").click()
  await expect(page.locator("#false-links")).toHaveText("Unmeasured")
  await expect(page.locator("#findings")).toContainText("4 unverified")
  await expect(page.locator("#cases tr").last().locator("td").last()).toHaveText("4 / 4")
  for (const width of [320,390,430,560,790]) {
    await page.setViewportSize({width,height:820})
    const readable = await page.locator("#false-links").evaluate(el => el.scrollWidth <= el.clientWidth)
    expect(readable, "Unmeasured should fit at width " + width).toBe(true)
  }
})
