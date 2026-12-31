import { expect, test, type Page } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { release } from "../ops/bundle-v6.mjs";
import { headers } from "../worker/policy.mjs";
import { code as validCode, valid as validVisit } from "../worker/v6/validate";
import { observeReads } from "./observe-reads";
import { marker } from "../web/v6/preflight";

const host = "fieldbook-v6.example.workers.dev";
const origin = "https://" + host;
const url = origin + "/v6";
const random = () => randomBytes(16).toString("hex");
const code = random(), receipt = random(), nonce = random();
test.use({offline:true, serviceWorkers:"block"});
let build: string, assets: Record<string,string>;
test.beforeAll(async()=>{({build,assets}=await release(host));});

const majorCases = ["blocked","unsupported","absent","available","skipped"] as const;

type Controls = {major?: typeof majorCases[number], waitForMeasure?: Promise<void>, waitForCheck?: Promise<void>};

async function harness(page: Page, profile: Record<string,unknown> = {}, controls: Controls = {}) {
  const log: string[] = [], unexpected: string[] = [], visits: any[] = [];
  const info = {build, nonce, android:true, marker:"fresh", limited:false,
                expires:Math.floor(Date.now()/1000)+500,...profile};
  await observeReads(page);
  await page.addInitScript(major=>{
    Object.defineProperty(navigator, "userAgentData", {get() {
      Reflect.get(window, "reads").push("androidApi");
      if(major==="unsupported") return undefined;
      return {platform:"Android", getHighEntropyValues:async(keys:string[])=>{
        Reflect.get(window, "reads").push("request."+keys.join("."));
        if(major==="blocked") throw new DOMException("private-canary","NotAllowedError");
        if(major==="absent") return {};
        return {platformVersion:"14.1.0"};
      }};
    }});
    Object.defineProperty(navigator,"serviceWorker",{value:{controller:null,getRegistrations:async()=>[]}});
    Object.defineProperty(indexedDB,"databases",{value:async()=>[],configurable:true});
    Object.defineProperty(window,"caches",{value:{keys:async()=>[]}});
  },controls.major ?? "available");
  page.on("pageerror",e=>unexpected.push(e.name));
  page.on("console",m=>{if([code,receipt,nonce,"private-canary"].some(k=>m.text().includes(k)))unexpected.push("secret");});
  await page.context().route("**/*",async route=>{
    const req=route.request(), target=new URL(req.url()), path=target.pathname;
    if(target.origin===origin && !target.search){
      if(req.method()==="POST"){
        const h=await req.allHeaders();
        if(h.origin!==origin || h["content-type"]!=="application/json" || h.cookie) unexpected.push("request headers");
        if(!(path==="/v6/check"?validCode:validVisit)(req.postDataJSON())) unexpected.push("wire schema");
      }
      if(req.method()==="GET" && assets[path]){
        if(path.includes("measure-")){log.push("measure");await controls.waitForMeasure;}
        return route.fulfill({headers,contentType:path==="/v6"?"text/html":path.endsWith(".css")?"text/css":"text/javascript",
          body:assets[path]});
      }
      if(req.method()==="POST" && path==="/v6/check"){
        log.push("check");
        if(req.postDataJSON().ticket!==code)return route.fulfill({status:403});
        await controls.waitForCheck;
        return route.fulfill({json:info});
      }
      if(req.method()==="POST" && path==="/v6/visits"){
        log.push("visit");visits.push(req.postDataJSON());
        return route.fulfill({json:{receipt},status:201});
      }
    }
    unexpected.push("unapproved request");
    return route.abort();
  });
  await page.goto(url);
  return {log,unexpected,visits,info};
}

async function send(page: Page, value=code) {
  await page.locator("#basic").check();
  await page.locator("#continue").click();
  await page.locator("#code").fill(value);
  await page.locator("#submit").click();
}

test("fresh choices, keyboard decline, restored form reset, no pre-consent reads", async({page})=>{
  const {log,unexpected}=await harness(page);
  for(const width of [320,390,768,1360]){
    await page.setViewportSize({width,height:780});
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expect(page.locator("#basic")).not.toBeChecked();
    await expect(page.locator("#optional")).not.toBeChecked();
    await expect(page.locator("#continue")).toBeDisabled();
  }
  await page.locator("#basic").focus();
  await page.keyboard.press("Space");
  await expect(page.locator("#continue")).toBeEnabled();
  await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true})));
  await expect(page.locator("#basic")).not.toBeChecked();
  await page.locator("#decline").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#result")).toContainText(/declined/i);
  expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual([]);
  expect(await page.context().cookies()).toEqual([]);
  expect([...log,...unexpected]).toEqual([]);
});

