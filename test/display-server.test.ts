import { execFileSync, spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { request } from "node:https";
import { Server } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { expect, it, vi } from "vitest";
import { startDiagnostics } from "../ops/diagnostics.mjs";
import { startDisplayCheck } from "../ops/display-check.mjs";
import { loadDisplayTLS } from "../ops/display-https.mjs";

function delayedDelivery() {
  let entered!: () => void, release!: () => void;
  const started = new Promise<void>(resolve => { entered = resolve; });
  const gate = new Promise<void>(resolve => { release = resolve; });
  return { started, release, deliver: () => { entered(); return gate; } };
}

const display = { resolution: "blocked", depth: "absent" };
const components = { ...display, platform: "absent", vendor: "absent", touch: "absent",
  processors: "absent", languages: "absent", timezone: "absent" };

for (const [consent, start, values] of [
  ["display-v3", startDisplayCheck, display], ["components-v2", startDiagnostics, components],
] as const) {
  it(`${consent} shares one deadline across visits and sends relative time only for display`, async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    const launched = Date.now();
    const codes: string[] = [];
    const app = await start({ onCode: code => codes.push(code), onReport: () => {} });
    const post = (path: string, body: object) => fetch(app.url + path, {
      method: "POST", headers: { Origin: app.url, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    try {
      for (const remaining of [1_700_000, 400]) {
        vi.setSystemTime(launched + 1_800_000 - remaining);
        const grant = await (await post("/start", { code: codes.at(-1), consent })).json();
        const { permit, salt, ...timing } = grant;
        expect(timing).toEqual(consent === "display-v3"
          ? { remainingMs: remaining } : { expiresAt: launched + 1_800_000 });
        expect((await post("/finish", { permit, phase: "complete", values })).status).toBe(200);
      }
    } finally {
      app.stop();
      vi.useRealTimers();
    }
  });

  it(`${consent} rejects startup if delivery of the first code outlasts the pair`, async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    const delivery = delayedDelivery();
    const listen = vi.spyOn(Server.prototype, "listen");
    try {
      const startup = start({ onCode: delivery.deliver, onReport: () => {} });
      await delivery.started;
      vi.setSystemTime(Date.now() + 1_800_000);
      delivery.release();
      await expect(startup.then(app => app.stop())).rejects.toThrow(/expired/i);
      expect(listen.mock.instances[0]).toMatchObject({ listening: false });
    } finally {
      delivery.release();
      listen.mockRestore();
      vi.useRealTimers();
    }
  });

  for (const end of ["stop", "expiry"]) {
    it(`${consent} returns gone when ${end} occurs during second-code delivery`, async () => {
      vi.useFakeTimers({ toFake: ["Date"] });
      const delivery = delayedDelivery();
      let first = "", reported = false;
      const app = await start({
        onCode: code => {
          if (first) return delivery.deliver();
          first = code;
        },
        onReport: () => { reported = true; },
      });
      const post = (path: string, body: object) => fetch(app.url + path, {
        method: "POST", headers: { Origin: app.url, "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      try {
        const grant = await post("/start", { code: first, consent });
        const { permit } = await grant.json();
        const pending = post("/finish", { permit, phase: "complete", values });
        await delivery.started;
        if (end === "stop") app.stop();
        else vi.setSystemTime(Date.now() + 1_800_000);
        delivery.release();
        const response = await pending;
        expect(response.status).toBe(410);
        expect(await response.text()).toBe("");
        expect(reported).toBe(false);
        expect((await fetch(app.url).catch(() => null))?.ok ?? false).toBe(false);
      } finally {
        delivery.release();
        app.stop();
        vi.useRealTimers();
      }
    });
  }
}

it("closes the listener if the first code cannot reach the operator during startup", async () => {
  // Capture the real listener, since startup fails before it can return a stop handle.
  const listen = vi.spyOn(Server.prototype, "listen");
  try {
    await expect(startDisplayCheck({
      onCode: () => { throw Error("operator unavailable"); }, onReport: () => {},
    })).rejects.toThrow("operator unavailable");
    expect(listen.mock.instances[0]).toMatchObject({ listening: false });
  } finally {
    for (const server of listen.mock.instances) if (server instanceof Server && server.listening) server.close();
    listen.mockRestore();
  }
});

for (const failure of ["second code", "report"]) {
  it(`ends the pair without a success receipt if the ${failure} cannot reach the operator`, async () => {
    const codes: string[] = [];
    const app = await startDisplayCheck({
      onCode: code => {
        if (codes.length && failure === "second code") throw Error("operator unavailable");
        codes.push(code);
      },
      onReport: () => { throw Error("operator unavailable"); },
    });
    const post = (path: string, data: object) => fetch(app.url + path, {
      method: "POST", headers: { Origin: app.url, "Content-Type": "application/json" }, body: JSON.stringify(data),
    });
    async function visit() {
      const grant = await post("/start", { code: codes.at(-1), consent: "display-v3" });
      const { permit } = await grant.json();
      return post("/finish", { permit, phase: "complete", values: { resolution: "blocked", depth: "absent" } });
    }
    try {
      if (failure === "report") expect((await visit()).status).toBe(200);
      const response = await visit();
      expect(response.status).toBe(500);
      expect(await response.text()).toBe("");
      expect((await fetch(app.url).catch(() => null))?.ok ?? false).toBe(false);
    } finally {
      app.stop();
    }
  });
}

it("uses a trusted loopback TLS connection and enforces the exact host and HTTPS origin", async () => {
  const dir = mkdtempSync(join(tmpdir(), "display-test-"));
  const cert = join(dir, "cert.pem"), key = join(dir, "key.pem");
  try {
    // Ephemeral fixture. Only this request client trusts it, with hostname checks still on.
    execFileSync("openssl", ["req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
      "-nodes", "-days", "1", "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1,DNS:localhost",
      "-keyout", key, "-out", cert], { stdio: "ignore" });
    for (const bind of ["10.0.0.1", "172.31.0.1", "192.168.0.1"]) {
      await expect(loadDisplayTLS({ bind, cert, key })).rejects.toThrow(/Certificate does not cover/);
    }
    const child = spawn(process.execPath, ["ops/display-check.mjs", "--bind", "127.0.0.1", "--cert", cert, "--key", key]);
    const exit = once(child, "exit");
    const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
    try {
      await lines.next();
      await lines.next();
      const code = (await lines.next()).value?.split(" ").pop();
      const url = (await lines.next()).value?.split(" ").pop() ?? "";
      expect(url).toMatch(/^https:\/\/127\.0\.0\.1:\d+$/);
      const host = new URL(url).host;
      const send = (origin: string, authority = host) => new Promise<number | undefined>((resolve, reject) => {
        const req = request(url + "/start", {
          method: "POST", ca: readFileSync(cert), servername: "localhost",
          headers: { Host: authority, Origin: origin, "Content-Type": "application/json" },
        }, res => { res.resume(); resolve(res.statusCode); });
        req.on("error", reject);
        req.end(JSON.stringify({ code, consent: "display-v3" }));
      });
      expect(await send(url, "unrelated.invalid")).toBe(403);
      expect(await send("http://" + host)).toBe(403);
      expect(await send("https://unrelated.invalid")).toBe(403);
      expect(await send(url)).toBe(200);
      expect(await send(url)).toBe(403);
    } finally {
      if (child.exitCode === null) child.kill("SIGTERM");
      await exit;
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

it("never falls back to HTTP for incomplete or repeated HTTPS options", () => {
  for (const args of [
    ["--bind", "127.0.0.1"], ["--cert", "missing", "--key", "missing"],
    ["--bind", "127.0.0.1", "--bind", "127.0.0.1", "--key", "missing", "--cert", "missing"],
    ["--unknown"],
  ]) {
    const child = spawnSync(process.execPath, ["ops/display-check.mjs", ...args], { encoding: "utf8", timeout: 2000 });
    expect(child.status).toBe(2);
    expect(child.stdout).toBe("");
    expect(child.stderr).toContain("--bind");
  }
});

it("rejects public, wildcard, ambiguous and non-literal addresses before opening any files or sockets", async () => {
  for (const bind of ["0.0.0.0", "::", "localhost", "127.1", "10.01.2.3", "127.0.0.2",
    "172.32.0.1", "192.0.2.1", "100.64.0.1", "169.254.1.1", "203.0.113.5"]) {
    const server = startDisplayCheck({
      https: { bind, cert: "missing", key: "missing" },
      onCode: () => {}, onReport: () => {},
    });
    await expect(server.then(s => s.stop())).rejects.toThrow(/private IPv4/);
  }
});

it("serves only the local assets and accepts bounded same-origin requests for the two display tags", async () => {
  const codes: string[] = [], reports: object[] = [];
  const app = await startDisplayCheck({ onCode: code => codes.push(code), onReport: report => reports.push(report) });
  const post = (path: string, data: object | string, origin = app.url) => fetch(app.url + path, {
    method: "POST", headers: { Origin: origin, "Content-Type": "application/json" },
    body: typeof data === "string" ? data : JSON.stringify(data),
  });
  try {
    const page = await fetch(app.url);
    expect(page.headers.get("Cache-Control")).toContain("no-store");
    expect(page.headers.get("Content-Security-Policy")).toContain("frame-ancestors 'none'");
    expect(page.headers.has("Set-Cookie")).toBe(false);
    expect(await page.text()).not.toContain(codes[0]);
    for (const path of ["/report", "/intake", "/?query", "/measure.js"]) {
      expect((await fetch(app.url + path)).status).toBe(404);
    }
    const ticket = { code: codes[0], consent: "display-v3" };
    expect((await post("/start", ticket, "https://unrelated.invalid")).status).toBe(403);
    expect((await post("/start", "x".repeat(2049))).status).toBe(413);
    expect((await post("/start", '{"code":"extra",' + JSON.stringify(ticket).slice(1))).status).toBe(400);
    expect((await post("/start", { ...ticket, consent: "components-v2" })).status).toBe(403);
    const responses = await Promise.all([post("/start", ticket), post("/start", ticket)]);
    expect(responses.map(r => r.status).sort()).toEqual([200, 403]);
    const { permit } = await responses.find(r => r.ok)!.json();
    const finish = { permit, phase: "complete", values: { resolution: "b".repeat(64), depth: "timeout" } };
    expect((await post("/finish", { ...finish, marker: false })).status).toBe(403);
    expect(await (await post("/finish", finish)).json()).toEqual({ status: "waiting" });
    expect((await post("/finish", finish)).status).toBe(403);
    expect((await post("/active", { permit })).status).toBe(403);
    const second = await (await post("/start", { ...ticket, code: codes[1] })).json();
    const receipt = await post("/finish", { ...finish, permit: second.permit });
    expect(await receipt.json()).toEqual({ status: "complete" });
    expect(reports).toHaveLength(1);
    expect(JSON.stringify(reports)).not.toMatch(/[a-f0-9]{32}/);
    expect((await fetch(app.url).catch(() => null))?.ok ?? false).toBe(false);
  } finally {
    app.stop();
  }
});
