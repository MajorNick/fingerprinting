import { expect, test, type Page } from "@playwright/test";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { pathToFileURL } from "node:url";

test.use({ offline: true, serviceWorkers: "block" });
const path = pathToFileURL(resolve("ops/lab-codes/v3.html")).href;
const sha = (s: string) => createHash("sha256").update(s).digest("hex");
const digest = (s: string) => sha(sha("fieldbook:lab-v3:" + s).slice(0, 32));

async function prepare(page: Page) {
  await page.locator("#new").click();
  await expect(page.locator("#ticket")).toBeVisible();
  const codes: string[] = [];
  for (const i of [0, 1, 2]) {
    await page.locator("#reveal-" + i).click();
    const code = await page.locator("#code").innerText();
    expect(code).toMatch(/^[0-9a-f]{64}$/);
    codes.push(code);
    await page.locator("#reveal-" + i).click();
    await expect(page.locator("#code")).toHaveText("");
  }
  expect(new Set(codes.map(c => c.slice(-32))).size).toBe(1);
  expect(new Set(codes.map(c => c.slice(0, 32))).size).toBe(3);
  return codes;
}

test("one booking, three single-use digests, no keys in SQL or retained in the page after clearing", async ({page}) => {
  const requests: string[] = [];
  page.on("request", request => { if (!request.url().startsWith("file:")) requests.push(request.url()); });
  await page.goto(path);
  const codes = await prepare(page);
  const sql = (id: string) => page.locator("#" + id + "-sql").textContent();
  const issue = (await sql("issue"))!;
  const check = (await sql("check"))!;
  const remove = (await sql("remove"))!;
  for (const code of codes) {
    for (const stmt of [issue, check, remove]) {
      expect(stmt).toContain(digest(code));
      expect(stmt).not.toContain(code.slice(-32));
      expect(stmt).not.toContain(code.slice(0, 32));
      expect(stmt).not.toContain(sha("fieldbook:lab-v3:" + code).slice(0, 32));
    }
  }
  const db = new DatabaseSync(":memory:");
  db.exec("PRAGMA foreign_keys=ON");
  db.exec(readFileSync("worker/migrations/0001.sql","utf8"));
  db.prepare("INSERT INTO tickets VALUES (?,10,11)").run("f".repeat(64));
  db.exec(issue);
  expect(db.prepare("SELECT COUNT(*) AS n FROM tickets WHERE valid_until - valid_from = 900").get()?.n).toBe(3);
  const rows = () => db.prepare(check).all();
  expect(rows().map(r => [r.issued,r.accepted])).toEqual([[1,0],[1,0],[1,0]]);
  for (const [step, code] of codes.entries()) {
    const receipt = String(step).repeat(32);
    const tag = (s: string) => ({status:"available", token:s.repeat(64)});
    const observation = {version:1, groups:[tag("a"),step===1?tag("b"):tag("a"),tag("c"),tag("d"),tag("e")],
      displayParts:{resolution: step===1?tag("e"):tag("f"),depth:step===2?{status:"timeout"}:tag("a")}};
    db.prepare("INSERT INTO redemptions VALUES (?,?)").run(digest(code),receipt);
    db.prepare("INSERT INTO consents VALUES (?, 'study-v1', ?)").run(receipt,step===2?0:1);
    db.prepare("INSERT INTO evidence VALUES (?,?)").run(receipt,JSON.stringify(observation));
    db.prepare("INSERT INTO quality VALUES (?,?,'fresh',?,NULL)").run(receipt,100+step*310,step?"b".repeat(64):"a".repeat(64));
  }
  const visits = rows();
  expect(visits[0]).toMatchObject({step:0,accepted:1,marker:"fresh",resolution:"available",depth:"available"});
  expect(visits[1]).toMatchObject({step:1,elapsed_s:310,accepted:1,edge:"diff",net:"unverified",
    environment:"same",display:"diff",hardware:"same",region:"same",drawing:"same",resolution:"diff",depth:"same"});
  expect(visits[2]).toMatchObject({step:2,elapsed_s:620,display:"same",drawing:"unpaired",resolution:"same",depth:"timeout"});
  expect(JSON.stringify(visits)).not.toMatch(/[a-f0-9]{24,}/);
  expect(visits.map(r => r.timing)).toEqual(["start","in_window","in_window"]);
  const time = db.prepare("UPDATE quality SET received_at=? WHERE receipt=?");
  time.run(20,"1".repeat(32));
  expect(rows()[1]).toMatchObject({accepted:1,timing:"reversed",edge:"unverified",net:"unverified",resolution:"unpaired"});
  for (const wrongTime of [720,750]) {
    time.run(wrongTime,"1".repeat(32));
    expect(rows().map(r => r.timing)).toEqual(["start","out_of_order","out_of_order"]);
  }
  time.run(399,"1".repeat(32));
  time.run(1901,"2".repeat(32));
  expect(rows().map(r => r.timing)).toEqual(["start","early","late"]);
  db.prepare("DELETE FROM redemptions WHERE receipt=?").run("1".repeat(32));
  expect(rows().map(r => r.timing)).toEqual(["start","missing","prior_missing"]);
  db.exec(remove);
  expect(rows().map(r => [r.issued,r.accepted])).toEqual([[0,0],[0,0],[0,0]]);
  expect(db.prepare("SELECT COUNT(*) AS n FROM tickets").get()?.n).toBe(1);
  for (const t of ["redemptions","consents","evidence","quality"]) {
    expect(db.prepare("SELECT COUNT(*) AS n FROM " + t).get()?.n).toBe(0);
  }
  db.close();
  await page.locator("#verified").check();
  await page.locator("#clear").click();
  for (const id of ["issue","check","remove"]) expect(await sql(id)).toBe("");
  expect((await prepare(page))[0].slice(-32)).not.toBe(codes[0].slice(-32));
  expect(requests).toEqual([]);
});

test("codes hide automatically and the operator cannot run on an HTTP origin", async ({ page }) => {
  await page.clock.install();
  await page.goto(path);
  await page.locator("#new").click();
  await page.locator("#reveal-1").click();
  await expect(page.locator("#code")).toBeVisible();
  await page.clock.fastForward("00:31");
  await expect(page.locator("#code")).toHaveText("");
  await expect(page.locator("#clear")).toBeDisabled();
  const remote = await page.context().newPage();
  await remote.route("https://example.invalid/**", route => {
    const file = new URL(route.request().url()).pathname.slice(1);
    if (!["v3.html","v3.js","codes.css"].includes(file)) return route.abort();
    return route.fulfill({path:"ops/lab-codes/" + file});
  });
  await remote.goto("https://example.invalid/v3.html");
  await expect(remote.locator("#new")).toBeDisabled();
});
