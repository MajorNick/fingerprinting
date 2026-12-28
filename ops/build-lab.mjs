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
    // Lower only Vite 8's Safari CSS targets to keep max-width and max-height queries on iOS 16.0.
    cssTarget: ["chrome111", "edge111", "firefox114", "safari16", "ios16"],
  },
};

/** @type {import("vite").InlineConfig} */
export const v4LabConfig = {
  ...labConfig,
  root: fileURLToPath(new URL("../web/lab/v4/", import.meta.url)),
  build: { ...labConfig.build, outDir: fileURLToPath(new URL("../dist-lab/v4/", import.meta.url)) },
};

if (import.meta.main) {
  await build(labConfig);
  await build(v4LabConfig);
}
