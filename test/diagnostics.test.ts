import { describe, expect, it, vi } from "vitest";
import { DiagnosticPair, lifetime } from "../ops/diagnostic-pair.mjs";
import { startDiagnostics } from "../ops/diagnostics.mjs";

function components() {
  return {
    platform: "1".repeat(64), vendor: "2".repeat(64), resolution: "3".repeat(64),
    depth: "4".repeat(64), touch: "5".repeat(64), processors: "6".repeat(64),
    languages: "7".repeat(64), timezone: "8".repeat(64),
  };
}

function begin(pair: DiagnosticPair) {
  const request = { code: pair.code, consent: "components-v2" };
  const access = pair.begin(request)!;
  expect(access.permit).toMatch(/^[0-9a-f]{32}$/);
  expect(pair.begin(request)).toBeNull();
  return access;
}

describe("temporary comparison", () => {
  it("requires explicit consent and two different one-use codes", () => {
    const pair = new DiagnosticPair();
    const code = pair.code;
    expect(code).toMatch(/^[0-9a-f]{32}$/);
    for (const bad of [null, {}, { code }, { code, consent: false },
      { code, consent: "components-v2", id: "extra" }, { code: "bad", consent: "components-v2" }]) {
      expect(pair.begin(bad)).toBeNull();
    }
    const { permit } = begin(pair);
    const first = { permit, phase: "complete", values: components() };
    expect(pair.accept(first)).toEqual({ status: "waiting" });
    expect(pair.allows({ permit })).toBe(false);
    expect(pair.code).not.toBe(code);
    expect(pair.begin({ code, consent: "components-v2" })).toBeNull();
    expect(pair.accept(first)).toBeNull();
    const second = begin(pair);
    expect(second.permit).not.toBe(permit);
    expect(pair.accept(first)).toBeNull();
    expect(pair.accept({ ...first, permit: second.permit })?.status).toBe("complete");
    expect(pair.code).toBeNull();
    expect(pair.accept({ ...first, permit: second.permit })).toBeNull();
  });

  it("reports components separately, never treating missing evidence as agreement", () => {
    const pair = new DiagnosticPair();
    const one = begin(pair);
    const values = { ...components(), touch: "blocked" };
    pair.accept({ permit: one.permit, phase: "complete", values });
    const next = begin(pair);
    const result = pair.accept({
      permit: next.permit, phase: "reading_timeout",
      values: { ...values, resolution: "c".repeat(64), languages: "timeout" },
    });
    expect(result).toMatchObject({
      status: "complete", phases: ["complete", "reading_timeout"],
      comparisons: {
        resolution: { result: "different" }, depth: { result: "same" },
        touch: { result: "unpaired", first: "blocked", second: "blocked" },
        languages: { result: "unpaired", first: "available", second: "timeout" },
      },
    });
    expect(JSON.stringify(result)).not.toMatch(/[a-f0-9]{32}/);
    expect(JSON.stringify(pair)).not.toMatch(/[a-f0-9]{32}/);
  });

  it("rejects incomplete, unexpected or ill-typed data without advancing the pair", () => {
    const pair = new DiagnosticPair();
    const { permit } = begin(pair);
    const good = { permit, phase: "complete", values: components() };
    for (const bad of [
      null, {}, { ...good, permit: null }, { ...good, phase: "unsupported" },
      { ...good, phase: "module_timeout" }, { ...good, phase: "module_error" },
      { ...good, label: "example" }, { ...good, values: [] },
      ...[{}, { ...components(), canvas: "blocked" }, { ...components(), depth: "24" },
        { ...components(), depth: 24 }, { ...components(), depth: "available" },
        { ...components(), depth: ["a".repeat(64)] }].map(values => ({ ...good, values })),
    ]) expect(pair.accept(bad)).toBeNull();
    expect(pair.accept(good)?.status).toBe("waiting");
  });

  it("expires at 30 minutes even if the second visit started earlier", () => {
    let now = 0;
    const pair = new DiagnosticPair(() => now);
    pair.accept({ permit: begin(pair).permit, phase: "complete", values: components() });
    now = 1_799_999;
    const { permit, expiresAt } = begin(pair);
    expect(expiresAt).toBe(1_800_000);
    now++;
    expect(pair.accept({ permit, phase: "complete", values: components() })).toBeNull();
    expect(pair.code).toBeNull();
    expect(pair.closed).toBe(true);
  });

  it("never reports completion when the next code expires just after accepting visit one", async () => {
    const codes: string[] = [], reports: object[] = [];
    vi.useFakeTimers({ toFake: ["Date"] });
    const server = await startDiagnostics({
      onCode: code => codes.push(code),
      onReport: report => reports.push(report),
    });
    const send = (path: string, data: object) => fetch(server.url + path, {
      method: "POST", headers: { Origin: server.url, "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    try {
      const grant = await send("/start", { code: codes[0], consent: "components-v2" });
      const { permit } = await grant.json();
      const accept = DiagnosticPair.prototype.accept;
      vi.spyOn(DiagnosticPair.prototype, "accept").mockImplementationOnce(function (this: DiagnosticPair, request) {
        const result = accept.call(this, request);
        vi.setSystemTime(Date.now() + lifetime);
        return result;
      });
      const response = await send("/finish", { permit, phase: "complete", values: components() });
      expect(reports).toEqual([]);
      expect(response.status).toBe(410);
      expect(codes).toHaveLength(1);
    } finally {
      server.stop();
      vi.restoreAllMocks();
      vi.useRealTimers();
    }
  });

  it("discards the first visit and any pending permit on withdrawal", () => {
    const pair = new DiagnosticPair();
    const previous = begin(pair);
    pair.accept({ permit: previous.permit, phase: "complete", values: components() });
    const returning = begin(pair);
    expect(pair.withdraw({ permit: "b".repeat(32) })).toBe(false);
    expect(pair.withdraw({ permit: previous.permit })).toBe(true);
    expect(pair.closed).toBe(true);
    expect(pair.accept({ permit: returning.permit, phase: "complete", values: components() })).toBeNull();
    const fresh = new DiagnosticPair();
    const visit = begin(fresh);
    expect(visit.salt).not.toBe(previous.salt);
    expect(fresh.accept({ permit: returning.permit, phase: "complete", values: components() })).toBeNull();
    expect(fresh.withdraw({ permit: visit.permit })).toBe(true);
    expect(fresh.withdraw({ permit: visit.permit })).toBe(false);
  });
});
