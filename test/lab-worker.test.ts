import { createHash, createHmac, randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import { beforeAll, afterAll, afterEach, test, expect, vi } from "vitest";
import { Miniflare, Log, LogLevel } from "miniflare";
import { bundleLab } from "../ops/bundle-lab.mjs";

const host = "demo.fieldbook.workers.dev";
const origin = "https://" + host;
const code = "0123456789abcdef".repeat(2);
const digest = createHash("sha256").update(code).digest("hex");
const secret = randomBytes(32).toString("hex");
let mf: Miniflare;
let db: Awaited<ReturnType<Miniflare["getD1Database"]>>;
const now = () => Math.floor(Date.now()/1000);
const post = (body: unknown, path = "/v1/check", extra: Record<string, string> = {}) =>
  mf.dispatchFetch(origin + path, {method:"POST", headers: {Origin:origin,"Content-Type":"application/json",...extra},body:JSON.stringify(body)});
const check = () => post({ticket:code});
const enroll = (from=now()-60,until=now()+600) => db.prepare("INSERT INTO tickets VALUES (?,?,?)").bind(digest,from,until).run();
const data = {ticket:code,consent:{revision:"study-v1",accepted:true,canvas:false},freshness:"fresh",
  observation:{version:1, groups:[...Array(4).fill({status:"blocked"}),{status:"skipped"}]}};
// Equal client tags make accidental reuse of any of the three HMAC domains visible.
const available = {status:"available", token:"7".repeat(64)};
const split = {
  ...data, consent:{...data.consent, displayParts:true},
  observation:{version:1, groups:[{status:"blocked"}, available, ...data.observation.groups.slice(2)],
    displayParts:{resolution:available, depth:available}},
};
const keyed = (domain:string) => ({
  status:"available",
  token:createHmac("sha256",Buffer.from(secret,"hex")).update(`fieldbook:v1:${domain}\0${available.token}`).digest("hex"),
});
async function removeAndCheck() {
  await db.prepare("DELETE FROM tickets WHERE digest=?").bind(digest).run();
  for(const table of ["tickets","redemptions","quality","evidence","consents"])
    expect(await db.prepare("SELECT COUNT(*) AS n FROM "+table).first("n")).toBe(0);
}
beforeAll(async () => {
  const source = await bundleLab(host);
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
test("V4 serves just the consented single-visit page and approved assets", async()=>{
  for (const path of ["/v4","/v4/"]) {
    const response = await mf.dispatchFetch(origin + path);
    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toContain("text/html");
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(response.headers.get("Set-Cookie")).toBeNull();
    expect(response.headers.get("Content-Security-Policy")).toContain("connect-src 'self'");
    const html=await response.text();
    expect(html).toContain("Safari study");
    expect(html).toContain("V4");
    expect(html).not.toMatch(/id="(?:parts|canvas)"|T1A-0|[a-f0-9]{32}|operator code|measure-[a-zA-Z0-9_-]+\.js/);
    const paths=[...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map(m=>m[1]);
    expect(paths).toHaveLength(2);
    for (const asset of paths) expect((await mf.dispatchFetch(origin+asset)).status).toBe(200);
  }
  for(const path of ["/v4?code=example","/v4/admin","/v4/audit","/v4/records","/v4/report"])
    expect((await mf.dispatchFetch(origin+path)).status).toBe(404);
  expect((await mf.dispatchFetch(origin+"/v4",{method:"POST"})).status).toBe(405);
});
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
  expect((await post(split,"/v1/visits")).status).toBe(409);
  const observation = await db.prepare("SELECT observation FROM evidence").first<string>("observation");
  expect(JSON.parse(observation!)).toEqual(data.observation);
  expect((await check()).status).toBe(403);
  await removeAndCheck();
});
test("only a receipt leaves the lab, and each consented display part is rekeyed separately",async()=>{
  await enroll();
  const response = await post(split,"/v1/visits");
  expect(response.status).toBe(201);
  const body = await response.json() as {receipt:string};
  expect(body).toEqual({receipt:expect.stringMatching(/^[0-9a-f]{32}$/)});
  const row = await db.prepare("SELECT receipt, observation FROM evidence").first<{receipt:string,observation:string}>();
  expect(row!.receipt).toBe(body.receipt);
  expect(JSON.parse(row!.observation)).toEqual({
    version:1, groups:[{status:"blocked"},keyed("group:display"),{status:"blocked"},{status:"blocked"},{status:"skipped"}],
    displayParts:{resolution:keyed("display:resolution"),depth:keyed("display:depth")},
  });
  expect(await db.prepare("SELECT * FROM consents").first()).toEqual({receipt:body.receipt, revision:"study-v1", canvas:0});
});
test("unavailable depth preserves resolution, replay cannot replace evidence and ticket deletion clears it",async()=>{
  await enroll();
  const displayParts = {resolution:available,depth:{status:"unsupported"}};
  const partial = {...split,observation:{...data.observation,displayParts}};
  expect((await post(partial,"/v1/visits")).status).toBe(201);
  expect((await check()).status).toBe(403);
  for(const replay of [split,data]){
    const response = await post(replay,"/v1/visits");
    expect(response.status).toBe(409);
    expect(await response.json()).toEqual({error:"consumed"});
  }
  const rows = await db.prepare(`SELECT
    json_extract(observation,'$.displayParts.resolution.status') AS resolution,
    json_extract(observation,'$.displayParts.resolution.token') AS resolution_token,
    json_extract(observation,'$.displayParts.depth.status') AS depth,
    json_type(observation,'$.displayParts.depth.token') AS depth_token FROM evidence`).all();
  expect(rows.results).toEqual([{resolution:"available",resolution_token:keyed("display:resolution").token,
    depth:"unsupported",depth_token:null}]);
  await removeAndCheck();
});
test("display parts require matching explicit consent without weakening ticket, study or drawing checks",async()=>{
  expect((await post(split,"/v1/visits")).status).toBe(403);
  await enroll();
  expect((await post(split,"/v1/visits",{Origin:"https://other.example"})).status).toBe(403);
  expect((await post(split,"/v1/visits",{"Content-Type":"text/plain"})).status).toBe(400);
  expect((await post({...split,ticket:"a".repeat(8192)},"/v1/visits")).status).toBe(413);
  const {consent, observation} = split;
  for(const body of [
    {...split, ticket:code + "a".repeat(64)},
    {...split, consent:{...consent,accepted:false}},
    {...split, consent:{...consent,revision:"study-v2"}},
    {...split, consent:{...consent,displayParts:false}},
    {...split, consent:{...consent,displayParts:1}},
    {...data, consent:{...data.consent,displayParts:false}},
    {...split, observation:{...observation,groups:[...observation.groups.slice(0,4),available]}},
  ]) {
    const response = await post(body,"/v1/visits");
    expect(response.status).toBe(403);
    expect(await response.json()).toEqual({error:"forbidden"});
  }
  expect((await check()).status).toBe(204);
  expect((await post(split,"/v1/visits")).status).toBe(201);
});
test("the display extension accepts only two exact non-skipped groups and no raw settings or booking secret",async()=>{
  await enroll();
  const {consent, observation} = split;
  const parts = observation.displayParts;
  const malformed = [
    null, {status:"skipped"}, {status:"unknown"}, {status:"available"}, {status:"blocked",token:available.token},
    {...available,token:"A".repeat(64)}, {...available,token:"1".repeat(63)}, {...available,raw:24},
  ];
  for(const body of [
    {...split,consent:data.consent},
    {...data,consent},
    {...split,bookingKey:"a".repeat(64)},
    {...split,consent:{...consent,extra:true}},
    {...split,observation:{...observation,raw:[390,844]}},
    {...split,observation:{...observation,groups:observation.groups.slice(0,4)}},
    ...[
      null, [available,available], {resolution:available}, {depth:available}, {...parts,raw:24},
      ...malformed.flatMap(group=>[{...parts,resolution:group},{...parts,depth:group}]),
    ].map(displayParts=>({...split,observation:{...observation,displayParts}})),
  ]) {
    const response = await post(body,"/v1/visits");
    expect(response.status).toBe(400);
    expect(await response.json()).toEqual({error:"invalid"});
  }
  expect((await check()).status).toBe(204);
  expect((await post(split,"/v1/visits")).status).toBe(201);
});
test.each([[-120,-1],[3600,7200]])("invalid issuance window %i to %i rejects both paths",async(a,b)=>{
  await enroll(now()+a,now()+b);
  expect((await check()).status).toBe(403);
  expect((await post(data,"/v1/visits")).status).toBe(403);
  expect((await post(split,"/v1/visits")).status).toBe(403);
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
