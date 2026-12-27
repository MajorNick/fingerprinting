import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { runInNewContext } from "node:vm";
import { expect, it, vi } from "vitest";

// Exercise the classic script with the actual controls, without a browser or a D1 connection.
class Control extends EventTarget {
  textContent = "";
  disabled: boolean;
  hidden: boolean;
  open = false;
  constructor(markup: string) {
    super();
    this.disabled = markup.includes(" disabled");
    this.hidden = markup.includes(" hidden");
  }
  click() { if (!this.disabled) this.dispatchEvent(new Event("click")); }
  focus() {}
  setAttribute() {}
}

function openBook({ protocol = "file:", canCopy = true, canHash = true, digestFails = false } = {}) {
  const html = readFileSync("ops/lab-codes/index.html", "utf8");
  const controls = new Map(Array.from(html.matchAll(/<[^>]+ id="([^"]+)"[^>]*>/g),
    ([tag, id]) => [id, new Control(tag)]));
  const get = (id: string) => controls.get(id)!;
  const clipboard: string[] = [];
  const window = Object.assign(new EventTarget(), { confirm: (): boolean => false });
  const getRandomValues = vi.fn((bytes: Uint8Array) => crypto.getRandomValues(bytes));
  const subtle = digestFails ? { digest: async () => { throw new Error("Digest failed"); } } : crypto.subtle;
  runInNewContext(readFileSync("ops/lab-codes/codes.js", "utf8"), {
    window, location: { protocol }, document: { getElementById: get },
    navigator: { clipboard: { writeText: async (text: string) => {
      if (!canCopy) throw new Error("Clipboard disabled");
      clipboard.push(text);
    } } },
    crypto: { subtle: canHash ? subtle : undefined, getRandomValues }, TextEncoder, Uint8Array,
  });
  async function start() {
    get("new").click();
    await vi.waitFor(() => expect(get("ticket").hidden).toBe(false));
  }
  return { get, start, window, clipboard, getRandomValues };
}

function database() {
  const db = new DatabaseSync(":memory:");
  db.exec("PRAGMA foreign_keys = ON");
  db.exec(readFileSync("worker/migrations/0001.sql", "utf8"));
  return db;
}

function addVisit(db: DatabaseSync, digest: string, receipt: string) {
  const observation = JSON.stringify({ version: 1, groups: [
    { status: "available", token: "d".repeat(64) }, { status: "blocked" },
    { status: "available", token: "e".repeat(64) }, { status: "error" }, { status: "skipped" },
  ] });
  db.prepare("INSERT INTO redemptions VALUES (?, ?)").run(digest, receipt);
  db.prepare("INSERT INTO evidence VALUES (?, ?)").run(receipt, observation);
  db.prepare("INSERT INTO consents VALUES (?, 'study-v1', 0)").run(receipt);
  db.prepare("INSERT INTO quality VALUES (?, 123, 'fresh', ?, NULL)").run(receipt, "f".repeat(64));
}

it("waits for New code and reveal, and issues a short-lived ticket matching the lab's UTF-8 digest", async () => {
  const { get, start, clipboard, getRandomValues } = openBook();
  expect(getRandomValues).not.toHaveBeenCalled();
  const before = Math.floor(Date.now() / 1000);
  await start();
  expect(getRandomValues).toHaveBeenCalledTimes(1);
  expect(getRandomValues.mock.calls[0][0].byteLength).toBe(16);
  expect(get("code").textContent).toBe("");
  expect(clipboard).toEqual([]);
  get("reveal").click();
  const code = get("code").textContent;
  expect(code).toMatch(/^[a-f0-9]{32}$/);
  expect(code).toBe(Buffer.from(getRandomValues.mock.calls[0][0]).toString("hex"));
  get("reveal").click();
  expect(get("code").textContent).toBe("");
  get("issue").click();
  expect(clipboard).toHaveLength(1);
  expect(clipboard[0]).not.toContain(code);
  const db = database();
  try {
    db.exec(clipboard[0]);
    const rows = db.prepare("SELECT * FROM tickets").all();
    expect(rows).toHaveLength(1);
    expect(rows[0].digest).toBe(createHash("sha256").update(code).digest("hex"));
    expect(rows[0].valid_from).toBeGreaterThanOrEqual(before);
    expect(rows[0].valid_from).toBeLessThanOrEqual(Math.floor(Date.now() / 1000));
    expect(Number(rows[0].valid_until) - Number(rows[0].valid_from)).toBe(900);
    expect(() => db.exec(clipboard[0])).toThrow(/UNIQUE/);
  } finally {
    db.close();
  }
});

