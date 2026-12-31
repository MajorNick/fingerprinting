// @ts-check
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { build as vite } from "vite";
import { config, output } from "./build-v6.mjs";

const worker = fileURLToPath(new URL("../worker/v6/index.ts",import.meta.url));
const migration = new URL("../worker/v6/migrations/0001.sql",import.meta.url);
const placeholder = "FIELDBOOK_V6_RELEASE_ID";

/** @param {string|Buffer} data */
const hash = data => createHash("sha256").update(data).digest("hex");

/** @param {string} host */
export async function release(host) {
  if (typeof host !== "string" || !/^(?:[a-z\d](?:[a-z\d-]{0,61}[a-z\d])?\.){2}workers\.dev$/.test(host)
      || host === "fieldbook-q7.nika-tchighladze.workers.dev") throw Error("Choose a dedicated V6 host");
  const built = await vite({...config, logLevel:"silent", build:{...config.build, write:false}});
  if (!("output" in built)) throw Error("Expected a single site");
  /** @type {Record<string,string>} */
  const assets = {};
  for (const item of built.output) {
    const path = item.fileName === "index.html" ? "/v6" : "/v6/"+item.fileName;
    if (path !== "/v6" && !/^\/v6\/assets\/(?:index|measure)-[a-zA-Z0-9_-]+\.(css|js)$/.test(path)) {
      throw Error("Unexpected participant asset");
    }
    if (Object.hasOwn(assets,path)) throw Error("Duplicate asset");
    const contents = item.type === "chunk" ? item.code : item.source;
    assets[path] = typeof contents === "string" ? contents : new TextDecoder().decode(contents);
  }
  if (!assets["/v6"]?.includes(placeholder) || !Object.keys(assets).some(k=>k.includes("/measure-"))) {
    throw Error("Missing release stamp or lazy reader");
  }
  const bundled = await build({
    entryPoints:[worker], format:"esm", target:"es2022", bundle:true, minify:true, write:false,
    logLevel:"silent", sourcemap:false, legalComments:"inline",
    // Dashboard auto-indent changes bytes inside multiline template strings.
    supported:{"template-literal":false},
    define:{__V6_HOST__:JSON.stringify(host), __V6_BUILD__:JSON.stringify(placeholder),
            __V6_ASSETS__:JSON.stringify(assets)},
  });
  // Stamp the client and the Worker from one digest of the unstamped module and schema.
  const schema = hash(await readFile(migration));
  const text = bundled.outputFiles[0].text.trimEnd();
  if (/[\r\n]/.test(text)) throw Error("V6 dashboard transfer must fit one line");
  const buildId = hash(text+"\n"+schema);
  assets["/v6"] = assets["/v6"].replaceAll(placeholder, buildId);
  const module = text.replaceAll(placeholder, buildId);
  return {build:buildId, module, assets, schema, sha256:hash(module), host};
}

if (import.meta.main) {
  const stdoutOnly = process.argv[3] === "--stdout-only";
  if (process.argv.length !== (stdoutOnly ? 4 : 3)) throw Error("Supply a V6 host and optional --stdout-only");
  const {module,assets,...manifest} = await release(process.argv[2]);
  if (!stdoutOnly) {
    await mkdir(output+"module", {recursive:true});
    await writeFile(output+"module/worker.mjs",module);
    await writeFile(output+"release.json",JSON.stringify(manifest,null,2)+"\n");
  }
  process.stdout.write(module);
}