test("invalid code and profile change never trigger preflight, new consent required",async({page})=>{
  const {log,unexpected}=await harness(page,{android:false,limited:true});
  await send(page,random());
  await expect(page.locator("#result")).toContainText(/code/i);
  await page.reload();
  await send(page);
  await expect(page.locator("#basic")).not.toBeChecked();
  await expect(page.locator("#optional")).toBeHidden();
  await expect(page.locator("#profile")).toHaveValue("safari");
  expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual([]);
  expect(log).toEqual(["check","check"]);
  expect(unexpected).toEqual([]);
});

for(const stage of ["before","during","after"]){
  test("expiry "+stage+" storage checks identifies whether the visit began",async({page})=>{
    await page.setViewportSize({width:320,height:780});
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{release=resolve;});
    const expires=Math.floor(Date.now()/1000)+60;
    await page.clock.install({time:(expires-10)*1000});
    await page.clock.pauseAt((expires-1)*1000);
    const {log,unexpected}=await harness(page,{limited:true,expires},{waitForMeasure:gate});
    const expire=()=>page.clock.runFor(1000);
    if(stage==="before") await expire();
    if(stage==="during") await page.evaluate(()=>Object.defineProperty(indexedDB,"databases",{value:undefined}));
    await send(page);
    if(stage==="during"){
      await expect(page.locator("#confirm")).toBeVisible();
      await expire();
      await page.locator("#confirm").click();
    }
    if(stage==="after"){
      await expect.poll(()=>log).toContain("measure");
      await expire();
    }
    release();
    await expect(page.locator("#result")).toBeVisible();
    expect(log).toEqual(stage==="after"?["check","measure"]:["check"]);
    if(stage!=="after"){
      expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual(stage==="before"?[]:["cookie"]);
      expect(await page.context().cookies()).toEqual([]);
      await expect(page.locator("#cleanup")).toBeHidden();
    } else {
      await expect(page.locator("#cleanup")).toBeVisible();
    }
    const message=await page.locator("#result").innerText();
    if(stage==="before"){
      expect(message).toMatch(/code not confirmed/i);
      expect(message).toMatch(/storage checks did not begin/i);
    } else {
      expect(message).toMatch(/expired after storage checks began/i);
      expect(message).toMatch(/no visit was submitted/i);
      expect(message).toMatch(/do not repeat/i);
    }
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    expect(unexpected).toEqual([]);
  });
}

test("code check precedes import, reload reconsents, explicit cleanup removes only the verified marker",async({page})=>{
  const {log,unexpected,visits,info}=await harness(page);
  await send(page);
  await expect(page.locator("#result")).toContainText(/received/i);
  expect(log).toEqual(["check","measure","visit"]);
  expect(visits[0].observation.fields.androidMajor).toEqual({status:"skipped"});
  expect(await page.evaluate(()=>Reflect.get(window,"reads"))).not.toContain("androidApi");
  expect(visits[0].quality.marker).toBe("fresh");
  expect((await page.context().cookies()).map(c=>c.name)).toEqual(["fieldbook_v6_control"]);
  await expect(page.locator("#receipt")).toBeHidden();
  await page.locator("#proof summary").click();
  await expect(page.locator("#receipt")).toHaveText(receipt);
  info.marker="reload";
  await page.reload();
  await expect(page.locator("#basic")).not.toBeChecked();
  await expect(page.locator("#code")).toHaveValue("");
  await send(page);
  await expect(page.locator("#result")).toContainText(/received/i);
  expect(visits).toHaveLength(2);
  expect(visits[1].quality.marker).toBe("reload");
  await page.locator("#own").check();
  await page.locator("#cleanup").click();
  expect(await page.context().cookies()).toEqual([]);
  expect(unexpected).toEqual([]);
});