it("checks only counts and availability, then removes only this ticket and its dependent rows", async () => {
  const { get, start, clipboard } = openBook();
  await start();
  get("reveal").click();
  const code = get("code").textContent;
  const digest = createHash("sha256").update(code).digest("hex");
  for (const action of ["issue", "check", "remove"]) get(action).click();
  expect(clipboard).toHaveLength(3);
  expect(get("code").textContent).toBe("");
  for (const sql of clipboard) {
    expect(sql).not.toContain(code);
    expect(sql).toContain(digest);
  }
  const [issue, check, remove] = clipboard;
  const db = database();
  try {
    const unrelated = "a".repeat(64);
    db.prepare("INSERT INTO tickets VALUES (?, 100, 200)").run(unrelated);
    addVisit(db, unrelated, "b".repeat(32));
    const tables = ["tickets", "redemptions", "evidence", "quality", "consents"];
    const allRows = () => tables.map(table => db.prepare("SELECT * FROM " + table).all());
    const original = allRows();
    const empty = {
      tickets: 0, redemptions: 0, evidence: 0, quality: 0, consents: 0,
      environment: 0, display: 0, hardware: 0, region: 0, canvas: 0,
    };
    db.exec(issue);
    expect(db.prepare(check).all()).toEqual([{ ...empty, tickets: 1 }]);
    addVisit(db, digest, "c".repeat(32));
    db.exec("PRAGMA query_only = ON");
    db.exec(check);
    expect(db.prepare(check).all()).toEqual([{
      ...empty, tickets: 1, redemptions: 1, evidence: 1, quality: 1, consents: 1,
      environment: 1, hardware: 1,
    }]);
    db.exec("PRAGMA query_only = OFF");
    db.exec(remove);
    expect(db.prepare(check).all()).toEqual([empty]);
    expect(allRows()).toEqual(original);
  } finally {
    db.close();
  }
});

it("reports only the five statuses for the consented ticket, including a fully timed-out visit", async () => {
  const { get, start, clipboard } = openBook();
  await start();
  get("reveal").click();
  const code = get("code").textContent;
  const digest = createHash("sha256").update(code).digest("hex");
  get("statuses")?.click();
  expect(clipboard).toHaveLength(1);
  const [sql] = clipboard;
  expect(sql).not.toContain(code);
  expect(sql).toContain(digest);
  expect(get("code").textContent).toBe("");
  const db = database();
  try {
    const receipt = "9".repeat(32);
    db.prepare("INSERT INTO tickets VALUES (?, 100, 200)").run("1".repeat(64));
    addVisit(db, "1".repeat(64), "2".repeat(32));
    const rows = () => db.prepare(sql).all();
    expect(rows()).toEqual([]);
    db.exec(get("issue-sql").textContent);
    expect(rows()).toEqual([]);
    addVisit(db, digest, receipt);
    db.exec("PRAGMA query_only = ON");
    db.exec(sql);
    expect(rows()).toEqual([{
      environment: "available", display: "blocked", hardware: "available", region: "error", canvas: "skipped",
    }]);
    db.exec("PRAGMA query_only = OFF");
    db.prepare("UPDATE consents SET canvas=1 WHERE receipt=?").run(receipt);
    const timedOut = { version: 1, groups: Array(5).fill({ status: "timeout" }) };
    db.prepare("UPDATE evidence SET observation=? WHERE receipt=?").run(JSON.stringify(timedOut), receipt);
    expect(rows()).toEqual([{
      environment: "timeout", display: "timeout", hardware: "timeout", region: "timeout", canvas: "timeout",
    }]);
    db.exec(get("remove-sql").textContent);
    expect(rows()).toEqual([]);
  } finally {
    db.close();
  }
});

it("withholds statuses for incomplete, invalid or unconsented visits", async () => {
  const { get, start } = openBook();
  await start();
  const sql = get("statuses-sql")?.textContent;
  expect(sql).toBeTruthy();
  const db = database();
  try {
    db.exec(get("issue-sql").textContent);
    const digest = String(db.prepare("SELECT digest FROM tickets").get()!.digest);
    addVisit(db, digest, "8".repeat(32));
    for (const change of [
      "DELETE FROM consents", "DELETE FROM evidence", "DELETE FROM quality",
      "UPDATE evidence SET observation=json_remove(observation, '$.groups[1].status')",
      "UPDATE evidence SET observation=json_set(observation, '$.groups[2].status', receipt)",
      "UPDATE evidence SET observation=json_set(observation, '$.groups[4].status', 'timeout')",
    ]) {
      db.exec("BEGIN");
      db.exec(change);
      expect(db.prepare(sql).all()).toEqual([]);
      db.exec("ROLLBACK");
    }
  } finally {
    db.close();
  }
});

