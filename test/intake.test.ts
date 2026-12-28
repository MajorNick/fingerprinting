import { createHash, createHmac, randomBytes } from "node:crypto";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";
import { openRehearsal, startParticipant, purgeDigests, snapshotIntake, expireIntake } from "../worker/rehearsal.mjs";

let runtime: Awaited<ReturnType<typeof openRehearsal>>;
let db: typeof runtime.db;

beforeAll(async () => {
  runtime = await openRehearsal({studyKey});
  db = runtime.db;
});
afterAll(async () => runtime.close());
afterEach(async () => {
  await db.prepare("DELETE FROM tickets").run();
});

test("migration keeps intake channels apart and excludes labels and raw tickets", async () => {
  const { results } = await db.prepare(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' ORDER BY name",
  ).all<{name:string}>();
  expect(results.map(row => row.name)).toEqual(["consents", "evidence", "quality", "redemptions", "tickets"]);
  const { results: columns } = await db.prepare("PRAGMA table_info(tickets)").all<{name:string}>();
  expect(columns.map(row => row.name)).toEqual(["digest", "valid_from", "valid_until"]);
});

test("migration rejects malformed digests, duplicate codes and reversed intervals", async () => {
  const issue = (digest: string, end: number) =>
    db.prepare("INSERT INTO tickets VALUES (?, 50, ?)").bind(digest, end).run();
  for (const digest of ["a".repeat(32), "A".repeat(64), "z".repeat(64)]) {
    await expect(issue(digest, 51)).rejects.toThrow();
  }
  const digest = "a".repeat(64);
  await expect(issue(digest, 50)).rejects.toThrow();
  const result = await issue(digest, 51);
  expect(result.meta.changes).toBe(1);
  await expect(issue(digest, 52)).rejects.toThrow();
});

const studyKey = randomBytes(32).toString("hex");
const origin = "http://127.0.0.1:41000";
const token = "7".repeat(64);
const code = "0123456789abcdef".repeat(2);
const digest = (value: string) => createHash("sha256").update(value).digest("hex");
const now = () => Math.floor(Date.now() / 1000);
const available = { status: "available", token };

function payload(ticket = code) {
  return {
    ticket, consent: { revision: "study-v1", accepted: true, canvas: false },
    freshness: "fresh", observation: { version: 1, groups: [
      available, available, { status: "blocked" }, { status: "timeout" }, { status: "skipped" },
    ] },
  };
}

function issue(ticket = code, start = now() - 60, end = now() + 3600) {
  return db.prepare("INSERT INTO tickets VALUES (?, ?, ?)").bind(digest(ticket), start, end).run();
}

function send(
  value: unknown = payload(),
  extraHeaders: Record<string, string> = {},
  path = "/v1/visits",
) {
  return runtime.dispatchFetch(origin + path, {
    method: "POST", headers: { Origin: origin, "Content-Type": "application/json", ...extraHeaders },
    body: typeof value === "string" ? value : JSON.stringify(value),
  });
}

async function counts() {
  return Promise.all(["tickets", "redemptions", "evidence", "quality", "consents"].map(table =>
    db.prepare(`SELECT COUNT(*) AS n FROM ${table}`).first<number>("n")));
}

test("concurrentTicketIsSingleUse", async () => {
  await issue();
  const replies = await Promise.all([send(), send()]);
  expect(replies.map(reply => reply.status).sort()).toEqual([201, 409]);
  const success = replies.find(reply => reply.status === 201)!;
  const failure = replies.find(reply => reply.status === 409)!;
  const { receipt } = await success.clone().json() as {receipt:string};
  expect(receipt).toMatch(/^[a-f0-9]{32}$/);
  expect(receipt).not.toBe(code);
  expect(await success.json()).toEqual({ receipt });
  expect(await failure.json()).toEqual({ error: "consumed" });
  expect(await counts()).toEqual([1, 1, 1, 1, 1]);
  expect(await db.prepare("SELECT * FROM redemptions").first()).toEqual({ digest: digest(code), receipt });
});

