// @ts-check
// Explicit, read-only preflight. Never evaluate client JS or submit a profile or visit.
import { readFile } from "node:fs/promises";
import { isDeepStrictEqual } from "node:util";
import { headers } from "../worker/policy.mjs";
import { output } from "./build-v6.mjs";
import { release } from "./bundle-v6.mjs";

/** @param {Awaited<ReturnType<typeof import("./bundle-v6.mjs").release>>} release
 *  @param {(url:string, init:RequestInit) => Promise<Response>} request */
export async function verifyPublic(release, request) {
  const policy = {...headers, "X-Robots-Tag":"noindex, nofollow, noarchive"};
  const absent = ["/","/v4","/v6/","/v6/issue","/v1/check","/v1/visits","/v6/report","/v6/delete","/v6?probe"];
  const paths = [...Object.keys(release.assets), ...absent, "/v6/check", "/v6/visits"];
  for (const path of paths) {
    const url = "https://"+release.host+path;
    const response = await request(url, {method:"GET", redirect:"error", credentials:"omit",
      cache:"no-store", signal:AbortSignal.timeout(10000)});
    const asset = Object.hasOwn(release.assets, path);
    if (response.redirected || response.status !== (asset ? 200 : absent.includes(path) ? 404 : 405)) {
      throw Error("Unexpected route response at "+path);
    }
    for (const [name,value] of Object.entries(policy)) {
      if (response.headers.get(name) !== value) throw Error("Unexpected "+name+" at "+path);
    }
    if (["location","set-cookie","accept-ch"].some(h=>response.headers.has(h))) {
      throw Error("Unexpected state or redirect at "+path);
    }
    if (asset) {
      const type = path === "/v6" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
      if (response.headers.get("content-type") !== type+"; charset=utf-8") {
        throw Error("Unexpected media type at "+path);
      }
    }
    const bytes = Buffer.from(await response.arrayBuffer());
    if (!bytes.equals(Buffer.from(asset ? release.assets[path] : ""))) {
      throw Error("Unexpected asset bytes at "+path);
    }
  }
  return paths.length;
}

if (import.meta.main) {
  const host = process.argv[2];
  if (process.argv.length !== 3 || host === "fieldbook-v6.example.workers.dev") {
    throw Error("Supply the authorized V6 hostname staged in dist-v6");
  }
  const bundle = await release(host);
  const {module,assets,...manifest} = bundle;
  const staged = JSON.parse(await readFile(output+"release.json","utf8"));
  if (!isDeepStrictEqual(staged,manifest) ||
      !(await readFile(output+"module/worker.mjs")).equals(Buffer.from(module))) {
    throw Error("Staged release differs from a fresh build. No requests sent.");
  }
  const n = await verifyPublic(bundle, fetch);
  console.log("Verified",Object.keys(assets).length,"public assets across",n,"GET checks.");
}