for(const stage of ["before","during"]){
  test("cancel "+stage+" storage checks reports whether they began and stops further reads",async({page})=>{
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{release=resolve;});
    const {log,unexpected}=await harness(page,{},{waitForCheck:stage==="before"?gate:undefined});
    if(stage==="during") await page.evaluate(()=>{
      const finish: (()=>void)[]=[];
      Reflect.set(window,"pendingLists",finish);
      const delay=(name:string)=>()=>new Promise(resolve=>finish.push(()=>resolve(new Proxy([],{
        get(target,key){
          if(key==="length") Reflect.get(window,"reads").push(name);
          return Reflect.get(target,key);
        },
      }))));
      Object.defineProperty(indexedDB,"databases",{value:delay("indexedDB")});
      Object.defineProperty(caches,"keys",{value:delay("cache")});
      Object.defineProperty(navigator.serviceWorker,"getRegistrations",{value:delay("serviceWorker")});
    });
    await send(page);
    await expect.poll(()=>log).toContain("check");
    if(stage==="during") await page.waitForFunction(()=>Reflect.get(window,"pendingLists").length===3);
    const before=await page.evaluate(()=>Reflect.get(window,"reads"));
    expect(before).toEqual(stage==="before"?[]:["cookie"]);
    await page.locator("#cancel").click();
    release();
    if(stage==="during") await page.evaluate(()=>{for(const finish of Reflect.get(window,"pendingLists")) finish();});
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual(before);
    expect(await page.context().cookies()).toEqual([]);
    expect(log).toEqual(["check"]);
    expect(unexpected).toEqual([]);
    const message=await page.locator("#message").innerText();
    expect(message).toMatch(stage==="before"?/before storage checks began/i:/after storage checks began/i);
  });
}

for(const action of ["cancel","exit"]){
  test(action+" during delayed lazy import prevents late reads or submissions",async({page})=>{
    let release!:()=>void;
    const gate = new Promise<void>(resolve=>{release=resolve;});
    const {log,unexpected}=await harness(page,{},{waitForMeasure:gate});
    await send(page);
    await expect.poll(()=>log).toContain("measure");
    const before=await page.evaluate(()=>Reflect.get(window,"reads"));
    if(action==="cancel") await page.locator("#cancel").click();
    else await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent("pagehide")));
    release();
    await page.waitForLoadState("networkidle");
    expect(before).not.toContain("platform");
    expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual(before);
    expect(log).toEqual(["check","measure"]);
    expect(unexpected).toEqual([]);
  });
}

for(const major of majorCases){
  test("on-time "+major+" major gets a delivery-only receipt",async({page})=>{
    await page.setViewportSize({width:320,height:780});
    const {log,unexpected,visits}=await harness(page,{},{major});
    if(major!=="skipped") await page.locator("#optional").check();
    await send(page);
    await expect(page.locator("#result")).toContainText(/received/i);
    expect(log).toEqual(["check","measure","visit"]);
    expect(visits[0].quality.phase).toBe("complete");
    expect(visits[0].observation.fields.androidMajor.status).toBe(major);
    const message=await page.locator("#message").innerText();
    expect(/unavailable/i.test(message)).toBe(major!=="available" && major!=="skipped");
    expect(message).toMatch(/confirms delivery only/i);
    expect(message).toMatch(/do not repeat/i);
    expect(message).not.toMatch(/Android|major|optional|skipped|private-canary|14\.1\.0/i);
    await expect(page.locator("#receipt")).toBeHidden();
    await expect(page.locator("#submit")).toBeHidden();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    expect(unexpected).toEqual([]);
  });
}

for(const stage of ["first","second"]) for(const occupied of [false,true]){
  test("missing reload marker and unavailable IndexedDB at "+stage+" inspection, occupied="+occupied,async({page})=>{
    await page.setViewportSize({width:320,height:780});
    const {log,unexpected}=await harness(page,{marker:"reload",limited:true});
    await page.evaluate(()=>Object.defineProperty(indexedDB,"databases",{configurable:true,value:async()=>{
      throw new DOMException("private-canary","SecurityError");
    }}));
    if(stage==="second") await page.evaluate(value=>{document.cookie=value;},marker);
    const occupy=()=>page.evaluate(()=>localStorage.setItem("other","private-canary"));
    if(occupied && stage==="first") await occupy();
    await send(page);
    if(stage==="second"){
      await expect(page.locator("#confirm")).toBeVisible();
      await page.context().clearCookies();
      await page.evaluate(()=>Object.defineProperty(indexedDB,"databases",{value:async()=>[]}));
      if(occupied) await occupy();
      await page.locator("#confirm").click();
    }
    await expect(page.locator("#result")).toContainText(/storage check stopped/i);
    expect(log).toEqual(["check"]);
    expect(await page.evaluate(()=>Reflect.get(window,"reads"))).toEqual(stage==="first"?["cookie"]:["cookie","cookie"]);
    expect(await page.context().cookies()).toEqual([]);
    await expect(page.locator("#cleanup")).toBeHidden();
    await expect(page.locator("#confirm")).toBeHidden();
    const message=await page.locator("#message").innerText();
    expect(message).toMatch(/marker/i);
    expect(message).toMatch(/cookies/i);
    expect(message).toMatch(/IndexedDB/i);
    expect(message).toMatch(/unavailable/i);
    expect(/unexpected.*local storage/i.test(message)).toBe(occupied);
    expect(message).not.toMatch(/private-canary|SecurityError|fieldbook_v6_control/i);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    expect(unexpected).toEqual([]);
  });
}

