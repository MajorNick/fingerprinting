// @ts-check
import { fileURLToPath } from "node:url";
import { build } from "vite";

export const output = fileURLToPath(new URL("../dist-v6/", import.meta.url));
/** @type {import("vite").InlineConfig} */
export const config = {
  root:fileURLToPath(new URL("../web/v6/", import.meta.url)),
  configFile:false, publicDir:false, envDir:false, base:"/v6/", mode:"v6",
  build:{outDir:output+"site/", emptyOutDir:true, modulePreload:false,
    cssTarget:["chrome111","safari16","ios16"], target:["chrome111","safari16","ios16"]},
};
if (import.meta.main) await build(config);
