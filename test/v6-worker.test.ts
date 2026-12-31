import { createHash, createHmac, randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";
import { Miniflare, Log, LogLevel } from "miniflare";
import { release } from "../ops/bundle-v6.mjs";
import { verifyPublic } from "../ops/verify-v6.mjs";
import { fields, stores } from "../web/v6/types";

const host = "fieldbook-v6.example.workers.dev", origin = "https://" + host;
const key = randomBytes(32), nonce = randomBytes(16).toString("hex");
const ticket = randomBytes(16).toString("hex");
const client = randomBytes(32).toString("hex");
const digest = (code: string) => createHash("sha256")
  .update(JSON.stringify(["fieldbook-v6-ticket",nonce,code])).digest("hex");
const tag = (...data: unknown[]) => createHmac("sha256",key)
  .update(JSON.stringify(["fieldbook-v6",nonce,...data])).digest("hex");
const now = () => Math.floor(Date.now()/1000);
let mf: Miniflare, build: string, installation: string;
let db: Awaited<ReturnType<Miniflare["getD1Database"]>>;
const tables = ["tickets","redemptions","evidence","quality","consents"];
const headers = {Origin:origin,"Content-Type":"application/json"};
const post = (body: unknown, path="/v6/visits", change={}) =>
  mf.dispatchFetch(origin+path,{method:"POST", headers:{...headers,...change},
    body:typeof body==="string"?body:JSON.stringify(body)});
const check = () => post({ticket},"/v6/check");

function data() {
  return {ticket, build, consent:{revision:"study-v6", accepted:true, androidMajor:true},
    quality:{marker:"fresh",phase:"complete",storage:Object.fromEntries(stores.map(k=>[k,"empty"]))},
    observation:{version:6,fields:Object.fromEntries(fields.map(k=>[k,{status:"available",token:client}]))}};
}
function issue(change={},code=ticket) {
  const ticketRow = {digest:digest(code), nonce, build, binding:tag("binding",build,installation),
    valid_from:now()-10, valid_until:now()+600, marker:"fresh", android:1, limited:0, revoked_at:null,...change};
  return db.prepare("INSERT INTO tickets VALUES(?,?,?,?,?,?,?,?,?,?)").bind(...Object.values(ticketRow)).run();
}

beforeAll(async()=>{
  const bundle=await release(host);
  build=bundle.build;
  mf=new Miniflare({host:"127.0.0.1",port:0,cf:false,logRequests:false,log:new Log(LogLevel.NONE),
    enableDevRegistry:false,unsafeLocalExplorer:false,telemetry:{enabled:false},
    workers:[{config:{name:"v6-local",compatibilityDate:"2026-12-01",
      manifest:{mainModule:"index.mjs",modules:{"index.mjs":{type:"esm",contents:bundle.module}}},
      env:{V6_DB:{type:"d1",id:"isolated-v6"},V6_KEY:{type:"text",value:key.toString("hex")},
        V6_NONCE:{type:"text",value:nonce}}},
      dev:{outboundService:{type:"fetcher", handler:()=>{throw Error("Offline only");}}}}]});
  db=await mf.getD1Database("V6_DB");
  const schema=await readFile("worker/v6/migrations/0001.sql","utf8");
  await db.batch(schema.split(/;\s*\n\s*\n/).filter(s=>s.trim()).map(s=>db.prepare(s)));
  installation = (await db.prepare("SELECT installation FROM v6_intake").first<string>("installation"))!;
},20000);
afterEach(async()=>{if(db)await db.prepare("DELETE FROM tickets WHERE nonce=?").bind(nonce).run();});
afterAll(async()=>{await mf?.dispose();});

test("the dashboard transfer fits one line and verifies each participant asset byte for byte",async()=>{
  const bundle=await release(host);
  // A multi-line edit can indent the embedded markup, style sheet and SQL.
  expect(bundle.module.split(/[\r\n]/).length).toBe(1);
  const read=async(url:string)=>{
    const r=await mf.dispatchFetch(url);
    return new Response(await r.arrayBuffer(),{status:r.status,headers:Object.fromEntries(r.headers)});
  };
  expect(await verifyPublic(bundle,async (url,init)=>{
    expect(init).toMatchObject({method:"GET",redirect:"error",credentials:"omit"});
    expect(init.body).toBeUndefined();
    return read(url);
  })).toBe(15);
  // A matching release stamp alone cannot catch a modified asset.
  await expect(verifyPublic(bundle,async url=>{
    const r=await read(url);
    if(!url.endsWith(".css")) return r;
    return new Response((await r.text())+" ",{headers:r.headers});
  })).rejects.toThrow(/asset/);
  await expect(verifyPublic(bundle,async url=>{
    const r=await read(url);
    r.headers.set("Set-Cookie","unexpected=1");
    return r;
  })).rejects.toThrow(/state/);
  await expect(verifyPublic(bundle,async url=>{
    const r=await read(url);
    if (url.endsWith(".js")) r.headers.set("Content-Type","text/plain");
    return r;
  })).rejects.toThrow(/type/);
  await expect(verifyPublic(bundle,async url=>url.endsWith("/v4") ?
    new Response(null,{status:200}) : read(url))).rejects.toThrow(/route/);
});

test("the actual V6 build is deterministic and limited to the exact HTTPS origin and participant assets",async()=>{
  expect((await release(host)).module).toBe((await release(host)).module);
  for(const bad of ["*.example.workers.dev","localhost","https://"+host,host+"/v6",
                    "fieldbook-q7.nika-tchighladze.workers.dev"]){
    await expect(release(bad)).rejects.toThrow();
  }
  for(const url of ["http://"+host+"/v6","https://unrelated.example/v6",origin+"/v6?ticket",
                    ...["/","/v4","/v6/","/v6/issue","/v1/check","/v1/visits","/v6/report","/v6/delete"].map(p=>origin+p)]){
    expect((await mf.dispatchFetch(url)).status).toBe(404);
  }
  const page=await mf.dispatchFetch(origin+"/v6");
  expect(page.status).toBe(200);
  const html=await page.text();
  expect(html).toContain(build);
  expect(html).not.toMatch(/B01|B05|schedule.csv|measure-.*\.js|workers\.dev/);
  const assets=[...html.matchAll(/(?:src|href)="(\/v6\/assets\/[^"]+)"/g)].map(m=>m[1]);
  expect(assets).toHaveLength(2);
  for(const path of ["/v6",...assets]){
    const response=await mf.dispatchFetch(origin+path,{method:"HEAD"});
    expect(response.status).toBe(200);
    expect(response.headers.get("set-cookie")).toBeNull();
    expect(response.headers.get("accept-ch")).toBeNull();
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("content-security-policy")).toContain("connect-src 'self'");
    expect(await response.text()).toBe("");
  }
  expect((await post({},"/v6")).status).toBe(405);
});