test("pre-existing state is untouched and never reclassified as clean",async({page})=>{
  const {log,unexpected}=await harness(page);
  await page.evaluate(()=>localStorage.setItem("other","private-canary"));
  await send(page);
  await expect(page.locator("#result")).toContainText(/storage/i);
  expect(log).toEqual(["check"]);
  expect(await page.evaluate(()=>localStorage.length)).toBe(1);
  expect(await page.context().cookies()).toEqual([]);
  await expect(page.locator("#cleanup")).toBeHidden();
  expect(unexpected).toEqual([]);
});

test("a restored cleanup screen discards its receipt, ownership and prior outcome", async ({page})=>{
  const {unexpected}=await harness(page);
  await send(page);
  await expect(page.locator("#result")).toContainText(/received/i);
  await page.locator("#own").check();
  await page.locator("#cleanup").click();
  await expect(page.locator("#removed")).toContainText(/removed/i);
  await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true})));
  await expect(page.locator("#basic")).not.toBeChecked();
  await expect(page.locator("#receipt")).toBeEmpty();
  await expect(page.locator("#removed")).toBeEmpty();
  await expect(page.locator("#own")).toBeEnabled();
  await expect(page.locator("#cleanup")).toBeDisabled();
  expect(unexpected).toEqual([]);
});

test("expiry during an unconfirmed POST leaves delivery uncertain",async({page})=>{
  const {info,unexpected}=await harness(page);
  let submitted=0;
  await page.route("**/v6/visits",async route=>{
    submitted++;
    await page.clock.setFixedTime(info.expires*1000);
    await route.fulfill({status:403});
  });
  await send(page);
  await expect(page.locator("#result")).toContainText(/delivery uncertain/i);
  await expect(page.locator("#message")).toContainText(/do not submit again/i);
  await expect(page.locator("#receipt")).toBeEmpty();
  expect(submitted).toBe(1);
  expect(unexpected).toEqual([]);
});

test("cancel during POST leaves one uncertain delivery and never shows a late receipt", async({page})=>{
  const {unexpected}=await harness(page);
  let release!:()=>void;
  const gate=new Promise<void>(resolve=>{release=resolve;});
  let submitted=0;
  await page.route("**/v6/visits", async route=>{
    submitted++;
    await gate;
    await route.fulfill({json:{receipt},status:201}).catch(()=>{});
  });
  await send(page);
  await expect.poll(()=>submitted).toBe(1);
  await page.locator("#cancel").click();
  release();
  await page.waitForLoadState("networkidle");
  await expect(page.locator("#result")).toContainText(/delivery uncertain/i);
  await expect(page.locator("#receipt")).toBeEmpty();
  await expect(page.locator("#submit")).toBeHidden();
  expect(submitted).toBe(1);
  expect(unexpected).toEqual([]);
});

test("optional major and limited visibility remain explicit on the wire",async({page})=>{
  const {log,unexpected,visits}=await harness(page,{limited:true});
  await page.evaluate(()=>Object.defineProperty(indexedDB,"databases",{value:undefined,configurable:true}));
  await page.locator("#optional").check();
  await send(page);
  await expect(page.locator("#confirm")).toBeVisible();
  expect(await page.context().cookies()).toEqual([]);
  expect(log).toEqual(["check"]);
  await page.locator("#confirm").click();
  await expect(page.locator("#message")).toContainText("Limited visibility");
  expect(log).toEqual(["check","measure","visit"]);
  const read=await page.evaluate(()=>Reflect.get(window,"reads") as string[]);
  expect(read.filter(v=>v==="androidApi"||v.startsWith("request."))).toEqual(["androidApi","request.platformVersion"]);
  expect(visits[0].consent.androidMajor).toBe(true);
  expect(visits[0].observation.fields.androidMajor.status).toBe("available");
  expect(visits[0].quality.storage.indexedDB).toBe("unavailable");
  expect(unexpected).toEqual([]);
});
