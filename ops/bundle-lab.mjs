// @ts-check
// Single module for the dashboard editor. No credentials, codes or roster in this build.
import { fileURLToPath } from "node:url";
import { build as bundle } from "esbuild";
import { build as vite } from "vite";
import { labConfig, v4LabConfig } from "./build-lab.mjs";
import { assetPath } from "../worker/policy.mjs";

/** @param {string} host */
export async function bundleLab(host) {
  if (!/^(?:[a-z\d](?:[a-z\d-]{0,61}[a-z\d])?\.){2}workers\.dev$/.test(host)) {
    throw new Error("Expected one concrete workers.dev host");
  }
  /** @type {Record<string,string>} */
  const files = {};
  for (const [entry, config] of Object.entries({"/":labConfig, "/v4":v4LabConfig})) {
    const built = await vite({ ...config, logLevel: "silent", build: {...config.build, write:false} });
    if (!("output" in built)) throw new Error("Expected one lab build per entry");
    for (const item of built.output) {
      const path = item.fileName === "index.html" ? entry : "/" + item.fileName;
      if (path !== entry && !assetPath.test(path)) throw new Error("Unexpected output");
      const value = item.type === "chunk" ? item.code : item.source;
      const contents = typeof value === "string" ? value : new TextDecoder().decode(value);
      if (Object.hasOwn(files,path) && files[path] !== contents) throw new Error("Asset collision");
      files[path] = contents;
    }
  }
  if (!files["/"]?.includes("Fieldbook device lab") || !files["/v4"]?.includes("Safari study")
      || !Object.keys(files).some(k=>k.startsWith("/assets/measure-"))) {
    throw new Error("Incomplete participant site");
  }
  const result = await bundle({
    entryPoints:[fileURLToPath(new URL("../worker/lab.ts",import.meta.url))],
    format:"esm", target:"es2022", bundle:true, minify:true, write:false,
    legalComments:"inline", sourcemap:false, logLevel:"silent",
    define:{__LAB_ASSETS__:JSON.stringify(files),__LAB_HOST__:JSON.stringify(host)}
  });
  return result.outputFiles[0].text;
}
if (import.meta.main) process.stdout.write(await bundleLab(process.argv[2]));