test("validation is bounded, duplicate-safe and read-only until a winning visit",async()=>{
  expect((await check()).status).toBe(403);
  await issue();
  for(const path of ["/v6/check","/v6/visits"]){
    expect((await mf.dispatchFetch(origin+path)).status).toBe(405);
    expect((await post(data(),path,{Origin:"https://bad.example"})).status).toBe(403);
    expect((await post(data(),path,{"Content-Type":"text/plain"})).status).toBe(400);
    expect((await post("x".repeat(8200),path)).status).toBe(413);
    const stream=new ReadableStream({start(c){for(let i=0;i<9;i++)c.enqueue(new Uint8Array(1000));c.close();}});
    const streamed=await mf.dispatchFetch(origin+path,{method:"POST",headers,body:stream as any,duplex:"half"} as any);
    expect(streamed.status).toBe(413);
  }
  for(const extra of [JSON.stringify({ticket}).replace("{",'{"ticket":"unused",'),
                      JSON.stringify({ticket}).replace("{",'{"tick\\u0065t":"unused",'),
                      {ticket,foo:1},{ticket:"a".repeat(33)},{ticket:"Z".repeat(32)}]){
    expect((await post(extra,"/v6/check")).status).toBe(400);
  }
  for(let i=0;i<2;i++){
    expect(await (await check()).json()).toEqual({build,nonce,marker:"fresh",android:true,limited:false,expires:expect.any(Number)});
  }
  expect(await db.prepare("SELECT count(*) FROM redemptions").first("count(*)")).toBe(0);
});

test("reject inconsistent observation, consent, storage, release, phase and hidden values",async()=>{
  await issue();
  for(const change of [
    (v:any)=>v.quality.marker="reload", (v:any)=>v.quality.phase="module_timeout",
    (v:any)=>v.quality.storage.local="unexpected", (v:any)=>v.quality.storage.cookies="expected_marker_only",
    (v:any)=>v.quality.storage.indexedDB="unavailable", (v:any)=>delete v.quality.storage.cache,
    (v:any)=>v.consent.revision="study-v1", (v:any)=>v.consent.accepted=false,
    (v:any)=>v.consent.androidMajor=false,(v:any)=>v.build="f".repeat(64),
    (v:any)=>v.observation.version=1, (v:any)=>v.observation.fields.vendor.token="x".repeat(64),
    (v:any)=>v.observation.fields.androidMajor.status="blocked",
    (v:any)=>v.observation.fields.platform.extra="private-canary",
    (v:any)=>v.observation.fields.languages={status:"skipped"},
    (v:any)=>v.observation.fields.androidMajor={status:"skipped"},
    (v:any)=>v.observation.fields.timezone={status:"missing"},
    (v:any)=>v.slot="B01",(v:any)=>v.quality.ip="private-canary",
  ]){
    const body=data();change(body);
    const response=await post(body);
    expect([400,403]).toContain(response.status);
    expect(await response.text()).not.toContain("private-canary");
  }
  expect((await post(JSON.stringify(data()).replace('"depth":','"depth":{},"depth":'))).status).toBe(400);
  expect((await check()).status).toBe(200);
});

