import { expect, test } from "@playwright/test";
import { build } from "esbuild";
import { headers } from "../worker/policy.mjs";
import { stores } from "../web/v6/types";

test.use({offline:true, serviceWorkers:"allow"});

test("native storage support and marker lifecycle in a disposable context",async({page,browserName})=>{
  // Serve only the real preflight module. No browser overrides, measurement code or intake.
  const url="https://storage.example.test/";
  const {outputFiles}=await build({entryPoints:["web/v6/preflight.ts"],bundle:true,write:false,
    format:"iife",globalName:"storageProbe",target:"es2022"});
  let unexpected=0;
  await page.context().route("**/*",route=>{
    const request=route.request();
    if(request.method()==="GET" && request.url()===url) return route.fulfill({headers,contentType:"text/html",
      body:'<!doctype html><link rel="icon" href="data:,"><script src="/probe.js"></script>'});
    if(request.method()==="GET" && request.url()===url+"probe.js")
      return route.fulfill({headers,contentType:"text/javascript",body:outputFiles[0].text});
    unexpected++;
    return route.abort();
  });

  await page.goto(url);
  for(const marker of ["fresh","reload"] as const){
    if(marker==="reload") await page.reload();
    const result=await page.evaluate(async marker=>{
      const probe=Reflect.get(window,"storageProbe") as typeof import("../web/v6/preflight");
      const profile={marker,limited:true,android:false,build:"",nonce:"",expires:0};
      let verified=false;
      // Permit the diagnostic path so missing non-cookie APIs remain visible.
      const checks=await probe.preflight(profile,new AbortController().signal,()=>{},async()=>true,()=>{verified=true;});
      const removed=marker==="reload" && verified && probe.removeMarker(true);
      return {checks,verified,removed};
    },marker);
    const unavailable=stores.filter(name=>result.checks[name]==="unavailable");
    const supported=stores.filter(name=>!unavailable.includes(name));
    console.log(browserName,marker,"supported",supported.join(",")||"none","unavailable",unavailable.join(",")||"none",
      "marker verified",result.verified,...(marker==="reload"?["removed",result.removed]:[]));
    expect(result.checks.cookies).toBe(marker==="fresh"?"empty":"expected_marker_only");
    for(const name of stores.slice(1)) expect(["empty","unavailable"]).toContain(result.checks[name]);
    expect(result.verified).toBe(true);
    if(marker==="reload") expect(result.removed).toBe(true);
  }
  expect(unexpected).toBe(0);
});
