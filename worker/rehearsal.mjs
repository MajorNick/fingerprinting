// @ts-check
// Only the private local coordinator imports this file. Never bundle it for the Worker.
import { once } from "node:events";
import { access, mkdtemp, readFile, rm, statfs } from "node:fs/promises";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { Log, LogLevel, Miniflare } from "miniflare";
import { assetPath, headers, maxBytes } from "./policy.mjs";

const host = "127.0.0.1";
/** @param {string} path */
const localFile = path => fileURLToPath(new URL(path, import.meta.url));

/** @param {{studyKey: string}} options */
export async function openRehearsal({ studyKey }) {
  if (typeof studyKey !== "string" || !/^[a-f0-9]{64}$/.test(studyKey)) throw Error("Invalid study key");
  await access(localFile("../dist/index.html"));
  const source = (await build({
    entryPoints: [localFile("./index.ts")], bundle: true, format: "esm", write: false, logLevel: "silent",
  })).outputFiles[0].text;
  const migration = await readFile(localFile("./migrations/0001.sql"), "utf8");

  // Miniflare implements D1 with SQLite files. Keep them in a private RAM
  // directory on this Linux rehearsal host and never fall back to disk.
  if ((await statfs("/dev/shm")).type !== 0x01021994) throw Error("Rehearsal requires tmpfs");
  const storage = await mkdtemp("/dev/shm/fieldbook-");
  /** @type {Miniflare | undefined} */
  let runtime;
  async function close() {
    try { await runtime?.dispose(); }
    finally { await rm(storage, { recursive: true, force: true }); }
  }
  try {
    runtime = new Miniflare({
      host, port: 0, cf: false, logRequests: false, log: new Log(LogLevel.NONE),
      enableDevRegistry: false, unsafeLocalExplorer: false, telemetry: { enabled: false },
      resourcePersistencePath: storage,
      workers: [{
        config: {
          name: "fieldbook", compatibilityDate: "2026-12-01",
          manifest: { mainModule: "index.mjs", modules: { "index.mjs": { type: "esm", contents: source } } },
          env: {
            DB: { type: "d1", id: "local" },
            STUDY_KEY: { type: "text", value: studyKey },
            ASSETS: { type: "assets" },
          },
          assets: { directory: localFile("../dist"), hasUserWorker: true, runWorkerFirst: true },
        },
        dev: { outboundService: { type: "fetcher", handler: () => { throw Error("Offline"); } } },
      }],
    });
    const db = await runtime.getD1Database("DB");
    const statements = migration.split(";").filter(sql => sql.trim()).map(sql => db.prepare(sql));
    await db.batch(statements);
    return { db, dispatchFetch: runtime.dispatchFetch.bind(runtime), close };
  } catch {
    await close();
    throw Error("Failed to start local intake");
  }
}

// Send only the client fields the Worker needs. Keep emulator metadata,
// forwarding headers, cookies and administrative operations off this origin.
/**
 * @param {import("node:http").IncomingMessage} req
 * @param {import("node:http").ServerResponse} res
 * @param {string} origin
 * @param {import("miniflare").DispatchFetch} dispatchFetch
 */
async function serve(req, res, origin, dispatchFetch) {
  /** @param {number} status @param {string} error */
  const reject = (status, error) => {
    res.writeHead(status, { ...headers, "Content-Type": "application/json" });
    res.end(JSON.stringify({ error }));
  };
  try {
    if (req.headers.host !== origin.slice("http://".length)) return reject(403, "forbidden");
    if (req.url !== "/" && req.url !== "/v1/visits" && !assetPath.test(req.url ?? "")) return reject(404, "missing");
    if (!["GET", "HEAD", "POST"].includes(req.method ?? "")) return reject(405, "method");
    /** @type {Parameters<import("miniflare").DispatchFetch>[1]} */
    const init = { method: req.method, headers: {} };
    if (req.method === "POST") {
      if (req.headers.origin !== origin) return reject(403, "forbidden");
      if (Number(req.headers["content-length"]) > maxBytes) return reject(413, "oversize");
      const chunks = [];
      let size = 0;
      for await (const chunk of req) {
        size += chunk.length;
        if (size > maxBytes) return reject(413, "oversize");
        chunks.push(chunk);
      }
      init.headers = { Origin: origin, "Content-Type": req.headers["content-type"] ?? "" };
      init.body = Buffer.concat(chunks);
    }
    const response = await dispatchFetch(origin + req.url, init);
    const bytes = await response.arrayBuffer();
    res.writeHead(response.status, {
      ...headers, "Content-Type": response.headers.get("Content-Type") ?? "application/octet-stream",
    });
    res.end(req.method === "HEAD" ? undefined : Buffer.from(bytes));
  } catch {
    reject(503, "unavailable");
  }
}

/** @param {{studyKey:string, port?:number}} options */
export async function startParticipant({ studyKey, port = 0 }) {
  if (!Number.isInteger(port) || port < 0 || port > 65535) throw Error("Invalid port");
  const { db, dispatchFetch, close } = await openRehearsal({ studyKey });
  const server = createServer((req, res) => serve(req, res, url, dispatchFetch));
  let url = "";
  try {
    server.listen(port, host);
    await once(server, "listening");
    const address = server.address();
    if (!address || typeof address === "string") throw Error("Invalid address");
    url = `http://${host}:${address.port}`;
    return {
      url, db,
      async close() {
        const stopped = new Promise(resolve => server.close(resolve));
        server.closeAllConnections();
        await stopped;
        await close();
      },
    };
  } catch {
    server.close();
    await close();
    throw Error("Failed to start participant server");
  }
}

export { snapshotIntake, purgeDigests, expireIntake } from "./transfer.mjs";
