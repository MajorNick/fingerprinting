import { setTimeout as realTimeout } from "node:timers";
import { createHash, randomBytes } from "node:crypto";
import { beforeEach, afterEach, expect, test, vi } from "vitest";
import { measure as legacy } from "../web/measure";
import { collect, visit, type Options } from "../web/v6/collect";
import { marker, removeMarker } from "../web/v6/preflight";
import { fields, type Observation } from "../web/v6/types";

const ticket = randomBytes(16).toString("hex");
const build = randomBytes(32).toString("hex");
const nonce = randomBytes(16).toString("hex");
const receipt = randomBytes(16).toString("hex");
const consent = { revision: "study-v6", accepted: true, androidMajor: true } as const;
const expires = () => Math.floor(Date.now()/1000)+300;
const baseline = {build, nonce, marker:"fresh", android:true, limited:false};
let cookies = "", writes: string[] = [], reads: string[] = [];
let api: Record<string, unknown>;
let hint = vi.fn(async (_keys: string[]): Promise<object> => ({platformVersion:"14.0.0", model:"unused"}));
const attrs = "; Path=/; Secure; SameSite=Strict";
const controller = () => new AbortController();
const options = (overrides: Partial<Options> = {}): Options => ({
  build, android:true, signal:controller().signal, confirmLimited:async()=>false,
  onMarker:()=>{}, onSending:()=>{}, ...overrides,
});

function server(overrides: Record<string, unknown> = {}, status=200) {
  const requests: {path: string, body: any}[] = [];
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    requests.push({path, body:JSON.parse(init.body as string)});
    if (path === "/v6/check") return Response.json({...baseline, expires:expires(), ...overrides}, {status});
    return Response.json({receipt}, {status:201});
  });
  return requests;
}

beforeEach(() => {
  cookies = ""; writes = []; reads = [];
  hint = vi.fn(async (_keys:string[]):Promise<object> => ({platformVersion:"14.0.0", model:"private-canary"}));
  api = {get platform(){reads.push("platform");return "test";}, vendor:"", maxTouchPoints:0,
    hardwareConcurrency:8, languages:["EN-GB","EN"], serviceWorker:{controller:null, getRegistrations:async()=>[]},
    userAgentData:{platform:"Android",getHighEntropyValues:hint}};
  vi.stubGlobal("navigator",api);
  vi.stubGlobal("screen",{get width(){reads.push("width"); return 600;},height:400,colorDepth:24});
  vi.stubGlobal("document",{
    get cookie(){reads.push("cookie");return cookies;},
    set cookie(value:string){writes.push(value);cookies=value.includes("Max-Age=0")?"":value.split(";")[0];},
  });
  vi.stubGlobal("localStorage",{length:0});
  vi.stubGlobal("sessionStorage",{length:0});
  vi.stubGlobal("indexedDB",{databases:async()=>[]});
  vi.stubGlobal("caches",{keys:async()=>[]});
});

afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers();vi.restoreAllMocks();});

test("no storage or measurement on bad format, cancelled, failed check, mismatched release or consent",async()=>{
  const abort=controller();abort.abort();
  const no = server();
  const onChecks=vi.fn();
  await expect(visit(ticket,{...consent,accepted:false} as any,options({onChecks}))).rejects.toThrow();
  await expect(visit(ticket.toUpperCase()+"x",consent,options({onChecks}))).rejects.toThrow();
  await expect(visit(ticket,consent,options({signal:abort.signal,onChecks}))).rejects.toThrow();
  expect(no).toHaveLength(0);
  for(const profile of [{expires:0},{build:"e".repeat(64)},{nonce:"oops"},{android:false},{other:true},{}]){
    const calls=server(profile,Object.keys(profile).length?200:403);
    await expect(visit(ticket,consent,options({onChecks}))).rejects.toThrow();
    expect(calls).toEqual([{path:"/v6/check",body:{ticket}}]);
  }
  expect(onChecks).not.toHaveBeenCalled();
  expect([...reads,...writes]).toEqual([]);
});

