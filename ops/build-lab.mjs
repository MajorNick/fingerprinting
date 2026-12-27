// @ts-check
import { fileURLToPath } from "node:url";
import { build } from "vite";

/** @type {import("vite").InlineConfig} */
export const labConfig = {
  root: fileURLToPath(new URL("../web/lab/", import.meta.url)),
  mode: "lab",
  configFile: false,
  envDir: false,
  publicDir: false,
  build: {
    outDir: fileURLToPath(new URL("../dist-lab/", import.meta.url)),
    emptyOutDir: true,
  },
};

if (import.meta.main) await build(labConfig);
