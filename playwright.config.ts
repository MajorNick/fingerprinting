import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:41839";
export default defineConfig({
  testDir: "./test",
  testMatch: "**/*.spec.ts",
  use: {
    baseURL,
    browserName: "chromium",
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
  },
  webServer: {
    // Use the same installed Vite as start-study, including in Node-only runtimes.
    command: "node node_modules/vite/bin/vite.js build web --outDir ../dist --emptyOutDir " +
      "&& python3 -m http.server 41839 --bind 127.0.0.1 --directory dist",
    url: baseURL,
    stderr: "ignore",
  },
});
