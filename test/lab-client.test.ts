import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ClientObservation, Consent } from "../web/groups";
import { assetPath } from "../worker/policy.mjs";

const consent = { revision: "study-v1", accepted: true, canvas: false } as const;
const ticket = "0123456789abcdef".repeat(2);
const receipt = "fedcba9876543210".repeat(2);
const partsConsent = { ...consent, displayParts: true } as const;
const operatorCode = ticket + "d".repeat(32);
// SHA-256 and HMAC-SHA-256 test vectors computed independently with Python's hashlib.
const derivedTicket = "d777723eabb9cfc1273eb30548a5549f";
const displayParts = {
  resolution: { status: "available", token: "38b1d7ed81c26b788f3ce1a25fb63bfb1dcc143ac3a48a17b5be6e725687a950" },
  depth: { status: "available", token: "19d3f217ad0d7045c3cffca19c00bfb1c8a7be776921347742a4387c806b1ee3" },
};
const effects: string[] = [];

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("MODE", "lab");
  effects.length = 0;
  vi.doMock("../web/measure", async importOriginal => {
    effects.push("load");
    return importOriginal<typeof import("../web/measure")>();
  });
  vi.stubGlobal("navigator", {
    get platform() { effects.push("measure"); return "Test OS"; },
    vendor: "Example", maxTouchPoints: 0, hardwareConcurrency: 4, languages: ["en"],
  });
  vi.stubGlobal("screen", { width: 600, height: 800, colorDepth: 24 });
  let cookie = "";
  vi.stubGlobal("document", {
    get cookie() { effects.push("read marker"); return cookie; },
    set cookie(value: string) { effects.push("set marker"); cookie = value; },
  });
});

