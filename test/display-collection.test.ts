import { afterEach, expect, it, vi } from "vitest";
import { collectDisplay } from "../web/display/collect";

const salt = "d".repeat(32);
const grant = { expiresAt: Number.MAX_SAFE_INTEGER, confirm: async () => {} };
const collect = (key = salt) => collectDisplay(key, new AbortController().signal, grant);

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("normalizes rotation and scopes independent display tags to one pair", async () => {
  vi.stubGlobal("screen", { width: 720, height: 1280, colorDepth: 24 });
  const first = await collect();
  expect(first).toEqual({
    phase: "complete",
    values: { resolution: expect.stringMatching(/^[a-f0-9]{64}$/), depth: expect.stringMatching(/^[a-f0-9]{64}$/) },
  });
  vi.stubGlobal("screen", { width: 1280, height: 720, colorDepth: 24 });
  expect(await collect()).toEqual(first);
  const next = await collect("e".repeat(32));
  expect(next.values.resolution).not.toBe(first.values.resolution);
  expect(next.values.depth).not.toBe(first.values.depth);
  vi.stubGlobal("screen", { width: 1280, height: 720, colorDepth: 30 });
  const changed = await collect();
  expect(changed.values.resolution).toEqual(first.values.resolution);
  expect(changed.values.depth).not.toEqual(first.values.depth);
});

it("preserves available color depth when dimensions are missing", async () => {
  vi.stubGlobal("screen", { width: 0, height: 720, colorDepth: 24 });
  expect((await collect()).values).toEqual({ resolution: "absent", depth: expect.stringMatching(/^[a-f0-9]{64}$/) });
});

it("reads nothing after an invalid key, pre-abort or rejected authorization check", async () => {
  const read = vi.fn();
  vi.stubGlobal("screen", { get width() { return read(); }, get colorDepth() { return read(); } });
  await expect(collect("bad")).rejects.toThrow();
  await expect(collectDisplay(salt, AbortSignal.abort(), grant)).rejects.toHaveProperty("name", "AbortError");
  await expect(collectDisplay(salt, new AbortController().signal, {
    ...grant, confirm: async () => { throw Error("withdrawn"); },
  })).rejects.toThrow("withdrawn");
  expect(read).not.toHaveBeenCalled();
});

for (const stop of ["abort", "expiry"]) {
  it(`checks for ${stop} between synchronized resolution getters`, async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    const expiresAt = Date.now() + 1000;
    const controller = new AbortController();
    const read = vi.fn();
    vi.stubGlobal("screen", {
      get width() {
        if (stop === "expiry") vi.setSystemTime(expiresAt);
        else controller.abort();
        return 480;
      },
      get height() { return read(); }, get colorDepth() { return read(); },
    });
    await expect(collectDisplay(salt, controller.signal, { ...grant, expiresAt })).rejects.toThrow();
    expect(read).not.toHaveBeenCalled();
  });
}

it("preserves timely evidence and discards work resolved after three seconds", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("screen", { width: 720, height: 1280, colorDepth: 24 });
  let release!: (data: ArrayBuffer) => void;
  const late = new Promise<ArrayBuffer>(resolve => { release = resolve; });
  vi.spyOn(crypto.subtle, "importKey").mockResolvedValue({} as CryptoKey);
  vi.spyOn(crypto.subtle, "sign").mockResolvedValue(new ArrayBuffer(32)).mockReturnValueOnce(late);
  const pending = collect();
  await vi.dynamicImportSettled();
  await vi.advanceTimersByTimeAsync(3000);
  const result = await pending;
  expect(result).toEqual({ phase: "reading_timeout", values: { resolution: "timeout", depth: "0".repeat(64) } });
  release(new ArrayBuffer(32));
  await vi.advanceTimersByTimeAsync(0);
  expect(result.values.resolution).toBe("timeout");
});
