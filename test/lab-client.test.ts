import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Consent } from "../web/groups";
import { assetPath } from "../worker/policy.mjs";

const consent = { revision: "study-v1", accepted: true, canvas: false } as const;
const ticket = "0123456789abcdef".repeat(2);
const receipt = "fedcba9876543210".repeat(2);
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
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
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
