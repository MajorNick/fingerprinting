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
    command: "npm run build && python3 -m http.server 41839 --bind 127.0.0.1 --directory dist",
    url: baseURL,
    stderr: "ignore",
  },
});