afterEach(() => {
  vi.doUnmock("../web/measure");
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function captureRequests(checkStatus = 204) {
  const checks: { ticket: string }[] = [];
  const visits: { ticket: string; consent: Consent; freshness: string; observation: ClientObservation }[] = [];
  vi.stubGlobal("fetch", async (url: string, request: RequestInit) => {
    effects.push(url);
    const body = JSON.parse(request.body as string);
    if (url === "/v1/check") {
      checks.push(body);
      return new Response(null, { status: checkStatus });
    }
    visits.push(body);
    return Response.json({ receipt }, { status: 201 });
  });
  return { checks, visits };
}

it("sends only the derived ticket and booking-scoped tags, preserving the five original groups", async () => {
  const { visit } = await import("../web/visit");
  const { checks, visits } = captureRequests();
  await visit(operatorCode, partsConsent);
  expect(checks).toEqual([{ ticket: derivedTicket }]);
  expect(effects).toEqual([
    "/v1/check", "load", "measure", "read marker", "set marker", "read marker", "/v1/visits",
  ]);
  const available = { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) };
  const display = { status: "available", token: "096aabb8d1bf7ffe6f40925592507e08fb9f3fc18fa40642695eccda4da3ae3e" };
  expect(visits).toEqual([{
    ticket: derivedTicket, consent: partsConsent, freshness: "fresh",
    observation: { version: 1, groups: [available, display, available, available, { status: "skipped" }], displayParts },
  }]);
  vi.stubGlobal("screen", { width: 800, height: 600, colorDepth: 24 });
  await visit("b".repeat(32) + "d".repeat(32), partsConsent);
  expect(visits[1].ticket).not.toBe(derivedTicket);
  expect(visits[1].observation).toEqual(visits[0].observation);
  await visit(ticket + "e".repeat(32), partsConsent);
  expect(visits[2].observation.groups).toEqual(visits[0].observation.groups);
  for (const name of ["resolution", "depth"] as const) {
    const part = visits[2].observation.displayParts![name];
    expect(part).toEqual(available);
    expect(part).not.toEqual(displayParts[name]);
  }
});

it.each(["resolution", "depth"] as const)("keeps the other display tag when %s is blocked", async blocked => {
  const { visit } = await import("../web/visit");
  const { visits } = captureRequests();
  function read(name: string, value: number) {
    effects.push(name);
    if (name === blocked) throw new DOMException("", "SecurityError");
    return value;
  }
  vi.stubGlobal("screen", {
    get width() { return read("resolution", 600); }, height: 800, get colorDepth() { return read("depth", 24); },
  });
  await visit(operatorCode, partsConsent);
  expect(visits[0].observation.groups[1]).toEqual({ status: "blocked" });
  expect(visits[0].observation.displayParts).toEqual({ ...displayParts, [blocked]: { status: "blocked" } });
  expect(effects.filter(name => name === "resolution" || name === "depth")).toEqual(["resolution", "depth"]);
});

it("requires explicit display consent with exactly one lowercase 64-hex operator code", async () => {
  const { visit } = await import("../web/visit");
  captureRequests();
  await expect(visit(operatorCode, consent)).rejects.toThrow(/code/i);
  for (const malformed of [ticket, operatorCode.toUpperCase(), operatorCode.slice(1), operatorCode + "0", "z" + operatorCode.slice(1)]) {
    await expect(visit(malformed, partsConsent)).rejects.toThrow(/code/i);
  }
  await expect(visit(operatorCode, { ...consent, displayParts: 1 } as unknown as Consent)).rejects.toThrow();
  expect(effects).toEqual([]);
});

it("does not activate the hosted extension in a local visit", async () => {
  vi.stubEnv("MODE", "production");
  const { visit } = await import("../web/visit");
  const { checks, visits } = captureRequests();
  await expect(visit(operatorCode, partsConsent)).rejects.toThrow(/code/i);
  await visit(ticket, partsConsent);
  expect(checks).toEqual([]);
  expect(visits).toEqual([{
    ticket, consent, freshness: "fresh", observation: { version: 1, groups: expect.any(Array) },
  }]);
});

it("rejects an unapproved V3 ticket before reading anything", async () => {
  const { visit } = await import("../web/visit");
  const { checks } = captureRequests(403);
  await expect(visit(operatorCode, partsConsent)).rejects.toThrow(/code/i);
  expect(checks).toEqual([{ ticket: derivedTicket }]);
  expect(effects).toEqual(["/v1/check"]);
});

it("stops a cancelled V3 visit before a late ticket derivation can reach the lab", async () => {
  const { visit } = await import("../web/visit");
  captureRequests();
  const controller = new AbortController();
  const pending = visit(operatorCode, partsConsent, controller.signal);
  controller.abort();
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  expect(effects).toEqual([]);
});

it("never falls back to sending a V3 code if ticket derivation fails", async () => {
  const { visit, CodeCheckError } = await import("../web/visit");
  captureRequests();
  vi.stubGlobal("crypto", {});
  await expect(visit(operatorCode, partsConsent)).rejects.toBeInstanceOf(CodeCheckError);
  expect(effects).toEqual([]);
});

it("preserves the five groups without falling back to unkeyed display parts when HMAC is unsupported", async () => {
  const { visit } = await import("../web/visit");
  const { visits } = captureRequests();
  vi.spyOn(crypto.subtle, "importKey").mockRejectedValue(new DOMException("", "NotSupportedError"));
  await visit(operatorCode, partsConsent);
  expect(visits[0].observation.groups[1]).toEqual({ status: "available", token: expect.any(String) });
  expect(visits[0].observation.displayParts).toEqual({
    resolution: { status: "unsupported" }, depth: { status: "unsupported" },
  });
});

it("reports both opted-in parts as unavailable if the measurement module fails", async () => {
  const { visit } = await import("../web/visit");
  const { visits } = captureRequests();
  vi.doMock("../web/measure", () => { throw new Error("unavailable"); });
  await visit(operatorCode, partsConsent);
  const error = { status: "error" };
  expect(visits[0].observation).toEqual({
    version: 1, groups: [error, error, error, error, { status: "skipped" }],
    displayParts: { resolution: error, depth: error },
  });
});

it("shares the three-second module deadline with the tags and ignores a late signature", async () => {
  const { collectDetailed } = await import("../web/groups");
  vi.useFakeTimers();
  let deliver!: () => void;
  const moduleReady = new Promise<void>(resolve => { deliver = resolve; });
  vi.doMock("../web/measure", async importOriginal => {
    await moduleReady;
    return importOriginal<typeof import("../web/measure")>();
  });
  let release!: (bytes: ArrayBuffer) => void;
  const stalled = new Promise<ArrayBuffer>(resolve => { release = resolve; });
  vi.spyOn(crypto.subtle, "digest").mockResolvedValue(new ArrayBuffer(32));
  vi.spyOn(crypto.subtle, "importKey").mockResolvedValue({} as CryptoKey);
  vi.spyOn(crypto.subtle, "sign").mockReturnValueOnce(stalled).mockResolvedValue(new ArrayBuffer(32));
  const pending = collectDetailed(partsConsent, new AbortController().signal, operatorCode.slice(32));
  await vi.advanceTimersByTimeAsync(2500);
  deliver();
  await import("../web/measure");
  await vi.advanceTimersByTimeAsync(0);
  await vi.advanceTimersByTimeAsync(500);
  const result = await pending;
  expect(result.phase).toBe("reading_timeout");
  expect(result.observation.displayParts).toEqual({
    resolution: { status: "timeout" }, depth: { status: "available", token: "0".repeat(64) },
  });
  release(new ArrayBuffer(32));
  await vi.advanceTimersByTimeAsync(0);
  expect(result.observation.displayParts?.resolution).toEqual({ status: "timeout" });
});

it("checks only the code before loading measurements, then sends one visit with the same safeguards", async () => {
  const { visit } = await import("../web/visit");
  const requests: RequestInit[] = [];
  vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
    effects.push(url);
    requests.push(options);
    return url === "/v1/check" ? new Response(null, { status: 204 })
      : Response.json({ receipt }, { status: 201 });
  });
  const { signal } = new AbortController();
  await expect(visit(ticket, consent, signal)).resolves.toEqual({ receipt });
  expect(effects).toEqual([
    "/v1/check", "load", "measure", "read marker", "set marker", "read marker", "/v1/visits",
  ]);
  const common = {
    method: "POST", mode: "same-origin", credentials: "omit", redirect: "error",
    referrerPolicy: "origin", cache: "no-store", headers: { "Content-Type": "application/json" }, signal,
  };
  expect(requests[0]).toEqual({ ...common, body: JSON.stringify({ ticket }) });
  expect(requests[1]).toEqual({ ...common, body: expect.any(String) });
  const available = { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) };
  expect(JSON.parse(requests[1].body as string)).toEqual({
    ticket, consent, freshness: "fresh",
    observation: { version: 1, groups: [available, available, available, available, { status: "skipped" }] },
  });
});

