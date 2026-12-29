import { test, expect, type Page } from "@playwright/test"
import { pathToFileURL } from "node:url"

const file = pathToFileURL("output/v5.html").href
test.use({ offline: true, serviceWorkers: "block" })

const errors = new WeakMap<Page, string[]>()
test.beforeEach(async ({ page }) => {
  const failures: string[] = []
  errors.set(page, failures)
  page.on("pageerror", err => failures.push(err.message))
  page.on("request", req => { if (req.url() !== file) failures.push(req.url()) })
  await page.goto(file)
})

test.afterEach(async ({ page }) => {
  expect(errors.get(page)).toEqual([])
  expect(page.url()).toBe(file)
  expect(await page.context().cookies()).toEqual([])
})

const select = (page: Page, name: string) =>
  page.getByRole("tab", { name, exact: true }).click()

test("opens with unmeasured targets and accessible controls", async ({ page }) => {
  await expect(page.locator("#verdict")).toContainText("No-go")
  await expect(page.locator("#coverage")).toHaveText(/0\s*\/\s*80/)
  const field = page.getByRole("tab", { name: "Field", exact: true })
  await expect(field).toHaveAttribute("aria-selected", "true")
  await expect(page.locator("#field-rows tr")).toHaveCount(5)
  await expect(page.locator("#field-rows")).toContainText("Unmeasured")
  await page.getByLabel("Gallery size").selectOption("100000")
  await page.getByLabel("Time gap").selectOption("30d +/-3d")
  await page.getByLabel("Address condition").selectOption("changed")
  await expect(page.locator("#field-rows tr")).toHaveCount(2)
  await expect(page.locator("#field-scope")).toContainText("100,000")
  await expect(page.locator("#field-scope")).toContainText("30")
  await field.focus()
  await page.keyboard.press("ArrowRight")
  await expect(page.getByRole("tab", { name: "Bookings" })).toBeFocused()
  await page.keyboard.press("End")
  await expect(page.getByRole("tab", { name: "Planner" })).toBeFocused()
  await page.getByRole("button", { name: "Reset" }).click()
  await expect(page.locator("#field-rows tr")).toHaveCount(5)
  await expect(page.getByLabel("Gallery size")).toHaveValue("100")
  await expect(page.locator("#verdict")).toContainText("No-go")
})

test("observations show exact denominators and blocked versions", async ({ page }) => {
  await select(page, "Bookings")
  await expect(page.locator("#booking-rows tr")).toHaveCount(6)
  await expect(page.locator("#booking-rows tr").first()).toContainText("29 / 40")
  await expect(page.locator("#network")).toContainText("38")
  await expect(page.locator("#network")).toContainText("34")
  await page.getByLabel("Browser group").selectOption("iOS Safari")
  await page.getByLabel("Start mode").selectOption("normal")
  await expect(page.locator("#booking-rows tr").first()).toContainText("1 / 4")
  await page.getByLabel("Version").selectOption("V4")
  await expect(page.locator("#booking-rows tr")).toHaveCount(2)
  await page.getByLabel("Operating system").selectOption("iOS 26.4")
  await expect(page.locator("#booking-rows tr").first()).toContainText("Blocked")
  await expect(page.locator("#booking-rows tr").first()).not.toContainText("0%")
  await expect(page.locator("#booking-note")).toContainText("agreement")
  await expect(page.locator("#coverage")).toHaveText(/0\s*\/\s*80/)
})

test("distinct scopes keep repeats, ambiguity and links separate", async ({ page }) => {
  await select(page, "Safari pairs")
  await expect(page.locator("#pair-rows tr").last()).toContainText("6 / 6")
  await expect(page.locator("#pair-rows tr").last()).toContainText("2 / 6")
  await expect(page.locator("#pair-rows tr").last()).toContainText("4 / 6")
  await expect(page.locator("#pairs")).toContainText("two references")
  await select(page, "Synthetic")
  await expect(page.locator("#simulation-status")).toContainText("Stop")
  await expect(page.locator("#sim-rows tr")).toHaveCount(5)
  await expect(page.locator("#sim-rows tr").last()).toContainText("1 / 4")
  await expect(page.locator("#sim-collisions")).toContainText("2 / 28")
  await expect(page.locator("#control tr")).toHaveCount(5)
  await expect(page.locator("#control tr").nth(3)).toContainText("2 / 1 / 1")
  await page.getByLabel("Exercise").selectOption("pilot")
  await expect(page.locator("#baseline")).toBeHidden()
  await page.getByLabel("Result group").selectOption("Desktop Firefox / Windows")
  await expect(page.locator("#sim-rows tr").first()).toContainText("2 / 2")
  await expect(page.locator("#sim-collisions")).toContainText("40 / 40")
  await page.getByLabel("Exercise").selectOption("challenge")
  await expect(page.locator("#simulation-status")).toContainText("Desktop Firefox / Windows")
  await expect(page.locator("#simulation-status")).toContainText("all 4 queries per case")
  await select(page, "External")
  await page.getByLabel("Modeled population").selectOption("Linux")
  await expect(page.locator("#external-rows tr")).toHaveCount(3)
  await expect(page.locator("#external")).toContainText("held-out")
  await expect(page.locator("#verdict")).toContainText("No-go")
})

