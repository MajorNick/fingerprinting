import { defineConfig } from "@playwright/test"

export default defineConfig({
  testDir: "./test",
  testMatch: "**/v5-report.spec.ts",
  workers: 2,
  projects: (["chromium", "webkit"] as const).map(browserName => ({
    name: browserName,
    use: {
      browserName,
      launchOptions: { executablePath: process.env["PLAYWRIGHT_" + browserName.toUpperCase() + "_EXECUTABLE_PATH"] },
    },
  })),
})
