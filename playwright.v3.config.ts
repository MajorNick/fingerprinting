import { defineConfig } from "@playwright/test";

// These checks start their own one-pair listeners or open the offline HTML.
// The full collector suite keeps its existing Chromium and server config.
export default defineConfig({
  testDir: "./test",
  testMatch: ["**/display.spec.ts", "**/diagnostics.spec.ts", "**/v3-report.spec.ts", "**/v4-report.spec.ts"],
  workers: 2,
  projects: [
    {
      name: "chromium",
      use: {
        browserName: "chromium",
        launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
      },
    },
    {
      name: "webkit",
      use: {
        browserName: "webkit",
        launchOptions: { executablePath: process.env.PLAYWRIGHT_WEBKIT_EXECUTABLE_PATH },
      },
    },
  ],
});
