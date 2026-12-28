// @ts-check
// Standalone, local-only exercise. Nothing here is bundled into the Worker.
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { basename } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { DiagnosticPair, lifetime } from "./diagnostic-pair.mjs";

const policy = {
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
  "X-Content-Type-Options": "nosniff",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; " +
    "connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
};

async function assets() {
  const root = new URL("../web/diagnostics/", import.meta.url);
  const built = await build({
    entryPoints: [fileURLToPath(new URL("main.ts", root))],
    bundle: true, write: false, format: "esm", splitting: true, outdir: "memory",
    chunkNames: "[name]", target: "es2022",
  });
  const files = new Map(built.outputFiles.map(file => [
    "/" + basename(file.path), { type: "text/javascript", bytes: file.contents },
  ]));
  files.set("/", { type: "text/html", bytes: await readFile(new URL("index.html", root)) });
  files.set("/visit.css", { type: "text/css", bytes: await readFile(new URL("../visit.css", root)) });
  files.set("/local.css", { type: "text/css", bytes: await readFile(new URL("local.css", root)) });
  return files;
}

/** @typedef {Extract<ReturnType<DiagnosticPair["accept"]>, {status: "complete"}>} Comparison */

/**
 * @param {{onCode: (code: string) => void, onReport: (result: Comparison) => void}} callbacks
 */
export async function startDiagnostics({ onCode, onReport }) {
  const files = await assets();
  const pair = new DiagnosticPair();
  /** @type {Set<import("node:http").ServerResponse>} */
  const watchers = new Set();
  let url = "";
  const server = createServer({ requestTimeout: 5000, headersTimeout: 5000 }, async (req, res) => {
    /** @param {number} status @param {unknown} [body] */
    function respond(status, body) {
      res.writeHead(status, { ...policy, "Content-Type": "application/json" });
      res.end(body === undefined ? "" : JSON.stringify(body));
    }
    try {
      const path = req.url ?? "";
      if (!url || req.headers.host !== url.slice(7)) return respond(403);
      if (req.method === "GET") {
        const asset = files.get(path);
        if (!asset) return respond(404);
        res.writeHead(200, { ...policy, "Content-Type": asset.type + "; charset=utf-8" });
        res.end(asset.bytes);
        return;
      }
      if (req.method !== "POST" || !["/start", "/active", "/watch", "/finish", "/withdraw"].includes(path)) return respond(404);
      if (req.headers.origin !== url || req.headers["content-type"] !== "application/json") return respond(403);
      // This client sends only small, compact JSON with a known byte length.
      const size = Number(req.headers["content-length"]);
      if (!Number.isInteger(size) || size > 2048) return respond(413);
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      const text = Buffer.concat(chunks).toString("utf8");
      const data = JSON.parse(text);
      if (JSON.stringify(data) !== text) return respond(400);
      if (path === "/start") {
        const access = pair.begin(data);
        return access ? respond(200, access) : respond(403);
      }
      if (path === "/active") return respond(pair.allows(data) ? 204 : 403);
      if (path === "/watch") {
        if (!pair.allows(data, true)) return respond(403);
        // Hold one authenticated request open until the pair ends or the page leaves.
        watchers.add(res);
        res.once("close", () => watchers.delete(res));
        return;
      }
      if (path === "/withdraw") {
        if (!pair.withdraw(data)) return respond(403);
        respond(204);
        stop();
        return;
      }
      const result = pair.accept(data);
      if (!result) return respond(403);
      if (result.status === "complete") {
        respond(200, { status: result.status });
        stop();
        onReport(result);
        return;
      }
      const next = pair.code;
      if (!next) {
        respond(410);
        stop();
        return;
      }
      respond(200, { status: result.status });
      onCode(next);
    } catch {
      if (!res.headersSent) respond(400);
    }
  });

  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  if (!address || typeof address === "string" || !pair.code) throw Error("Loopback unavailable");
  url = "http://127.0.0.1:" + address.port;
  const timer = setTimeout(stop, lifetime);
  let closing = false;
  function stop() {
    if (closing) return;
    closing = true;
    clearTimeout(timer);
    pair.close();
    for (const res of watchers) res.writeHead(204, policy).end();
    watchers.clear();
    server.close();
  }
  onCode(pair.code);
  return { url, stop };
}

// Node 24.0 and 24.1 do not expose import.meta.main.
if (import.meta.main ?? (process.argv[1] === fileURLToPath(import.meta.url))) {
  console.log("Fieldbook · Local component check\nOpen the link in a fresh browser context for each visit on this computer. " +
    "Pass each code privately, one at a time. Finish within 30 minutes. " +
    "If cancelled, press Ctrl+C to discard the pair. Restart with ./start-study --diagnostics.");
  let count = 0;
  const running = await startDiagnostics({
    onCode: code => console.log("Visit", ++count, "code", code),
    onReport: ({ phases, comparisons }) => {
      console.log("\nCollection stages", phases.join(" / "));
      console.table(comparisons);
      console.log("Comparison complete. The two sets of codes have been discarded. No identity decision was made.");
    },
  });
  console.log("Participant", running.url);
  process.once("SIGINT", running.stop);
  process.once("SIGTERM", running.stop);
}