test("a single sorted reading per component, a single narrow hint, panel-local tags, no raw values",async()=>{
  const requests=server();
  expect((await visit(ticket,consent,options())).receipt).toBe(receipt);
  expect(writes).toEqual([marker+attrs]);
  expect(reads.filter(k=>k==="width")).toHaveLength(1);
  expect(reads.filter(k=>k==="platform")).toHaveLength(1);
  expect(hint.mock.calls).toEqual([[["platformVersion"]]]);
  expect(requests.map(r=>r.path)).toEqual(["/v6/check","/v6/visits"]);
  const body=requests[1].body;
  expect(Object.keys(body.observation.fields)).toHaveLength(9);
  for(const [field,value] of Object.entries({resolution:[400,600],vendor:"",touch:0,languages:["en-gb","en"],androidMajor:"14"})){
    const digest=createHash("sha256").update(JSON.stringify(["fieldbook-v6",nonce,field,value])).digest("hex");
    expect(body.observation.fields[field]).toEqual({status:"available",token:digest});
  }
  expect(JSON.stringify(body)).not.toMatch(/private-canary|14\.0\.0|EN-GB/);
  expect(body.quality).toEqual({marker:"fresh",phase:"complete",storage:{cookies:"empty",local:"empty",session:"empty",
    indexedDB:"empty",cache:"empty",serviceWorker:"empty"}});
  expect(removeMarker(false)).toBe(false);
  expect(removeMarker(true)).toBe(true);
  expect(cookies).toBe("");
});

test("legacy equivalence agrees with paired components on fabricated values, including rotation",async()=>{
  const old=[], current: Observation["fields"][]=[];
  for(const [width,height,depth] of [[400,600,24],[600,400,24],[400,600,16],[300,600,24]]){
    vi.stubGlobal("screen",{width,height,colorDepth:depth});
    old.push((await legacy({accepted:true,revision:"study-v1",canvas:false})).groups);
    current.push((await collect(nonce,false,controller().signal)).observation.fields);
  }
  for(let i=0;i<4;i++) for(let j=0;j<4;j++) for(let g=0;g<4;g++){
    const same=fields.slice(g*2,g*2+2).every(k=>JSON.stringify(current[i][k])===JSON.stringify(current[j][k]));
    expect(same).toBe(JSON.stringify(old[i][g])===JSON.stringify(old[j][g]));
  }
  expect(hint).not.toHaveBeenCalled();
});

test.each(["", "0", "0.1", "15.", "13.2a", " 14", "-4", "9007199254740992", 14, undefined])(
  "unusable optional version %s never receives a token",async platformVersion=>{
    hint.mockResolvedValue({platformVersion});
    const part=(await collect(nonce,true,controller().signal)).observation.fields.androidMajor;
    expect(part).toEqual({status:"absent"});
  });

test("blocked getter, missing or disallowed hint, optional refusal leave other evidence intact",async()=>{
  Object.defineProperty(api,"vendor",{get(){throw new DOMException("private-canary","SecurityError");}});
  hint.mockRejectedValueOnce(new DOMException("denied","NotAllowedError"));
  const blocked=(await collect(nonce,true,controller().signal)).observation.fields;
  expect(blocked.vendor).toEqual({status:"blocked"});
  expect(blocked.platform.status).toBe("available");
  expect(blocked.androidMajor).toEqual({status:"blocked"});
  for(const value of [undefined,{platform:"Other",getHighEntropyValues:hint},{platform:"Android"}]){
    api.userAgentData=value;
    expect((await collect(nonce,true,controller().signal)).observation.fields.androidMajor.status).toBe("unsupported");
  }
  Object.defineProperty(api,"userAgentData",{get(){throw new Error("must stay unread");}});
  const requests=server();
  await visit(ticket,{...consent,androidMajor:false},options());
  expect(requests[1].body.observation.fields.androidMajor).toEqual({status:"skipped"});
  expect(hint).toHaveBeenCalledTimes(1);
});