it("refuses to generate from a web origin", () => {
  const { get, getRandomValues } = openBook({ protocol: "https:" });
  get("new").click();
  expect(get("new").disabled).toBe(true);
  expect(getRandomValues).not.toHaveBeenCalled();
});

it("keeps generation disabled without Web Crypto", () => {
  const { get } = openBook({ canHash: false });
  expect(get("new").disabled).toBe(true);
  expect(get("ticket").hidden).toBe(true);
});

it("allows a retry without revealing a partial ticket if hashing fails", async () => {
  const { get, clipboard } = openBook({ digestFails: true });
  get("new").click();
  await vi.waitFor(() => expect(get("new").disabled).toBe(false));
  expect(get("ticket").hidden).toBe(true);
  expect(get("code").textContent).toBe("");
  expect(get("issue-sql").textContent).toBe("");
  expect(clipboard).toEqual([]);
});

it("preserves the removal SQL until the operator confirms clearing, then starts clean", async () => {
  const { get, start, window, getRandomValues } = openBook();
  await start();
  get("reveal").click();
  const removal = get("remove-sql").textContent;
  get("diagnostics").open = true;
  const statuses = get("statuses-sql").textContent;
  expect(window.dispatchEvent(new Event("beforeunload", { cancelable: true }))).toBe(false);
  get("clear").click();
  get("new").click();
  expect(getRandomValues).toHaveBeenCalledTimes(1);
  expect(get("remove-sql").textContent).toBe(removal);
  expect(get("statuses-sql").textContent).toBe(statuses);
  window.confirm = () => true;
  get("clear").click();
  expect(window.dispatchEvent(new Event("beforeunload", { cancelable: true }))).toBe(true);
  expect(get("diagnostics").open).toBe(false);
  for (const id of ["code", "issue-sql", "check-sql", "statuses-sql", "remove-sql"]) expect(get(id).textContent).toBe("");
  await start();
  expect(get("remove-sql").textContent).not.toBe(removal);
  expect(get("statuses-sql").textContent).not.toBe(statuses);
  expect(get("code").hidden).toBe(true);
});

it("offers manual SQL copying if clipboard access is denied", async () => {
  const { get, start, clipboard } = openBook({ canCopy: false });
  await start();
  get("remove").click();
  await vi.waitFor(() => expect(get("remove-preview").open).toBe(true));
  expect(get("remove-sql").textContent).toContain("DELETE");
  expect(get("code").textContent).toBe("");
  expect(clipboard).toEqual([]);
});

it("compares exactly two submitted tickets and never reports missing groups as matches", () => {
  const db = database();
  const [a, b, unrelated] = ["1", "2", "3"].map(x => x.repeat(64));
  try {
    for (const key of [a, b, unrelated]) {
      db.prepare("INSERT INTO tickets VALUES (?, 100, 1000)").run(key);
      addVisit(db, key, key.slice(0, 32));
    }
    const second = b.slice(0, 32);
    db.prepare("UPDATE quality SET received_at=458, address_tag=?, freshness='present' WHERE receipt=?")
      .run("7".repeat(64), second);
    db.prepare("UPDATE evidence SET observation=json_set(observation, '$.groups[2].token', ?) WHERE receipt=?")
      .run("6".repeat(64), second);
    const sql = readFileSync("ops/lab-codes/pair.sql", "utf8");
    const query = (left: string, right: string) => db.prepare(sql.replace("FIRST_DIGEST", left)
      .replace("SECOND_DIGEST", right)).all();
    db.exec("PRAGMA query_only = ON");
    expect(query(a, a)).toEqual([]);
    expect(query(a, "a".repeat(64))).toEqual([]);
    expect(query(b, a)).toEqual([]);
    expect(query(a, b)).toEqual([
      { elapsed_s: 335, marker: "present", edge: "diff", net: "unverified", environment: "same",
        display: "unpaired", hardware: "diff", region: "unpaired", drawing: "unpaired" },
    ]);
    db.exec("PRAGMA query_only = OFF");
    db.prepare("DELETE FROM consents WHERE receipt=?").run(second);
    expect(query(a, b)).toEqual([]);
  } finally {
    db.close();
  }
});