test("exact limits stay hypothetical and missing samples remain undefined", async ({ page }) => {
  await select(page, "Planner")
  await page.getByLabel("Endpoint").selectOption("unseen")
  await page.getByLabel("Independent trials").fill("4602")
  await page.getByRole("spinbutton", {name: "Unseen links"}).fill("0")
  await expect(page.locator("#numerical")).toContainText("Falls short")
  await page.getByLabel("Independent trials").fill("4603")
  await expect(page.locator("#numerical")).toContainText("Clears this bound")
  await page.getByLabel("Independent trials").fill("20")
  await page.getByLabel("Family size").selectOption("1")
  await expect(page.locator("#limit")).toContainText("13.91%")
  await expect(page.locator("#interval")).toContainText("16.84%")
  await page.getByLabel("Independent trials").fill("0")
  await expect(page.locator("#limit")).toHaveText("—")
  await page.getByRole("spinbutton", {name: "Unseen links"}).fill("3")
  await expect(page.locator("#numerical")).toContainText("Check")
  await page.getByLabel("Endpoint").selectOption("return")
  await page.getByLabel("Family size").selectOption("5")
  await page.getByLabel("Independent trials").fill("500")
  await page.getByLabel("Wrong returns").fill("34")
  await page.getByLabel("Unknown returns").fill("0")
  await expect(page.locator("#numerical")).toContainText("Clears this bound")
  await expect(page.locator("#pilot-rule")).toContainText("Stop")
  await page.getByLabel("Wrong returns").fill("0")
  await page.getByLabel("Unknown returns").fill("34")
  await expect(page.locator("#pilot-rule")).not.toContainText("Stop")
  await page.getByLabel("Unknown returns").fill("35")
  await expect(page.locator("#numerical")).toContainText("Falls short")
  await expect(page.locator("#verdict")).toContainText("No-go")
})

test("small screens, printing, source caveats and privacy", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 })
  for (const name of ["Field", "Bookings", "Safari pairs", "Synthetic", "External", "Planner"]) {
    await select(page, name)
    await expect(page.getByRole("tabpanel")).toHaveCount(1)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
    await expect(page.locator("#scope")).not.toHaveText("")
  }
  await page.emulateMedia({ media: "print" })
  await expect(page.locator("#disclosure")).toBeVisible()
  await expect(page.locator("#planner")).toContainText("Hypothetical")
  await expect(page.locator("footer")).toContainText("wrong-return limit")
  expect(await page.locator("form, iframe, a[href], input[type=file]").count()).toBe(0)
})
test("browser binomial inversion agrees with high-precision independent fixtures", async ({ page }) => {
  // Independent Decimal tail sums in study.qualification.upper_error.
  const values = [
    [6635, 1, 5, 0.0010000802069054199], [6636, 1, 5, 0.0009999295656495228],
    [8403, 2, 5, 0.000999969470599959], [15000, 6, 5, 0.0009710971092339427],
    [15000, 7, 5, 0.0010663442617514186], [500, 34, 5, 0.0987875837752358],
    [500, 35, 5, 0.10111885763633585], [1, 0, 400, 0.999875],
    [100000, 50000, 25, 0.5045556673728597], [100000, 99999, 80, 0.999999993748046],
  ]
  const calculated = await page.evaluate(points => {
    const limits = window as Window & { upper?: (n: number, k: number, m: number) => number }
    return points.map(([n,k,m]) => limits.upper?.(n,k,m))
  }, values)
  calculated.forEach((x,i) => expect(x).toBeCloseTo(values[i][3], 11))
})
test("an unavailable cross-version slice never expands to a different population", async ({ page }) => {
  await select(page, "Bookings")
  await page.selectOption("#version","V1")
  await page.selectOption("#platform","Android Chrome")
  await page.selectOption("#os","Android 14")
  await expect(page.locator("#booking-rows")).toContainText("1 / 1")
  await page.selectOption("#version","V4")
  await expect(page.locator("#platform")).toHaveValue("Android Chrome")
  await expect(page.locator("#os")).toHaveValue("Android 14")
  await expect(page.locator("#booking-note")).toContainText("No matching")
  await expect(page.locator("#booking-rows")).not.toContainText("1 / 2")
  await page.selectOption("#platform","iOS Safari")
  await page.selectOption("#os","iOS 26.4")
  await expect(page.locator("#booking-rows")).toContainText("Blocked")
  await page.selectOption("#version","V3")
  await expect(page.locator("#os")).toHaveValue("iOS 26.4")
  await expect(page.locator("#booking-note")).toContainText("No matching")
  await expect(page.locator("#booking-rows")).not.toContainText("3 / 4")
})

test("the displayed precision resolves adjacent strict return thresholds", async ({ page }) => {
  await select(page, "Planner")
  await page.selectOption("#endpoint","return")
  await page.fill("#trials","100000")
  await page.fill("#unknown","9779")
  await expect(page.locator("#numerical")).toContainText("Clears this bound")
  await expect(page.locator("#limit")).toHaveText("90.000398%")
  await page.fill("#unknown","9780")
  await expect(page.locator("#numerical")).toContainText("Falls short")
  await expect(page.locator("#limit")).toHaveText("89.999388%")
})
test("long selected labels stay legible on small phones and tablets", async ({ page }) => {
  for (const name of ["Field", "Bookings", "Synthetic"]) {
    await select(page, name)
    if(name === "Synthetic") await page.selectOption("#exercise", "pilot")
    for(const width of [320,390,600,760,1360]){
      await page.setViewportSize({width, height:844})
      const clipped = await page.locator("select:visible").evaluateAll(controls => {
        const failures: string[] = []
        for (const control of controls as HTMLSelectElement[]) {
          const label = document.createElement("span")
          label.style.cssText = "position:absolute;display:inline-block;white-space:nowrap"
          const style = getComputedStyle(control)
          label.style.font = style.font
          document.body.append(label)
          const room = control.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
          for (const option of control.options) {
            label.textContent = option.textContent
            if (label.offsetWidth > room + 1) failures.push(control.id + " " + label.textContent)
          }
          label.remove()
        }
        return failures
      })
      expect(clipped, name+" at "+width).toEqual([])
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
  }
})
