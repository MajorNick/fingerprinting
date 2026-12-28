import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { collect, collectDetailed } from "../web/groups";
import { visit } from "../web/visit";

const consent = { revision: "study-v1", accepted: true, canvas: false } as const;
const ticket = "0123456789abcdef".repeat(2);
const receipt = "fedcba9876543210".repeat(2);
const signal = new AbortController().signal;

beforeEach(() => {
  vi.stubGlobal("navigator", {
    platform: "TestOS", vendor: "Example Vendor", maxTouchPoints: 0,
    hardwareConcurrency: 8, languages: ["en-US", "KA"],
  });
  vi.stubGlobal("screen", { width: 1200, height: 800, colorDepth: 24 });
  vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({
    ...new Intl.DateTimeFormat().resolvedOptions(), timeZone: "Asia/Tbilisi",
  });
});

afterEach(() => {
  vi.doUnmock("../web/measure");
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("onlyApprovedGroupsLeavePage", async () => {
  // Independently computed SHA-256 of typed JSON arrays in protocol order.
  const groups = [
    { status: "available", token: "4ecf0e49333881edcf631ecfa206f30c37004341042720867600dd65c506650e" },
    { status: "available", token: "7a34e2072b0863a5db1fe6b5d44f85e3870d1b9211dfa655a125fc20981526ce" },
    { status: "available", token: "78ea6a3eec30c46b90e652c110116013d58ed002b3e88679ab1084e2ca7f0405" },
    { status: "available", token: "d7f7e2c08da64ebe05a7d5527992904c18024f70583a7551d00ee0d2bef76d4a" },
    { status: "skipped" },
  ];
  await expect(collect(consent, signal)).resolves.toEqual({ version: 1, groups });
  vi.stubGlobal("screen", { width: 800, height: 1200, colorDepth: 24 });
  await expect(collect(consent, signal)).resolves.toEqual({ version: 1, groups });
});

it("rejects missing agreement, stale revisions and invalid canvas choices before any read", async () => {
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  for (const invalid of [{ accepted: false }, { revision: "study-v0" }, { canvas: 1 }]) {
    const choice = { ...consent, ...invalid } as typeof consent;
    await expect(collect(choice, signal)).rejects.toThrow(/consent/i);
    await expect(visit(ticket, choice)).rejects.toThrow(/consent/i);
  }
  expect(read).not.toHaveBeenCalled();
});

it("does not measure or submit with a malformed one-use code", async () => {
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  const send = vi.fn();
  vi.stubGlobal("fetch", send);
  await expect(visit(ticket.toUpperCase(), consent)).rejects.toThrow(/code/i);
  expect(read).not.toHaveBeenCalled();
  expect(send).not.toHaveBeenCalled();
});

it("discards incomplete groups and reports unsupported drawing without retrying blocked reads", async () => {
  const blocked = vi.fn(() => { throw new DOMException("", "SecurityError"); });
  vi.stubGlobal("navigator", {
    platform: "", vendor: "", maxTouchPoints: 0, languages: ["ka", ""],
  });
  vi.stubGlobal("screen", { get width() { return blocked(); }, height: 800, colorDepth: 24 });
  vi.stubGlobal("document", { createElement: () => ({ getContext: () => null }) });
  await expect(collect({ ...consent, canvas: true }, signal)).resolves.toEqual({
    version: 1, groups: [
      { status: "absent" }, { status: "blocked" }, { status: "unsupported" },
      { status: "absent" }, { status: "unsupported" },
    ],
  });
  expect(blocked).toHaveBeenCalledTimes(1);
});

it("keeps failures local to individual groups when a getter reports a timeout within budget", async () => {
  vi.stubGlobal("navigator", {
    get platform() { throw new DOMException("", "InvalidStateError"); },
    get maxTouchPoints() { throw new Error("sensitive"); },
    get languages() { throw new DOMException("", "TimeoutError"); },
  });
  const { observation, phase } = await collectDetailed(consent, signal);
  expect(phase).toBe("complete");
  expect(observation.groups).toEqual([
    { status: "unstable" }, { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) },
    { status: "error" }, { status: "timeout" }, { status: "skipped" },
  ]);
});

function deferred<T>() {
  let resolve!: (result: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

const available = { status: "available", token: "00".repeat(32) };
const timeout = { status: "timeout" };
const skipped = { status: "skipped" };

function timedDigests() {
  vi.useFakeTimers();
  return vi.spyOn(crypto.subtle, "digest").mockResolvedValue(new ArrayBuffer(32));
}

function stalledDigest() {
  const start = deferred<void>();
  const finish = deferred<ArrayBuffer>();
  return {
    started: start.promise,
    run() { start.resolve(); return finish.promise; },
    finish() { finish.resolve(new ArrayBuffer(32)); },
  };
}

function delayModule() {
  const load = deferred<void>();
  vi.doMock("../web/measure", async importOriginal => {
    await load.promise;
    return importOriginal<typeof import("../web/measure")>();
  });
  return load.resolve;
}

function drawingContext() {
  return {
    beginPath() {}, arc() {}, fill() {},
    getImageData: () => ({ data: new Uint8ClampedArray(24 * 24 * 4) }),
  };
}

it("keeps the other groups at three seconds if the first digest stalls, even if it finishes later", async () => {
  const late = stalledDigest();
  timedDigests().mockImplementationOnce(late.run);
  const pending = collect(consent, signal);
  await late.started;
  await vi.advanceTimersByTimeAsync(3000);
  const observation = await pending;
  const expected = { version: 1, groups: [timeout, available, available, available, skipped] };
  expect(observation).toEqual(expected);
  late.finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(observation).toEqual(expected);
});

function delayDrawingDigest() {
  const digest = timedDigests();
  const drawing = stalledDigest();
  vi.stubGlobal("document", { createElement() {
    digest.mockImplementationOnce(drawing.run);
    return { getContext: drawingContext };
  } });
  return { digest, drawing };
}

it("preserves all four basic groups if the optional digest stalls", async () => {
  const { digest, drawing } = delayDrawingDigest();
  const pending = collect({ ...consent, canvas: true }, signal);
  await drawing.started;
  await vi.advanceTimersByTimeAsync(3000);
  expect(await pending).toEqual({ version: 1, groups: [available, available, available, available, timeout] });
  expect(digest).toHaveBeenCalledTimes(5);
});

it("reports completion when all five groups were stored just before the deadline", async () => {
  const { drawing } = delayDrawingDigest();
  let now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  const pending = collectDetailed({ ...consent, canvas: true }, signal);
  await drawing.started;
  now = 2999.9;
  drawing.finish();
  queueMicrotask(() => { now = 3000; });
  expect(await pending).toEqual({
    observation: { version: 1, groups: [available, available, available, available, available] },
    phase: "complete",
  });
});

it("settles the basic groups before a synchronous drawing can block the deadline timer", async () => {
  const digest = timedDigests();
  let now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  vi.stubGlobal("document", { createElement() {
    now = 3000;
    return { getContext: drawingContext };
  } });
  const result = await collect({ ...consent, canvas: true }, signal);
  expect(result.groups).toEqual([available, available, available, available, timeout]);
  expect(digest).toHaveBeenCalledTimes(4);
});

it("stops starting reads as soon as a synchronous getter exhausts the budget", async () => {
  const digest = timedDigests();
  let now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  const later = vi.fn();
  vi.stubGlobal("navigator", {
    get platform() { now = 3000; return "TestOS"; },
    get vendor() { return later(); }, get maxTouchPoints() { return later(); }, get languages() { return later(); },
  });
  vi.stubGlobal("screen", { get width() { return later(); } });
  vi.stubGlobal("document", { createElement: later });
  const result = await collect({ ...consent, canvas: true }, signal);
  expect(result.groups).toEqual([timeout, timeout, timeout, timeout, timeout]);
  expect(later).not.toHaveBeenCalled();
  expect(digest).not.toHaveBeenCalled();
});

it("keeps an earlier blocked result and stops between screen dimensions on overrun", async () => {
  timedDigests();
  let now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  vi.stubGlobal("navigator", { get platform() { throw new DOMException("", "SecurityError"); } });
  const height = vi.fn(() => 800);
  vi.stubGlobal("screen", { get width() { now = 3000; return 1200; }, get height() { return height(); } });
  const result = await collectDetailed(consent, signal);
  expect(result).toEqual({
    observation: { version: 1, groups: [{ status: "blocked" }, timeout, timeout, timeout, skipped] },
    phase: "reading_timeout",
  });
  expect(height).not.toHaveBeenCalled();
});

it("cancels a stalled visit immediately and never draws or submits when the digest finishes", async () => {
  const late = stalledDigest();
  timedDigests().mockImplementationOnce(late.run);
  const draw = vi.fn();
  const send = vi.fn();
  vi.stubGlobal("document", { createElement: draw, cookie: "" });
  vi.stubGlobal("fetch", send);
  const controller = new AbortController();
  const pending = visit(ticket, { ...consent, canvas: true }, controller.signal);
  await late.started;
  controller.abort();
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  expect(vi.getTimerCount()).toBe(0);
  late.finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(draw).not.toHaveBeenCalled();
  expect(send).not.toHaveBeenCalled();
});

it.each(["timeout", "abort"])("does not read when the module arrives after %s", async stop => {
  vi.useFakeTimers();
  const release = delayModule();
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  const controller = new AbortController();
  const pending = collectDetailed(consent, controller.signal);
  if (stop === "timeout") {
    await vi.advanceTimersByTimeAsync(3000);
    expect(await pending).toEqual({
      observation: { version: 1, groups: [timeout, timeout, timeout, timeout, skipped] },
      phase: "module_timeout",
    });
  } else {
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  }
  release();
  await import("../web/measure");
  await vi.advanceTimersByTimeAsync(0);
  expect(read).not.toHaveBeenCalled();
});

it("reports a module error locally without leaking the failure", async () => {
  vi.doMock("../web/measure", () => { throw new Error("sensitive"); });
  const error = { status: "error" };
  expect(await collectDetailed(consent, signal)).toEqual({
    observation: { version: 1, groups: [error, error, error, error, skipped] },
    phase: "module_error",
  });
});

it("uses one deadline for slow import and stalled readings even if all groups time out", async () => {
  const late = stalledDigest();
  timedDigests().mockImplementation(late.run);
  const release = delayModule();
  const pending = collectDetailed(consent, signal);
  await vi.advanceTimersByTimeAsync(2500);
  release();
  await late.started;
  await vi.advanceTimersByTimeAsync(500);
  expect(await pending).toEqual({
    observation: { version: 1, groups: [timeout, timeout, timeout, timeout, skipped] },
    phase: "reading_timeout",
  });
});

it("distinguishes completed but unsupported readings from an import failure", async () => {
  vi.stubGlobal("crypto", {});
  const unsupported = { status: "unsupported" };
  expect(await collectDetailed(consent, signal)).toEqual({
    observation: { version: 1, groups: [unsupported, unsupported, unsupported, unsupported, skipped] },
    phase: "complete",
  });
});

it("exposes only the eight normalized basic components for local comparison", async () => {
  const { readings } = await import("../web/readings");
  expect(Object.fromEntries(Object.entries(readings).map(([key, read]) => [key, read()]))).toEqual({
    platform: "TestOS", vendor: "Example Vendor", resolution: [800, 1200], depth: 24,
    touch: 0, processors: 8, languages: ["en-us", "ka"], timezone: "Asia/Tbilisi",
  });
});

it("freshnessIsIndependent", async () => {
  const payloads: { freshness: string; observation: unknown }[] = [];
  vi.stubGlobal("document", { cookie: "" });
  vi.stubGlobal("fetch", async (_url: string, request: RequestInit) => {
    payloads.push(JSON.parse(request.body as string));
    return Response.json({ receipt }, { status: 201 });
  });
  await expect(visit(ticket, consent)).resolves.toEqual({ receipt });
  await visit("1".repeat(32), consent);
  vi.stubGlobal("document", { get cookie() { throw new DOMException("", "SecurityError"); } });
  await visit("2".repeat(32), consent);
  expect(payloads.map(p => p.freshness)).toEqual(["fresh", "present", "unverified"]);
  expect(payloads[1].observation).toEqual(payloads[0].observation);
  expect(payloads[2].observation).toEqual(payloads[0].observation);
});

it.each([
  [200, { receipt }], [201, { receipt: ticket }], [201, { receipt, ticket }], [201, { receipt: "bad" }], [403, { error: ticket }],
] as const)("rejects an invalid %i response without echoing server data", async (status, body) => {
  vi.stubGlobal("document", { cookie: "" });
  vi.stubGlobal("fetch", async () => Response.json(body, { status }));
  await expect(visit(ticket, consent)).rejects.toThrow(/^Visit not confirmed\.$/);
});

it("distinguishes a reported empty vendor from missing vendor support", async () => {
  vi.stubGlobal("navigator", { platform: "TestOS", vendor: "" });
  expect((await collect(consent, signal)).groups[0]).toEqual({
    status: "available", token: "c4edc473aba2052c4bc7cfab8c7318b841bd3fa079d639d71c93929b7b4fb9d4",
  });
  vi.stubGlobal("navigator", { platform: "TestOS" });
  expect((await collect(consent, signal)).groups[0]).toEqual({ status: "unsupported" });
});

it("guards the lazy measurement entry point against missing agreement", async () => {
  const { measure } = await import("../web/measure");
  const read = vi.fn();
  vi.stubGlobal("navigator", { get platform() { return read(); } });
  await expect(measure({ ...consent, accepted: false } as unknown as typeof consent)).rejects.toThrow(/consent/i);
  expect(read).not.toHaveBeenCalled();
});
