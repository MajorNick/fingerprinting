import { test, expect } from "@playwright/test"
import { pathToFileURL } from "node:url"

test.use({ offline: true, serviceWorkers: "block" })

test("the exploratory display comparison shows the cost of accepting a lone reference", async ({ page }) => {
  await page.goto(pathToFileURL("output/safari-lookalikes.html").href)
  const comparison = page.locator("#display-review")
  async function check(correct: string, other: string) {
    await expect(comparison.locator("#correct-change")).toHaveText(correct, {timeout: 1500})
    await expect(comparison.locator("#other-change")).toHaveText(other)
  }
  await check("5/16 → 9/16", "3/16 → 10/16")
  await page.locator("#five").click()
  await page.locator("#fresh").check()
  await check("4/14 → 8/14", "3/14 → 8/14")
  await page.selectOption("#region", "same")
  await check("2/8 → 2/8", "3/8 → 8/8")
  await page.selectOption("#study", "private")
  await check("2/6 → 2/6", "4/6 → 6/6")
  await page.locator("#point").check()
  await expect(comparison).toBeHidden()
  await page.locator("#reset").click()
  await expect(comparison).toBeVisible()
})

test("the offline Safari report separates one-reference and two-reference comparisons", async ({ page }) => {
  const requests: string[] = []
  page.on("request", r => { if (!r.url().startsWith("file:")) requests.push(r.url()) })
  await page.goto(pathToFileURL("output/safari-lookalikes.html").href)
  const data = JSON.parse(await page.locator("#observations").textContent() || "{}")
  await expect(page.locator("#pairs tr")).toHaveCount(data.pairs.length)
  await expect(page.locator("#study")).toHaveCount(1, { timeout: 1000 })
  if (data.private) {
    await page.selectOption("#study", "private")
    await expect(page.locator("#pairs tr")).toHaveCount(data.private.pairs.length)
    await expect(page.locator("#title")).toContainText("private starts")
    await expect(page.locator("#own")).toHaveText(String(data.private.summary.four.outcomes.own))
    await expect(page.locator("#details")).not.toContainText("normal")
    await expect(page.locator("#inspect")).toBeVisible()
    await page.selectOption("#study", "normal")
  }
  for (const key of ["five", "three", "four"]) {
    await page.locator("#" + key).click()
    const expected = data.summary[key]
    await expect(page.locator("#own")).toHaveText(String(expected.outcomes.own))
    await expect(page.locator("#both")).toHaveText(String(expected.outcomes.both))
    await expect(page.locator("#new")).toHaveText(expected.other_alone.join("/"))
    await expect(page.locator("#flag-count")).toHaveText(expected.same_flags.join("/"), {timeout:1000})
  }
  await page.locator("#selected").selectOption("L02")
  await expect(page.locator("#details tr")).toHaveCount(6)
  await expect(page.locator("#detail-title")).toContainText("iPhone 12")
  await page.locator("#region").selectOption("same")
  await expect(page.locator("#pairs tr")).toHaveCount(data.pairs.filter((p: any) => p.same_region).length)
  await expect(page.locator("#fresh")).toBeVisible({timeout: 1000})
  await page.locator("#fresh").check()
  await expect(page.locator("#pairs tr[data-pair=L04]")).toHaveCount(0)
  await page.locator("#point").check()
  const clean = data.pairs.filter((p: any) => p.same_version && p.same_region &&
    Object.values(p.visits).every((v: any) => v.marker === "fresh"))
  await expect(page.locator("#pairs tr")).toHaveCount(clean.length)
  await page.locator("#reset").click()
  await expect(page.locator("#pairs tr")).toHaveCount(data.pairs.length)
  for (const width of [320, 390, 800, 1280]) {
    await page.setViewportSize({width, height: 810})
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  expect(requests).toEqual([])
})
