import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./test",
  testMatch: "**/v6-*.spec.ts",
  workers: 2,
  use: { offline:true, serviceWorkers:"block" },
  projects: (["chromium", "webkit"] as const).map(browserName => ({
    name:browserName,
    use:{ browserName, launchOptions:{
      executablePath:process.env["PLAYWRIGHT_" + browserName.toUpperCase() + "_EXECUTABLE_PATH"],
    }},
  })),
});