test("noPartialCommit", async () => {
  await issue();
  // Abort the final write after the other channels have accepted the row.
  await db.prepare("CREATE TRIGGER refuse BEFORE INSERT ON consents BEGIN SELECT RAISE(ABORT, 'private-fixture'); END").run();
  try {
    const failed = await send();
    expect(failed.status).toBe(503);
    expect(await failed.json()).toEqual({ error: "unavailable" });
    expect(await counts()).toEqual([1, 0, 0, 0, 0]);
  } finally {
    await db.prepare("DROP TRIGGER refuse").run();
  }
  expect((await send()).status).toBe(201);
});

test("separates restricted quality and consent from wave and group keyed evidence", async () => {
  await issue();
  const before = now();
  const res = await send(payload(), {"CF-Connecting-IP": "8.8.8.8"});
  expect(res.status).toBe(201);
  const { receipt } = await res.json() as {receipt:string};
  const tag = (group: string) =>
    createHmac("sha256", Buffer.from(studyKey, "hex")).update(`fieldbook:v1:group:${group}\0${token}`).digest("hex");
  const evidence = await db.prepare("SELECT * FROM evidence").first<{receipt:string; observation:string}>();
  expect(evidence).toEqual({ receipt, observation: expect.any(String) });
  expect(JSON.parse(evidence!.observation)).toEqual({ version: 1, groups: [
    { status: "available", token: tag("environment") },
    { status: "available", token: tag("display") },
    { status: "blocked" }, { status: "timeout" }, { status: "skipped" },
  ] });
  const quality = await db.prepare("SELECT * FROM quality").first<{received_at:number}>();
  expect(quality).toEqual({
    receipt, freshness: "fresh", received_at: expect.any(Number), address_tag: null, operator_tag: null,
  });
  expect(quality!.received_at).toBeGreaterThanOrEqual(before);
  expect(quality!.received_at).toBeLessThanOrEqual(now());
  expect(await db.prepare("SELECT * FROM consents").first()).toEqual({ receipt, revision: "study-v1", canvas: 0 });
});

test("quality and ticket differences cannot affect evidence", async () => {
  const other = "b".repeat(32);
  await issue();
  await issue(other);
  expect((await send()).status).toBe(201);
  expect((await send({ ...payload(other), freshness: "present" })).status).toBe(201);
  expect(await db.prepare("SELECT count(DISTINCT observation) AS n FROM evidence").first("n")).toBe(1);
  expect(await db.prepare("SELECT count(DISTINCT freshness) AS n FROM quality").first("n")).toBe(2);
});

test("preserves unavailable groups and optional drawing when agreed", async () => {
  await issue();
  const choice = payload();
  choice.consent.canvas = true;
  choice.observation.groups = [
    { status: "error" }, { status: "absent" }, { status: "unsupported" }, { status: "unstable" }, available,
  ];
  const res = await send({ ...choice, freshness: "unverified" });
  expect(res.status).toBe(201);
  const observation = await db.prepare("SELECT observation FROM evidence").first<string>("observation");
  expect(JSON.parse(observation!).groups).toEqual([
    { status: "error" }, { status: "absent" }, { status: "unsupported" }, { status: "unstable" },
    { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) },
  ]);
  expect(observation).not.toContain(token);
  expect(await db.prepare("SELECT canvas FROM consents").first("canvas")).toBe(1);
});

test("unknown, expired and future tickets do not create any visit", async () => {
  await issue(code, now() - 100, now());
  const future = "c".repeat(32);
  await issue(future, now() + 60, now() + 120);
  for (const ticket of [code, future, "d".repeat(32)]) {
    const res = await send(payload(ticket));
    expect(res.status).toBe(403);
    expect(await res.json()).toEqual({ error: "forbidden" });
  }
  expect(await counts()).toEqual([2, 0, 0, 0, 0]);
});