test.each(["blocked","unsupported","absent","available","skipped"])(
  "on-time %s major only warns locally for unavailable requested readings",async status=>{
    if(status==="blocked") hint.mockRejectedValueOnce(new DOMException("private-canary","NotAllowedError"));
    if(status==="unsupported") api.userAgentData=undefined;
    if(status==="absent") hint.mockResolvedValueOnce({});
    const requests=server();
    const result=await visit(ticket,{...consent,androidMajor:status!=="skipped"},options());
    const body=requests[1].body;
    expect(body.observation.fields.androidMajor.status).toBe(status);
    expect(body.quality.phase).toBe("complete");
    expect(Object.keys(body).sort()).toEqual(["build","consent","observation","quality","ticket"]);
    expect(result.unavailable).toBe(status!=="available" && status!=="skipped");
    expect(hint).toHaveBeenCalledTimes(["skipped","unsupported"].includes(status)?0:1);
  });

test("a blocked basic reading still warns when the major is skipped",async()=>{
  Object.defineProperty(api,"vendor",{get(){throw new DOMException("private-canary","SecurityError");}});
  server();
  const result=await visit(ticket,{...consent,androidMajor:false},options());
  expect(result.unavailable).toBe(true);
  expect(hint).not.toHaveBeenCalled();
});

test("missing reload marker and unavailable IndexedDB stop before measurement or submission",async()=>{
  vi.stubGlobal("indexedDB",{});
  const requests=server({marker:"reload",limited:true});
  const confirmLimited=vi.fn(async()=>true);
  const onChecks=vi.fn();
  await expect(visit(ticket,consent,options({confirmLimited,onChecks}))).rejects.toMatchObject({
    reason:"marker",checks:{cookies:"empty",indexedDB:"unavailable"},
  });
  expect(onChecks).toHaveBeenCalledOnce();
  expect(confirmLimited).not.toHaveBeenCalled();
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
  expect(reads).toEqual(["cookie"]);
  expect(writes).toEqual([]);
  expect(hint).not.toHaveBeenCalled();
});

test.each(["first","second"])("marker and occupied storage on the %s inspection stop together",async stage=>{
  vi.stubGlobal("indexedDB",{});
  if(stage==="first") vi.stubGlobal("localStorage",{length:1});
  else cookies=marker;
  const requests=server({marker:"reload",limited:true});
  const confirmLimited=vi.fn(async()=>{
    cookies="";
    vi.stubGlobal("localStorage",{length:1});
    vi.stubGlobal("indexedDB",{databases:async()=>[]});
    return true;
  });
  await expect(visit(ticket,consent,options({confirmLimited}))).rejects.toMatchObject({
    reason:"marker",checks:{cookies:"empty",local:"unexpected",indexedDB:"unavailable"},
  });
  expect(confirmLimited).toHaveBeenCalledTimes(stage==="first"?0:1);
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
  expect(reads).toEqual(stage==="first"?["cookie"]:["cookie","cookie"]);
  expect(writes).toEqual([]);
  expect(hint).not.toHaveBeenCalled();
});

test("reload requires a sole, exact marker and never replaces it",async()=>{
  const requests=server({marker:"reload"});
  for(const existing of ["",marker+"2","other=1; "+marker,marker+"; "+marker]){
    cookies=existing;
    await expect(visit(ticket,consent,options())).rejects.toThrow();
    expect(removeMarker(true)).toBe(false);
  }
  cookies=marker;
  await visit(ticket,consent,options());
  expect(requests.at(-1)?.body.quality.storage.cookies).toBe("expected_marker_only");
  expect(writes).toHaveLength(0);
});

test.each(["cookie","localStorage","sessionStorage","indexedDB","caches","serviceWorker"])(
  "unexpected %s blocks even limited diagnostics before any write",async item=>{
    if(item==="cookie") cookies=marker;
    else if(item==="serviceWorker") api.serviceWorker={controller:{},getRegistrations:async()=>[]};
    else vi.stubGlobal(item,{length:1,keys:async()=>["private"],databases:async()=>[{}]});
    const requests=server({limited:true});
    await expect(visit(ticket,consent,options({confirmLimited:async()=>true}))).rejects.toThrow();
    expect(writes).toHaveLength(0);
    expect(reads).not.toContain("platform");
    expect(requests).toHaveLength(1);
});

