import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { collect } from "../web/groups";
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

it("keeps failures local to individual groups", async () => {
  vi.stubGlobal("navigator", {
    get platform() { throw new DOMException("", "InvalidStateError"); },
    get maxTouchPoints() { throw new Error("sensitive"); },
    get languages() { throw new DOMException("", "TimeoutError"); },
  });
  const { groups } = await collect(consent, signal);
  expect(groups).toEqual([
    { status: "unstable" }, { status: "available", token: expect.stringMatching(/^[a-f0-9]{64}$/) },
    { status: "error" }, { status: "timeout" }, { status: "skipped" },
  ]);
});

it("discards even completed groups on overall timeout at three seconds", async () => {
  vi.useFakeTimers();
  vi.spyOn(crypto.subtle, "digest").mockImplementationOnce(() => new Promise(() => {}));
  const checked = expect(collect(consent, signal)).resolves.toEqual({
    version: 1, groups: [
      { status: "timeout" }, { status: "timeout" }, { status: "timeout" },
      { status: "timeout" }, { status: "skipped" },
    ],
  });
  await Promise.all([checked, vi.advanceTimersByTimeAsync(3000)]);
});

it("stops an unfinished collection on cancellation without waiting for the deadline", async () => {
  vi.useFakeTimers();
  vi.spyOn(crypto.subtle, "digest").mockImplementationOnce(() => new Promise(() => {}));
  const controller = new AbortController();
  const pending = collect(consent, controller.signal);
  controller.abort();
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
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
