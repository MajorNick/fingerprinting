// @ts-check
// Standalone, local-only exercise. Nothing here is bundled into the Worker.
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { createServer as createSecureServer } from "node:https";
import { basename } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { DiagnosticPair, lifetime } from "./diagnostic-pair.mjs";
import { loadDisplayTLS } from "./display-https.mjs";

const policy = {
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
  "X-Content-Type-Options": "nosniff",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; " +
    "connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
};

/** @param {"components-v2" | "display-v3"} consent */
async function assets(consent) {
  const root = new URL(consent === "display-v3" ? "../web/display/" : "../web/diagnostics/", import.meta.url);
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

/** @typedef {{onCode: (code: string) => void, onReport: (result: Comparison) => void}} Callbacks */

/** @param {Callbacks} callbacks */
export function startDiagnostics(callbacks) {
  return servePair(callbacks, "components-v2");
}

/** @param {Callbacks & {https?: import("./display-https.mjs").DisplayTLS}} callbacks */
export async function startDisplayCheck({ https, ...callbacks }) {
  return servePair(callbacks, "display-v3", https === undefined ? undefined : await loadDisplayTLS(https));
}

/** @param {Callbacks} callbacks @param {"components-v2" | "display-v3"} consent
 * @param {Awaited<ReturnType<typeof loadDisplayTLS>>} [tls] */
async function servePair({ onCode, onReport }, consent, tls) {
  const files = await assets(consent);
  const pair = new DiagnosticPair(Date.now, consent);
  /** @type {Set<import("node:http").ServerResponse>} */
  const watchers = new Set();
  const bind = tls?.bind ?? "127.0.0.1";
  const limits = { requestTimeout: 5000, headersTimeout: 5000 };
  const server = tls ? createSecureServer({ ...limits, cert: tls.cert, key: tls.key }) : createServer(limits);
  let host = "", url = "";
  server.on("request", async (req, res) => {
    /** @param {number} status @param {unknown} [body] */
    function respond(status, body) {
      res.writeHead(status, { ...policy, "Content-Type": "application/json" });
      res.end(body === undefined ? "" : JSON.stringify(body));
    }
    try {
      const path = req.url ?? "";
      if (!url || req.headers.host !== host) return respond(403);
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
        if (!access) return respond(403);
        if (consent !== "display-v3") return respond(200, access);
        // Phones need the remaining duration, independent of the operator's clock setting.
        const { permit, salt, expiresAt } = access;
        const remainingMs = Math.min(lifetime, expiresAt - Date.now());
        if (remainingMs <= 0) {
          stop();
          return respond(410);
        }
        return respond(200, { permit, salt, remainingMs });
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
      // Acknowledge a visit only when the operator has received its result or next code.
      try {
        if (result.status === "complete") {
          stop();
          await onReport(result);
        } else {
          const next = pair.code;
          if (!next) {
            stop();
            return respond(410);
          }
          await onCode(next);
          if (closing || pair.closed) {
            stop();
            return respond(410);
          }
        }
      } catch {
        stop();
        return respond(500);
      }
      respond(200, { status: result.status });
    } catch {
      if (!res.headersSent) respond(400);
    }
  });

  server.listen(0, bind);
  await once(server, "listening");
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
  try {
    const address = server.address();
    const first = pair.code;
    if (!address || typeof address === "string" || !first) throw Error("Local listener unavailable");
    host = bind + ":" + address.port;
    url = (tls ? "https://" : "http://") + host;
    await onCode(first);
    if (closing || pair.closed) throw Error("Pair expired during startup");
    return { url, stop };
  } catch (error) {
    stop();
    throw error;
  }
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
