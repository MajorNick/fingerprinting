import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { collectComponents } from "../web/diagnostics/collect";

const salt = "abcd".repeat(8);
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
  const a = await collectComponents(salt, signal);
  expect(a.phase).toBe("complete");
  expect(a.values.processors).toMatch(/^[0-9a-f]{64}$/);
  expect(a.values.processors).not.toEqual(a.values.depth);
  vi.stubGlobal("screen", { width: 768, height: 1234, colorDepth: 8 });
  expect(await collectComponents(salt, signal)).toEqual(a);
  const b = await collectComponents("d".repeat(32), signal);
  for (const field of Object.keys(a.values)) expect(b.values[field]).not.toEqual(a.values[field]);
});

it("aborts before any read and rejects malformed pair keys", async () => {
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  await expect(collectComponents(salt, AbortSignal.abort())).rejects.toHaveProperty("name", "AbortError");
  await expect(collectComponents("invalid", new AbortController().signal)).rejects.toThrow();
  expect(read).not.toHaveBeenCalled();
});

it("declares a stuck operation missing while preserving other finished readings", async () => {
  vi.useFakeTimers();
  let resolve!: (data: ArrayBuffer) => void;
  const late = new Promise<ArrayBuffer>(finish => { resolve = finish; });
  vi.spyOn(crypto.subtle, "importKey").mockResolvedValue({} as CryptoKey);
  vi.spyOn(crypto.subtle, "sign").mockResolvedValue(new ArrayBuffer(32)).mockReturnValueOnce(late);
  const pending = collectComponents(salt, new AbortController().signal);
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
  const report = await collectComponents(salt, new AbortController().signal);
  expect(report.values).toMatchObject({
    platform: "absent", vendor: expect.stringMatching(/^[a-f0-9]{64}$/),
    touch: "blocked", processors: "unsupported", languages: expect.stringMatching(/^[a-f0-9]{64}$/),
  });
});