test("unavailable storage is distinct from clean and needs an allowed profile and confirmation",async()=>{
  vi.stubGlobal("indexedDB",{});
  for(const [limited,confirm] of [[false,true],[true,false]]){
    server({limited});
    await expect(visit(ticket,consent,options({confirmLimited:async()=>confirm}))).rejects.toThrow();
  }
  expect(writes).toHaveLength(0);
  const requests=server({limited:true});
  await visit(ticket,consent,options({confirmLimited:async()=>true}));
  expect(requests[1].body.quality.storage.indexedDB).toBe("unavailable");
  vi.stubGlobal("document",{get cookie(){throw new Error("blocked");}});
  await expect(visit(ticket,consent,options({confirmLimited:async()=>true}))).rejects.toThrow();
});

test("stalled storage times out and never starts a strict visit",async()=>{
  vi.useFakeTimers();
  vi.stubGlobal("caches",{keys:()=>new Promise(()=>{})});
  const requests=server();
  const stopped=expect(visit(ticket,consent,options())).rejects.toThrow();
  await vi.advanceTimersByTimeAsync(2600);
  await stopped;
  expect(requests).toHaveLength(1);
  expect(writes).toHaveLength(0);
});

test("marker readback failure stops before measurement",async()=>{
  vi.stubGlobal("document",{get cookie(){return "";},set cookie(_v:string){}});
  const requests=server();
  await expect(visit(ticket,consent,options())).rejects.toThrow();
  expect(requests).toHaveLength(1);
  expect(reads).not.toContain("platform");
});

test("deadline covers import, preserves completed fields and freezes late promises",async()=>{
  const loaded = await import("../web/v6/measure");
  vi.useFakeTimers();
  const delayed = deferred<typeof loaded>();
  const sig=controller().signal;
  const pending=collect(nonce,true,sig,()=>delayed.promise);
  await vi.advanceTimersByTimeAsync(3001);
  expect((await pending).phase).toBe("module_timeout");
  delayed.resolve(loaded);
  await vi.advanceTimersByTimeAsync(10);
  expect(reads).toHaveLength(0);
  expect((await collect(nonce,true,sig,async()=>{throw Error();})).phase).toBe("module_error");
  const late=deferred<object>();
  hint.mockReturnValue(late.promise);
  const partial=collect(nonce,true,sig,async()=>loaded);
  await vi.advanceTimersByTimeAsync(100);
  await new Promise(resolve=>realTimeout(resolve, 25));
  await vi.advanceTimersByTimeAsync(3001);
  const result=await partial;
  expect(result.phase).toBe("reading_timeout");
  expect(result.observation.fields.platform.status).toBe("available");
  late.resolve({platformVersion:"14"});
  await vi.advanceTimersByTimeAsync(200);
  expect(result.observation.fields.androidMajor).toEqual({status:"timeout"});
});

test.each(["indexedDB","cache","serviceWorker"])("cancellation prevents reading the late %s list",async name=>{
  const abort=controller();
  const requests=server();
  const late=deferred<unknown[]>();
  const pendingList=vi.fn(()=>late.promise);
  if(name==="indexedDB") vi.stubGlobal("indexedDB",{databases:pendingList});
  if(name==="cache") vi.stubGlobal("caches",{keys:pendingList});
  if(name==="serviceWorker") api.serviceWorker={controller:null,getRegistrations:pendingList};
  const pending=visit(ticket,consent,options({signal:abort.signal}));
  await vi.waitFor(()=>expect(pendingList).toHaveBeenCalledOnce());
  abort.abort();
  await expect(pending).rejects.toThrow();
  const lengthRead=vi.fn();
  late.resolve(new Proxy([], {get(target,key){
    if(key==="length") lengthRead();
    return Reflect.get(target,key);
  }}));
  await new Promise(resolve=>realTimeout(resolve,0));
  expect(lengthRead).not.toHaveBeenCalled();
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
  expect(reads).toEqual(["cookie"]);
  expect(writes).toEqual([]);
});