test("validation rejects extra fields, invalid status/token combinations, and the wrong observation shape", async () => {
  await issue();
  const { consent, observation } = payload();
  for (const body of [
    "not json", "null", [], {}, { ...payload(), label: "private-fixture" },
    { ...payload(), consent: { ...consent, extra: true } },
    { ...payload(), freshness: "incognito" },
    ...[
      { ...observation, version: 2 }, { ...observation, extra: true },
      { version: 1, groups: observation.groups.slice(1) },
      { version: 1, groups: [...observation.groups, available] },
      ...[
        { status: "available" }, { status: "error", token }, { status: "unknown" }, null,
        { ...available, token: "a".repeat(63) }, { ...available, token: "A".repeat(64) },
        { ...available, raw: "private-fixture" }, { status: ["skipped"] },
      ].map(group => ({ version: 1, groups: [group, ...observation.groups.slice(1)] })),
    ].map(observation => ({ ...payload(), observation })),
  ]) {
    const res = await send(body);
    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({ error: "invalid" });
  }
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("wrong ticket format, missing agreement or unapproved drawing is forbidden", async () => {
  await issue();
  const { consent, observation } = payload();
  for (const body of [
    payload("A".repeat(32)), payload("a".repeat(31)), { ...payload(), ticket: [code] },
    ...[{ ...consent, accepted: false }, { ...consent, revision: "old" },
      { ...consent, canvas: 1 }].map(consent => ({ ...payload(), consent })),
    { ...payload(), observation: { version: 1, groups: [...observation.groups.slice(0, 4), available] } },
  ]) {
    const res = await send(body);
    expect(res.status).toBe(403);
    expect(await res.json()).toEqual({ error: "forbidden" });
  }
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("local rehearsal refuses the hosted display extension and leaves the ticket unused", async () => {
  await issue();
  const { consent, observation } = payload();
  const response = await send({
    ...payload(), consent: { ...consent, displayParts: true },
    observation: { ...observation, displayParts: { resolution: available, depth: available } },
  });
  expect(response.status).toBe(400);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
  expect((await send()).status).toBe(201);
});

test("only exact same-origin JSON can change state", async () => {
  await issue();
  for (const supplied of ["", "null", origin + "/", "https://example.test", "http://127.0.0.1:41001"]) {
    expect((await send(payload(), { Origin: supplied })).status).toBe(403);
  }
  for (const type of ["", "text/plain", "application/jsonp", "application/json;charset=latin1"]) {
    expect((await send(payload(), { "Content-Type": type })).status).toBe(400);
  }
  expect((await send(payload(), {}, "/v1/visits?code=wrong")).status).toBe(404);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("responses prevent storage and there is no participant lookup", async () => {
  await issue();
  for (const [reply, expected] of [
    [await runtime.dispatchFetch(origin + "/v1/visits"), 405],
    [await runtime.dispatchFetch(origin + "/v1/visits/any"), 404],
    [await send(), 201], [await send(), 409], [await send("no"), 400],
  ] as const) {
    expect(reply.status).toBe(expected);
    expect(reply.headers.get("cache-control")).toContain("no-store");
    expect(reply.headers.get("content-security-policy")).toContain("frame-ancestors 'none'");
    expect(reply.headers.has("access-control-allow-origin")).toBe(false);
    expect(reply.headers.has("set-cookie")).toBe(false);
    const body = await reply.text();
    for (const secret of [studyKey, token, code]) expect(body).not.toContain(secret);
  }
});

test("the 8 KiB limit is measured in bytes and inclusive", async () => {
  await issue();
  const valid = JSON.stringify(payload()).padEnd(8192, " ");
  const rejected = await send(valid.slice(0, -1) + "é");
  expect(rejected.status).toBe(413);
  expect(await rejected.json()).toEqual({ error: "oversize" });
  expect((await send(valid, { "Content-Type": "application/json; charset=UTF-8" })).status).toBe(201);
});

test("participant server exposes the built study only and serves visits via the Worker", async () => {
  const app = await startParticipant({ studyKey, port: 0 });
  try {
    expect(app.url).toMatch(/^http:\/\/127\.0\.0\.1:\d+$/);
    const page = await fetch(app.url);
    expect(page.status).toBe(200);
    expect(page.headers.get("content-security-policy")).toContain("connect-src 'self'");
    expect(page.headers.get("cache-control")).toContain("no-store");
    expect(page.headers.get("referrer-policy")).toBe("no-referrer");
    const html = await page.text();
    expect(html).toContain("Fieldbook");
    expect(html).not.toContain(studyKey);
    const script = html.match(/src="(\/assets\/[^"]+\.js)"/)![1];
    const asset = await fetch(app.url + script, {method: "HEAD"});
    expect(asset.status).toBe(200);
    expect(asset.headers.get("content-type")).toContain("javascript");
    expect(await asset.text()).toBe("");
    for (const path of ["/ops/", "/worker/index.ts", "/assets/private.json", "/v1/visits/id", "/?fixture=1"]) {
      expect((await fetch(app.url + path)).status).toBe(404);
    }
    await app.db.prepare("INSERT INTO tickets VALUES (?, ?, ?)").bind(digest(code), now() - 1, now() + 60).run();
    const url = app.url + "/v1/visits";
    const post = (source: string, body: string) => fetch(url, {
      method: "POST", headers: {
        Origin: source, "Content-Type": "application/json", "CF-Connecting-IP": "8.8.8.8",
      }, body,
    });
    expect((await post(origin, JSON.stringify(payload()))).status).toBe(403);
    expect((await post(app.url, "a".repeat(8193))).status).toBe(413);
    const result = await post(app.url, JSON.stringify(payload()));
    expect(result.status).toBe(201);
    expect(await result.json()).toEqual({ receipt: expect.stringMatching(/^[0-9a-f]{32}$/) });
    expect(await app.db.prepare("SELECT address_tag, operator_tag FROM quality").first())
      .toEqual({ address_tag: null, operator_tag: null });
  } finally {
    await app.close();
  }
  await expect(fetch(app.url)).rejects.toThrow();
});

test("rejects absence or bad encoding of a private rehearsal key before listening", async () => {
  for (const badKey of ["", "a".repeat(63), "A".repeat(64), "z".repeat(64)]) {
    await expect(startParticipant({studyKey: badKey})).rejects.toThrow("Invalid study key");
  }
});

test("operator snapshot keeps the join separate, then verified purge leaves no orphans", async () => {
  await issue();
  const { receipt } = await (await send()).json() as {receipt:string};
  const exported = await snapshotIntake(db);
  expect(exported.joins).toEqual([{ digest: digest(code), receipt }]);
  expect(exported.consents).toEqual([{ receipt, revision: "study-v1", canvas: false }]);
  expect(exported.quality).toEqual([{
    receipt, received_at: expect.any(Number), freshness: "fresh", address_tag: null, operator_tag: null,
  }]);
  expect(exported.evidence).toEqual([{
    receipt, observation: { version: 1, groups: [
      { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) },
      { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) },
      { status: "blocked" }, { status: "timeout" }, { status: "skipped" },
    ] },
  }]);
  await db.prepare("UPDATE quality SET freshness = 'unverified'").run();
  expect((await snapshotIntake(db)).evidence).toEqual(exported.evidence);

  expect((await purgeDigests(db, [digest(code)])).rowsWritten).toBeGreaterThanOrEqual(5);
  expect(await counts()).toEqual([0, 0, 0, 0, 0]);
  expect((await db.prepare("PRAGMA foreign_key_check").all()).results).toEqual([]);
  expect((await purgeDigests(db, [digest(code)])).rowsWritten).toBe(0);
  expect((await send()).status).toBe(403);
});

test("expiry removes unredeemed codes and reports lost visits at exactly 48 hours", async () => {
  await issue();
  const { receipt } = await (await send()).json() as {receipt:string};
  const seen = (await db.prepare("SELECT received_at FROM quality").first<number>("received_at"))!;
  const unused = "8".repeat(32);
  await issue(unused, seen - 10, seen + 1);
  const pending = "3".repeat(32);
  await issue(pending, seen - 10, seen + 200_000);
  expect((await expireIntake(db, seen)).expired).toEqual([]);
  expect((await expireIntake(db, seen + 1)).expired).toEqual([{ digest: digest(unused), receipt: null }]);
  expect((await expireIntake(db, seen + 172_799)).expired).toEqual([]);
  expect((await snapshotIntake(db, seen + 172_799)).joins).toEqual([{ digest: digest(code), receipt }]);
  expect(await snapshotIntake(db, seen + 172_800))
    .toEqual({ joins: [], quality: [], evidence: [], consents: [] });
  expect((await expireIntake(db, seen + 172_800)).expired).toEqual([{ digest: digest(code), receipt }]);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
  expect(await db.prepare("SELECT digest FROM tickets").first("digest")).toBe(digest(pending));
  expect((await expireIntake(db, seen + 172_801)).rowsWritten).toBe(0);
});

test("purge handles a pilot roster in bulk and rejects invalid input before deleting", async () => {
  const digests = Array.from({ length: 140 }, (_, i) => digest(String(i)));
  await db.batch(digests.map(id => db.prepare("INSERT INTO tickets VALUES (?, 1, 2)").bind(id)));
  await expect(purgeDigests(db, [...digests, "malformed"])).rejects.toThrow();
  expect(await counts()).toEqual([140, 0, 0, 0, 0]);
  await purgeDigests(db, digests.slice(1));
  expect(await db.prepare("SELECT digest FROM tickets").first("digest")).toBe(digests[0]);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("edgeVerification trusts only an explicitly configured direct HTTPS edge", async () => {
  const { default: worker } = await import("../worker/index");
  async function edge(
    address: string | null,
    { asn = 64500, trusted = true, site = "https://study.test", extra = {} as Record<string,string> } = {},
  ) {
    const ticket = randomBytes(16).toString("hex");
    await issue(ticket);
    const headers = new Headers({ Origin: site, "Content-Type": "application/json", ...extra });
    if (address !== null) headers.set("CF-Connecting-IP", address);
    const request = Object.assign(new Request(site + "/v1/visits", {
      method: "POST", headers, body: JSON.stringify(payload(ticket)),
    }), { cf: { asn } });
    const env = { DB: db, STUDY_KEY: studyKey, TRUSTED_EDGE: trusted, ASSETS: {fetch} };
    const result = await worker.fetch(request, env);
    expect(result.status).toBe(201);
    const { receipt } = await result.json() as {receipt:string};
    return (await db.prepare("SELECT address_tag, operator_tag FROM quality WHERE receipt = ?")
      .bind(receipt).first<{address_tag:string|null; operator_tag:string|null}>())!;
  }

  // Public-shaped fixtures exist only on the synthetic Request object.
  const a = await edge("2600:0000:0000:0000:0000:0000:0000:ABCD");
  expect(a.address_tag).toMatch(/^[0-9a-f]{64}$/);
  expect(a.operator_tag).toMatch(/^[0-9a-f]{64}$/);
  expect(await edge("2600::abcd")).toEqual(a);
  const other = await edge("2600::abcd", { asn: 64501 });
  expect(other.address_tag).toEqual(a.address_tag);
  expect(other.operator_tag).not.toEqual(a.operator_tag);
  const changed = await edge("2600::abcd:1");
  expect(changed.address_tag).not.toEqual(a.address_tag);
  expect(changed.operator_tag).toEqual(a.operator_tag);
  const v4 = await edge("8.8.8.8");
  expect(v4.address_tag).toMatch(/^[0-9a-f]{64}$/);
  expect(v4.address_tag).not.toEqual(a.address_tag);
  const empty = { address_tag: null, operator_tag: null };
  expect(await edge(null, {extra: {"X-Forwarded-For": "8.8.8.8"}})).toEqual(empty);
  expect(await edge("245.0.0.2", {extra: {"CF-Connecting-IPv6": "2600::abcd"}})).toEqual(empty);
  expect(await edge("2600::abcd", {trusted: false})).toEqual(empty);
  expect(await edge("2600::abcd", {site: origin})).toEqual(empty);
  expect(await edge("2600::abcd", {site: "https://localhost"})).toEqual(empty);
  for (const invalid of ["", "127.0.0.1", "::1", "10.0.1.1", "240.0.0.12", "not-ip", "8.8.8.8,8.8.4.4"]) {
    expect(await edge(invalid)).toEqual(empty);
  }
});

test("fails closed without key, database, exact Origin, or HTTPS outside loopback", async () => {
  const { default: worker } = await import("../worker/index");
  await issue();
  const site = "https://study.test";
  const makeRequest = (url: string, includeOrigin = true) => new Request(url + "/v1/visits", {
    method: "POST", headers: { ...(includeOrigin ? {Origin: url} : {}), "Content-Type":"application/json" },
    body: JSON.stringify(payload()),
  });
  const env = { DB: db, STUDY_KEY: studyKey, ASSETS: {fetch} };
  for (const bad of [{DB: undefined}, {STUDY_KEY: undefined}, {STUDY_KEY: "z".repeat(64)}]) {
    const reply = await worker.fetch(makeRequest(site), { ...env, ...bad } as typeof env);
    expect(reply.status).toBe(503);
    expect(await reply.json()).toEqual({ error: "unavailable" });
  }
  expect((await worker.fetch(makeRequest(site, false), env)).status).toBe(403);
  expect((await worker.fetch(makeRequest("http://study.test"), env)).status).toBe(403);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("a non-loopback hostname requires HTTPS, and missing assets disable intake", async () => {
  const { default: worker } = await import("../worker/index");
  const env = { DB: db, STUDY_KEY: studyKey, ASSETS: {fetch} };
  const site = "http://127.study.test";
  const request = new Request(site + "/v1/visits", {
    method: "POST", headers: {Origin: site, "Content-Type":"application/json"}, body: JSON.stringify(payload()),
  });
  await issue();
  expect((await worker.fetch(request, env)).status).toBe(403);
  const secure = new Request(origin + "/v1/visits", {
    method: "POST", headers: {Origin: origin, "Content-Type":"application/json"}, body: JSON.stringify(payload()),
  });
  expect((await worker.fetch(secure, { ...env, ASSETS: undefined! })).status).toBe(503);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("a streamed body cannot exceed the byte cap even without a Content-Length", async () => {
  const { default: worker } = await import("../worker/index");
  await issue();
  const request = new Request(origin + "/v1/visits", {
    method: "POST", headers: {Origin: origin, "Content-Type":"application/json"},
    body: new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(JSON.stringify(payload()).padEnd(8192, " ")));
        controller.enqueue(new TextEncoder().encode(" "));
        controller.close();
      },
    }),
    duplex: "half",
  } as RequestInit);
  expect((await worker.fetch(request, { DB: db, STUDY_KEY: studyKey, ASSETS: {fetch} })).status).toBe(413);
  expect(await counts()).toEqual([1, 0, 0, 0, 0]);
});

test("an incomplete visit cannot silently disappear from the export or outlive the queue", async () => {
  await issue();
  const { receipt } = await (await send()).json() as {receipt:string};
  await db.prepare("DELETE FROM quality").run();
  await expect(snapshotIntake(db)).rejects.toThrow();
  expect((await expireIntake(db)).expired).toEqual([{ digest: digest(code), receipt }]);
  expect(await counts()).toEqual([0, 0, 0, 0, 0]);
});

test("an invalid port cannot start a server, and a fresh server starts with an empty queue", async () => {
  await expect(startParticipant({ studyKey, port: -1 })).rejects.toThrow("Invalid port");
  const app = await startParticipant({ studyKey });
  const port = Number(new URL(app.url).port);
  try {
    await app.db.prepare("INSERT INTO tickets VALUES (?, ?, ?)").bind(digest(code), 1, 2).run();
    await expect(startParticipant({ studyKey, port })).rejects.toThrow();
  } finally {
    await app.close();
  }
  const fresh = await startParticipant({ studyKey, port });
  try {
    expect(await fresh.db.prepare("SELECT count(*) AS n FROM tickets").first("n")).toBe(0);
  } finally {
    await fresh.close();
  }
});