it.each([200, 201, 403, 409, 503, "offline"] as const)("stops before any observation when the check returns %s", async status => {
  const { visit } = await import("../web/visit");
  vi.stubGlobal("fetch", async (url: string) => {
    effects.push(url);
    if (status === "offline") throw new Error(ticket);
    return Response.json({ error: ticket }, { status });
  });
  await expect(visit(ticket, consent)).rejects.toThrow(/code/i);
  expect(effects).toEqual(["/v1/check"]);
});

it("ignores a successful code check that arrives after cancellation", async () => {
  const { visit } = await import("../web/visit");
  const controller = new AbortController();
  vi.stubGlobal("fetch", async (url: string) => {
    effects.push(url);
    controller.abort();
    return new Response(null, { status: 204 });
  });
  await expect(visit(ticket, consent, controller.signal)).rejects.toMatchObject({ name: "AbortError" });
  expect(effects).toEqual(["/v1/check"]);
});

it("requires consent, a well-formed code and an active visit even to request a check", async () => {
  const { visit } = await import("../web/visit");
  vi.stubGlobal("fetch", async (url: string) => { effects.push(url); throw new Error(); });
  await expect(visit(ticket, { ...consent, accepted: false } as unknown as Consent)).rejects.toThrow(/consent/i);
  await expect(visit(ticket.toUpperCase(), consent)).rejects.toThrow(/code/i);
  await expect(visit(ticket, consent, AbortSignal.abort())).rejects.toMatchObject({ name: "AbortError" });
  expect(effects).toEqual([]);
});