test("cancellation prevents reading a late Android hint or delivering an observation",async()=>{
  const abort=controller();
  const requests=server();
  const late=deferred<object>();
  hint.mockReturnValueOnce(late.promise);
  const pending=visit(ticket,consent,options({signal:abort.signal}));
  await vi.waitFor(()=>expect(hint).toHaveBeenCalledOnce());
  abort.abort();
  await expect(pending).rejects.toThrow();
  const readVersion=vi.fn(()=>"14");
  late.resolve(Object.defineProperty({},"platformVersion",{get:readVersion}));
  await new Promise(resolve=>realTimeout(resolve,0));
  expect(readVersion).not.toHaveBeenCalled();
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
});

test("cancellation after marker write prevents late delivery",async()=>{
  const signal=controller();
  const requests=server();
  await expect(visit(ticket,consent,options({signal:signal.signal,onMarker:()=>signal.abort()}))).rejects.toThrow();
  expect(reads).toEqual(["cookie","cookie","cookie"]);
  expect(hint).not.toHaveBeenCalled();
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
});

function deferred<T>() {
  let resolve!: (v:T)=>void;
  const promise=new Promise<T>(r=>{resolve=r;});
  return {resolve,promise};
}

test("limited confirmation cannot cover newly occupied storage or upgrade missing checks", async () => {
  vi.stubGlobal("indexedDB", {});
  const requests = server({limited:true});
  const changed = options({confirmLimited:async () => {
    vi.stubGlobal("sessionStorage", {length:1});
    return true;
  }});
  await expect(visit(ticket, consent, changed)).rejects.toThrow();
  expect(writes).toEqual([]);
  expect(reads).not.toContain("platform");
  expect(requests).toHaveLength(1);
  vi.stubGlobal("sessionStorage", {length:0});
  await visit(ticket, consent, options({confirmLimited:async () => {
    vi.stubGlobal("indexedDB", {databases:async()=>[]});
    return true;
  }}));
  expect(requests.map(r=>r.path)).toEqual(["/v6/check","/v6/check","/v6/visits"]);
  expect(requests[2].body.quality.storage.indexedDB).toBe("unavailable");
});

test("a previously unavailable store becoming occupied must still block confirmation", async()=>{
  vi.stubGlobal("indexedDB",{});
  const requests=server({limited:true});
  const confirmLimited=async()=>{
    vi.stubGlobal("indexedDB",{databases:async()=>[{}]});
    return true;
  };
  await expect(visit(ticket,consent,options({confirmLimited}))).rejects.toMatchObject({
    reason:"unexpected",checks:{indexedDB:"unexpected"},
  });
  expect(reads).toEqual(["cookie","cookie"]);
  expect(writes).toEqual([]);
  expect(requests.map(r=>r.path)).toEqual(["/v6/check"]);
});

test("an approval after expiry leaves no marker, optional hint or delivery", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("caches", {});
  const requests = server({limited:true});
  const delayed = options({confirmLimited:async () => {
    await vi.advanceTimersByTimeAsync(301000);
    return true;
  }});
  await expect(visit(ticket, consent, delayed)).rejects.toThrow();
  expect(requests).toHaveLength(1);
  expect(hint).not.toHaveBeenCalled();
  expect(writes).toHaveLength(0);
});

test("positive integer and padded version normalize without reading unrelated properties",async()=>{
  for (const version of ["14","014.002","9007199254740991.0"]) {
    const getModel=vi.fn(()=>{throw Error("unrequested");});
    hint.mockResolvedValue(Object.defineProperty({platformVersion:version}, "model", {get:getModel}));
    const field=(await collect(nonce,true,controller().signal)).observation.fields.androidMajor;
    const major=String(Number(version.split(".")[0]));
    const token=createHash("sha256").update(JSON.stringify(["fieldbook-v6",nonce,"androidMajor",major])).digest("hex");
    expect(field).toEqual({status:"available",token});
    expect(getModel).not.toHaveBeenCalled();
  }
});