test("one atomic redemption, distinct keyed fields, cascade touches only its ticket",async()=>{
  await issue();
  const other=randomBytes(16).toString("hex");
  await issue({},other);
  const both=await Promise.all([post(data()),post(data())]);
  expect(both.map(r=>r.status).sort()).toEqual([201,409]);
  const success=await both.find(r=>r.status===201)!.json() as {receipt:string};
  expect(success).toEqual({receipt:expect.stringMatching(/^[0-9a-f]{32}$/)});
  expect((await check()).status).toBe(403);
  expect((await post(data())).status).toBe(409);
  const stored=JSON.parse((await db.prepare("SELECT observation FROM evidence").first<string>("observation"))!);
  for(const f of fields) expect(stored.fields[f]).toEqual({status:"available",token:tag("field",f,client)});
  const second=await post({...data(), ticket:other});
  expect(second.status).toBe(201);
  expect(await db.prepare("SELECT count(distinct observation) n FROM evidence").first("n")).toBe(1);
  for(const table of tables){
    const all=await db.prepare("SELECT * FROM "+table).all();
    expect(all.results).toHaveLength(2);
    expect(JSON.stringify(all.results)).not.toContain(ticket);
    expect(JSON.stringify(all.results)).not.toContain(client);
    expect(JSON.stringify(all.results)).not.toContain(key.toString("hex"));
  }
  await db.prepare("DELETE FROM tickets WHERE digest=? AND nonce=?").bind(digest(ticket),nonce).run();
  for(const table of tables)expect(await db.prepare("SELECT count(*) n FROM "+table).first("n")).toBe(1);
  expect(await db.prepare("SELECT digest FROM tickets").first("digest")).toBe(digest(other));
});

test("child rejection rolls back the entire batch",async()=>{
  await issue();
  await db.prepare("CREATE TRIGGER failed BEFORE INSERT ON consents BEGIN SELECT RAISE(ABORT, 'rejected'); END").run();
  try {
    expect((await post(data())).status).toBe(503);
    for(const t of tables.slice(1))expect(await db.prepare("SELECT count(*) n FROM "+t).first("n")).toBe(0);
    expect((await check()).status).toBe(200);
  } finally {await db.prepare("DROP TRIGGER failed").run();}
});

test("a ticket needs a binding to this specific intake, even with the same key and build",async()=>{
  await issue({binding:tag("binding",build)});
  expect((await check()).status).toBe(403);
  expect((await post(data())).status).toBe(403);
  await db.prepare("DELETE FROM tickets WHERE digest=?").bind(digest(ticket)).run();
  await issue({binding:tag("binding",build,randomBytes(16).toString("hex"))});
  expect((await check()).status).toBe(403);
  expect((await post(data())).status).toBe(403);
});

test("no expired, future, revoked, cross-panel, mixed-build or rotated-key ticket can redeem",async()=>{
  for(const invalid of [{valid_until:now()-1},{valid_from:now()+60},{revoked_at:now()},
                        {binding:"f".repeat(64)},{nonce:"e".repeat(32)},{build:"1".repeat(64)}]){
    await issue(invalid);
    expect((await check()).status).toBe(403);
    expect((await post(data())).status).toBe(403);
    await db.prepare("DELETE FROM tickets WHERE digest=?").bind(digest(ticket)).run();
  }
  await expect(issue({valid_until:now()+901})).rejects.toThrow();
});

test("limited Safari reload enforces marker and optional skip",async()=>{
  await issue({android:0,limited:1,marker:"reload"});
  const v:any=data();
  v.quality.storage.cookies="expected_marker_only";
  v.quality.marker="reload";
  v.quality.storage.cache="unavailable";
  expect((await post(v)).status).toBe(403);
  v.consent.androidMajor=false;
  v.observation.fields.androidMajor={status:"skipped"};
  expect((await post(v)).status).toBe(201);
});