it("requires an explicit submission and resets the code, drawing and consent between lab visits", async () => {
  // Exercise the real event handlers without starting a browser or contacting intake.
  class Control extends EventTarget {
    hidden = false;
    checked = false;
    value = "";
    textContent = "";
    focus() {}
    removeAttribute() {}
    setAttribute() {}
    querySelector = select;
  }
  const controls = new Map<string, Control>();
  function select(key: string) {
    if (!controls.has(key)) controls.set(key, new Control());
    return controls.get(key)!;
  }
  const click = (key: string) => select(key).dispatchEvent(new Event("click"));
  const submit = () => select("#entry").dispatchEvent(new Event("submit"));
  Object.assign(document, { querySelector: select });
  vi.stubGlobal("window", new EventTarget());
  vi.stubGlobal("fetch", async (url: string, request: RequestInit) => {
    effects.push(url);
    if (url === "/v1/check") {
      const code = JSON.parse(request.body as string).ticket;
      return new Response(null, { status: code === ticket ? 409 : 204 });
    }
    return Response.json({ receipt }, { status: 201 });
  });
  await import("../web/main");
  select("#canvas").checked = true;
  click("#agree");
  select("#code").value = ticket;
  expect(effects).toEqual([]);
  submit();
  await vi.waitFor(() => expect(select("#result").hidden).toBe(false));
  expect(select("h2").textContent).toMatch(/code.*(invalid|used)/i);
  expect(effects).toEqual(["/v1/check"]);
  click("#restart");
  expect(select("#choice").hidden).toBe(false);
  expect(select("#canvas").checked).toBe(false);
  expect(select("#code").value).toBe("");
  select("#code").value = "b".repeat(32);
  submit();
  expect(effects).toEqual(["/v1/check"]);
  click("#agree");
  submit();
  await vi.waitFor(() => expect(select("#receipt").value).toBe(receipt));
  click("#restart");
  expect(select("#receipt").value).toBe("");
  expect(select("#entry").hidden).toBe(true);
  expect(select("#choice").hidden).toBe(false);
});

async function buildLab() {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  const { build } = await import("vite");
  const { labConfig } = await import("../ops/build-lab.mjs");
  const bundle = await build({ ...labConfig, logLevel: "silent", build: { ...labConfig.build, write: false } });
  if (!("output" in bundle)) throw new Error("Expected a single lab bundle.");
  return bundle;
}

it("keeps the consent layout breakpoints readable by iOS Safari 16.0 after CSS minification", async () => {
  const bundle = await buildLab();
  const css = bundle.output.flatMap(file =>
    file.type === "asset" && file.fileName.endsWith(".css") ? [Buffer.from(file.source).toString()] : [],
  ).join("\n");
  const queries = Array.from(css.matchAll(/@media\s*([^{]+)/g), ([, query]) => query.trim().replace(/:\s*/g, ":"));
  expect(queries).toEqual([
    "(max-width:900px)", "(max-width:520px)", "(max-width:370px)",
    "(max-width:900px)", "(max-width:400px)", "(max-width:360px) and (max-height:620px)",
  ]);
});

it("builds a self-contained lab page with only allowed assets and no eager measurement script", async () => {
  const bundle = await buildLab();
  const page = bundle.output.find(file => file.fileName === "index.html");
  if (page?.type !== "asset") throw new Error("Missing lab entry page.");
  const html = String(page.source);
  const files = bundle.output.filter(file => file !== page).map(file => "/" + file.fileName);
  expect(files.every(path => assetPath.test(path))).toBe(true);
  expect(files.some(path => path.startsWith("/assets/measure-"))).toBe(true);
  expect(html).not.toContain("/assets/measure-");
  const urls = Array.from(html.matchAll(/(?:src|href)="([^"]+)"/g), match => match[1]);
  expect(urls.filter(url => url !== "data:,").sort()).toEqual(
    files.filter(path => path.startsWith("/assets/index-")).sort(),
  );
});
