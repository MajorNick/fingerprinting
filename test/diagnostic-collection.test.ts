import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { DiagnosticPair } from "../ops/diagnostic-pair.mjs";
import { collectComponents } from "../web/diagnostics/collect";

const salt = "abcd".repeat(8);
const grant = { expiresAt: Number.MAX_SAFE_INTEGER, confirm: async () => {} };
beforeEach(() => {
  vi.stubGlobal("navigator", {
    platform: "Test", vendor: "Vendor", maxTouchPoints: 1, hardwareConcurrency: 8, languages: ["ka"],
  });
  vi.stubGlobal("screen", { width: 1234, height: 768, colorDepth: 8 });
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("scopes comparison codes to this pair and component, ignoring orientation", async () => {
  const signal = new AbortController().signal;
  const a = await collectComponents(salt, signal, grant);
  expect(a.phase).toBe("complete");
  expect(a.values.processors).toMatch(/^[0-9a-f]{64}$/);
  expect(a.values.processors).not.toEqual(a.values.depth);
  vi.stubGlobal("screen", { width: 768, height: 1234, colorDepth: 8 });
  expect(await collectComponents(salt, signal, grant)).toEqual(a);
  const b = await collectComponents("d".repeat(32), signal, grant);
  for (const field of Object.keys(a.values)) expect(b.values[field]).not.toEqual(a.values[field]);
});

it("aborts before any read and rejects malformed pair keys", async () => {
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  await expect(collectComponents(salt, AbortSignal.abort(), grant)).rejects.toHaveProperty("name", "AbortError");
  await expect(collectComponents("invalid", new AbortController().signal, grant)).rejects.toThrow();
  expect(read).not.toHaveBeenCalled();
});

it("checks pair expiry between synchronous getters even when the timeout cannot run yet", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  const expiresAt = Date.now() + 100;
  const height = vi.fn(() => 800);
  vi.stubGlobal("screen", {
    get width() { vi.setSystemTime(expiresAt); return 1200; },
    get height() { return height(); },
  });
  const pending = collectComponents(salt, new AbortController().signal, { ...grant, expiresAt });
  await expect(pending).rejects.toThrow();
  expect(height).not.toHaveBeenCalled();
});

it("accepts all eight on-time tags even when the deadline passes as the promises unwind", async () => {
  const pair = new DiagnosticPair();
  const access = pair.begin({ code: pair.code, consent: "components-v2" })!;
  let now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  let finish!: (tag: ArrayBuffer) => void;
  const last = new Promise<ArrayBuffer>(resolve => { finish = resolve; });
  let signs = 0;
  vi.spyOn(crypto.subtle, "importKey").mockResolvedValue({} as CryptoKey);
  vi.spyOn(crypto.subtle, "sign").mockImplementation(() =>
    ++signs === 8 ? last : Promise.resolve(new ArrayBuffer(32)));
  const pending = collectComponents(access.salt, new AbortController().signal, { ...grant, expiresAt: access.expiresAt });
  await vi.dynamicImportSettled();
  now = 2999.9;
  finish(new ArrayBuffer(32));
  queueMicrotask(() => { now = 3000; });

  const result = await pending;
  expect(Object.values(result.values)).toEqual(Array(8).fill("0".repeat(64)));
  const accepted = pair.accept({ permit: access.permit, ...result });
  expect({ phase: result.phase, accepted }).toEqual({ phase: "complete", accepted: { status: "waiting" } });
});

it("declares a stuck operation missing while preserving other finished readings", async () => {
  vi.useFakeTimers();
  let resolve!: (data: ArrayBuffer) => void;
  const late = new Promise<ArrayBuffer>(finish => { resolve = finish; });
  vi.spyOn(crypto.subtle, "importKey").mockResolvedValue({} as CryptoKey);
  vi.spyOn(crypto.subtle, "sign").mockResolvedValue(new ArrayBuffer(32)).mockReturnValueOnce(late);
  const pending = collectComponents(salt, new AbortController().signal, grant);
  await vi.dynamicImportSettled();
  await vi.advanceTimersByTimeAsync(3000);
  const result = await pending;
  expect(result.phase).toBe("reading_timeout");
  expect(result.values.depth).toEqual("0".repeat(64));
  expect(result.values.platform).toBe("timeout");
  resolve(new ArrayBuffer(32));
  await vi.advanceTimersByTimeAsync(0);
  expect(result.values.platform).toBe("timeout");
});

it("keeps blocked, absent and unsupported components apart from the other available evidence", async () => {
  vi.stubGlobal("navigator", {
    platform: "", vendor: "", languages: ["en"], get maxTouchPoints() { throw new DOMException("", "SecurityError"); },
  });
  const report = await collectComponents(salt, new AbortController().signal, grant);
  expect(report.values).toMatchObject({
    platform: "absent", vendor: expect.stringMatching(/^[a-f0-9]{64}$/),
    touch: "blocked", processors: "unsupported", languages: expect.stringMatching(/^[a-f0-9]{64}$/),
  });
});
