import { createHash, randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import { beforeAll, afterAll, afterEach, test, expect, vi } from "vitest";
import { Miniflare, Log, LogLevel } from "miniflare";
import { bundleLab } from "../ops/bundle-lab.mjs";

const host = "demo.fieldbook.workers.dev";
const origin = "https://" + host;
const code = "0123456789abcdef".repeat(2);
const digest = createHash("sha256").update(code).digest("hex");
let mf: Miniflare;
let db: Awaited<ReturnType<Miniflare["getD1Database"]>>;
const now = () => Math.floor(Date.now()/1000);
const post = (body: unknown, path = "/v1/check", extra: Record<string, string> = {}) =>
  mf.dispatchFetch(origin + path, {method:"POST", headers: {Origin:origin,"Content-Type":"application/json",...extra},body:JSON.stringify(body)});
const check = () => post({ticket:code});
const enroll = (from=now()-60,until=now()+600) => db.prepare("INSERT INTO tickets VALUES (?,?,?)").bind(digest,from,until).run();
const data = {ticket:code,consent:{revision:"study-v1",accepted:true,canvas:false},freshness:"fresh",
  observation:{version:1, groups:[...Array(4).fill({status:"blocked"}),{status:"skipped"}]}};
beforeAll(async () => {
  const source = await bundleLab(host);
  const secret = randomBytes(32).toString("hex");
  mf = new Miniflare({
    host:"127.0.0.1",port:0,cf:false,logRequests:false,log:new Log(LogLevel.NONE),
    enableDevRegistry:false,unsafeLocalExplorer:false,telemetry:{enabled:false},
    workers:[{config:{name:"device-lab",compatibilityDate:"2026-12-01",
      manifest:{mainModule:"index.mjs",modules:{"index.mjs":{type:"esm",contents:source}}},
      env:{DB:{type:"d1",id:"isolated"},STUDY_KEY:{type:"text",value:secret}}},
      dev:{outboundService:{type:"fetcher", handler:()=>{throw Error("Offline only");}}}}]
  });
  db = await mf.getD1Database("DB");
  await db.batch((await readFile("worker/migrations/0001.sql","utf8")).split(";").filter(s=>s.trim()).map(s=>db.prepare(s)));
}, 15000);
afterEach(async()=>{ await db?.prepare("DELETE FROM tickets").run(); });
afterAll(async()=>{ await mf?.dispose(); });
test("private lab is pinned to the canonical HTTPS host, with only the lab participant assets",async()=>{
  const response=await mf.dispatchFetch(origin+"/");
  expect(response.status).toBe(200);
  expect(response.headers.get("X-Robots-Tag")).toContain("noindex");
  expect(response.headers.get("Cache-Control")).toContain("no-store");
  expect(response.headers.get("Content-Security-Policy")).toContain("connect-src 'self'");
  expect(response.headers.has("Set-Cookie")).toBe(false);
  const html=await response.text();
  expect(html).toContain("Fieldbook device lab");
  expect(html).not.toMatch(/Local rehearsal|operator console/i);
  const scripts=[...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map(x=>x[1]);
  expect(scripts).toHaveLength(2);
  for(const path of scripts) {
    const asset=await mf.dispatchFetch(origin+path);
    expect(asset.status).toBe(200);
    expect(asset.headers.get("Content-Type")).toContain(path.endsWith(".js")?"javascript":"css");
    if(path.endsWith(".js")){
      const bundle=await asset.text();
      expect(bundle).toContain("/v1/check");
      const measure=bundle.match(/measure-[a-zA-Z0-9_-]+\.js/)?.[0];
      expect(measure).toBeDefined();
      expect((await mf.dispatchFetch(origin+"/assets/"+measure)).status).toBe(200);
    }
  }
  for(const url of ["http://"+host+"/","https://other.fieldbook.workers.dev/",origin+"/operator",origin+"/?unexpected=1",origin+"/assets/index-unknown.js"]) {
    expect((await mf.dispatchFetch(url)).status).toBeGreaterThanOrEqual(400);
  }
});
test("a precheck is read-only, bounded, exact schema, same origin and available only for valid lab tickets",async()=>{
  expect((await check()).status).toBe(403);
  await enroll();
  expect((await post({ticket: code,extra:1})).status).toBe(400);
  expect((await post({ticket:"junk"})).status).toBe(400);
  expect((await post({ticket:"a".repeat(9000)})).status).toBe(413);
  expect((await post({ticket:code},undefined,{Origin:"https://unrelated.example"})).status).toBe(403);
  expect((await post({ticket:code},undefined,{"Content-Type":"text/plain"})).status).toBe(400);
  expect((await mf.dispatchFetch(origin+"/v1/check")).status).toBe(405);
  for(let i=0;i<2;i++){
    const r=await check();
    expect(r.status).toBe(204);
    expect(r.headers.has("Set-Cookie")).toBe(false);
    expect(await r.text()).toBe("");
  }
  expect(await db.prepare("SELECT COUNT(*) AS n FROM redemptions").first("n")).toBe(0);
});
test("a successful check still requires consent and atomic redemption, removal clears all data",async()=>{
  await enroll();
  expect((await check()).status).toBe(204);
  expect((await post({...data,consent:{...data.consent,accepted:false}},"/v1/visits")).status).toBe(403);
  const replies=await Promise.all([post(data,"/v1/visits"),post(data,"/v1/visits")]);
  expect(replies.map(r=>r.status).sort()).toEqual([201,409]);
  const success=replies.find(r=>r.status===201)!;
  expect(await success.json()).toEqual({receipt:expect.stringMatching(/^[0-9a-f]{32}$/)});
  expect((await check()).status).toBe(403);
  await db.prepare("DELETE FROM tickets WHERE digest=?").bind(digest).run();
  for(const table of ["tickets","redemptions","quality","evidence","consents"])
    expect(await db.prepare("SELECT COUNT(*) AS n FROM "+table).first("n")).toBe(0);
});
test.each([[-120,-1],[3600,7200]])("invalid issuance window %i to %i rejects both paths",async(a,b)=>{
  await enroll(now()+a,now()+b);
  expect((await check()).status).toBe(403);
  expect((await post(data,"/v1/visits")).status).toBe(403);
});
test.each(["", "example.com", "a.b.workers.dev/c", "https://a.b.workers.dev", "x.*.workers.dev"])("rejects a broad or invalid deployment host %s",async invalid=>{
  await expect(bundleLab(invalid)).rejects.toThrow(/host/i);
});
test("bundling the hosted lab keeps runtime secrets out of the module and public assets", async () => {
  const sentinel = randomBytes(32).toString("hex");
  vi.stubEnv("STUDY_KEY", sentinel);
  vi.stubEnv("VITE_STUDY_KEY", sentinel);
  try {
    const source = await bundleLab(host);
    expect(source.includes(sentinel)).toBe(false);
    expect(source).toContain("STUDY_KEY");
    expect(source).not.toContain("Copy issue SQL");
    expect(source).not.toContain("DELETE FROM tickets");
  } finally {
    vi.unstubAllEnvs();
  }
});
