import { expect, it } from "vitest";
import { DiagnosticPair } from "../ops/diagnostic-pair.mjs";

const consent = "display-v3";
const values = { resolution: "a".repeat(64), depth: "b".repeat(64) };

it("never widens an unknown consent scope to the full diagnostic", () => {
  expect(() => Reflect.construct(DiagnosticPair, [Date.now, "unsupported"])).toThrow();
});

it("requires display-only consent and a fresh one-use code on each visit", () => {
  const pair = new DiagnosticPair(Date.now, consent);
  const firstCode = pair.code;
  for (const outcome of ["waiting", "complete"]) {
    const current = { code: pair.code, consent };
    expect(current.code).toMatch(/^[0-9a-f]{32}$/);
    if (outcome === "complete") expect(current.code).not.toBe(firstCode);
    for (const request of [{ code: current.code }, { ...current, consent: false },
      { ...current, consent: "components-v2" }, { ...current, marker: true }]) {
      expect(pair.begin(request)).toBeNull();
    }
    const grant = pair.begin(current)!;
    expect(pair.begin(current)).toBeNull();
    const report = { permit: grant.permit, phase: "complete", values };
    for (const invalid of [{}, { ...values, vendor: "blocked" }, { ...values, resolution: [1, 2] },
      { ...values, depth: 8 }, { ...values, depth: "available" }]) {
      expect(pair.accept({ ...report, values: invalid })).toBeNull();
    }
    const result = pair.accept(report);
    expect(result?.status).toBe(outcome);
    expect(pair.accept(report)).toBeNull();
    expect(pair.allows({ permit: grant.permit })).toBe(false);
  }
  expect(pair.closed).toBe(true);
  expect(pair.code).toBeNull();
  const v2 = new DiagnosticPair();
  expect(v2.begin({ code: v2.code, consent })).toBeNull();
});

it("returns only independent equality and availability, and never links a new pair to an old one", () => {
  const pair = new DiagnosticPair(Date.now, consent);
  const first = pair.begin({ code: pair.code, consent })!;
  pair.accept({ permit: first.permit, phase: "complete", values: { ...values, depth: "blocked" } });
  const second = pair.begin({ code: pair.code, consent })!;
  expect(second.salt).toBe(first.salt);
  expect(second.permit).not.toBe(first.permit);
  const result = pair.accept({
    permit: second.permit, phase: "complete", values: { ...values, resolution: "c".repeat(64) },
  });
  expect(result?.status === "complete" && result.comparisons).toEqual({
    resolution: { first: "available", second: "available", result: "different" },
    depth: { first: "blocked", second: "available", result: "unpaired" },
  });
  expect(JSON.stringify(result)).not.toMatch(/[a-f0-9]{32}/);
  const next = new DiagnosticPair(Date.now, consent);
  expect(next.begin({ code: next.code, consent })?.salt).not.toBe(first.salt);
  expect(next.accept({ permit: second.permit, phase: "complete", values })).toBeNull();
});

for (const stop of ["expiry", "withdrawal"]) {
  it(`rejects a pending second visit on ${stop} without extending the original half hour`, () => {
    let now = 0;
    const pair = new DiagnosticPair(() => now, consent);
    const first = pair.begin({ code: pair.code, consent })!;
    pair.accept({ permit: first.permit, phase: "complete", values });
    now = 1_799_999;
    const second = pair.begin({ code: pair.code, consent })!;
    expect(second.expiresAt).toBe(1_800_000);
    if (stop === "expiry") now++;
    else expect(pair.withdraw({ permit: first.permit })).toBe(true);
    expect(pair.allows({ permit: second.permit })).toBe(false);
    expect(pair.accept({ permit: second.permit, phase: "complete", values })).toBeNull();
    expect(pair.closed).toBe(true);
    expect(pair.code).toBeNull();
  });
}
