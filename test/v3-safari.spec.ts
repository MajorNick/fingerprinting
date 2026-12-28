import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const url = pathToFileURL(resolve("output/v3-safari.html")).href;
test.use({offline:true, serviceWorkers:"block"});

test("V3 keeps each return tied to its original booking and respects the selected start", async ({ page }) => {
  const errors: string[] = [];
  const external: string[] = [];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{ if (r.url()!==url) external.push(r.url()); });
  await page.goto(url);
  const data = JSON.parse((await page.locator("#observations").textContent())!);
  const rows = page.locator("#rows tr");
  await expect(page.locator("#bookings")).toHaveText("6");
  await expect(rows).toHaveCount(6);
  if (data.managed.length) {
    await expect(page.locator("#restriction")).toBeVisible();
    for (const key of data.managed) await expect(page.locator("#restriction")).toContainText(key);
  }
  for (const step of ["r1","r2"]) {
    await page.locator("#"+step).click();
    await expect(page.locator("#"+step)).toHaveAttribute("aria-pressed","true");
    for (const mode of ["normal","private","all"]) {
      await page.getByRole("combobox",{name:"Start"}).selectOption(mode);
      const expected = mode==="all"?data[step]:data.by_mode[mode][step];
      await expect(rows).toHaveCount(expected.n);
      await expect(page.locator("#coverage")).toContainText(expected.accepted+" / "+expected.n+" returns received");
      await expect(page.locator("#coverage")).toContainText(expected.scheduled+" / "+expected.n+" verified sequences");
      if (expected.missing) {
        await expect(page.locator("#network")).toContainText("No return for "+expected.missing);
        await expect(page.locator("#bars")).toContainText("planned");
      }
      await expect(page.locator("#bars b")).toHaveText(["five","four","three"].map(k=>expected[k]+" / "+expected.n));
      const cases = data.cases.filter((c: {start:{mode:string}}) => mode==="all"||c.start.mode===mode);
      for (const [idx, c] of cases.entries()) {
        const r = rows.nth(idx);
        await expect(r).toContainText(c.case);
        await expect(r).toContainText(c[step].elapsed_s?c[step].elapsed_s+" s":"Missing");
        for (const key of ["resolution","depth","display","drawing"]) {
          const name = {resolution:"Size",depth:"Depth",display:"Display",drawing:"Draw"}[key];
          const v = c[step][key];
          await expect(r.locator('[data-short="'+name+'"]')).toHaveText(v==="same"?"=":v==="diff"?"≠":"–");
        }
      }
      if (expected.address.diff===0) await expect(page.locator("#network")).toContainText("unmeasured");
    }
  }
  await page.getByLabel("Fresh starts only").check();
  await expect(rows).toHaveCount(data.fresh_starts);
  await page.getByLabel("Fresh starts only").uncheck();
  if (data.exploratory) {
    const study = page.getByRole("combobox",{name:"Study"});
    await study.selectOption("exploratory");
    await expect(rows).toHaveCount(2);
    await expect(page.locator("#bookings")).toHaveText("2");
    if (!data.exploratory.managed.length) await expect(page.locator("#restriction")).toBeHidden();
    await expect(page.locator("#rows")).not.toContainText("S01");
    await expect(page.locator("#rows")).toContainText("E01");
    await expect(page.locator("#bars b").first()).toHaveText(data.exploratory.r2.five+" / 2");
    await study.selectOption("planned");
    await expect(rows).toHaveCount(6);
  }
  await page.locator("summary").click();
  await expect(page.locator("details")).toContainText("false links");
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
});

test("Safari comparison remains legible on narrow screens", async ({page})=>{
  await page.goto(url);
  for (const width of [320,390,768,880,1024,1320]) {
    await page.setViewportSize({width,height:760});
    await expect(page.locator("#rows tr")).toHaveCount(6);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    expect(await page.locator("table").evaluate(t=>t.scrollWidth<=t.parentElement!.clientWidth)).toBe(true);
    await expect(page.locator('[data-short="Depth"]').first()).toBeVisible();
  }
});
