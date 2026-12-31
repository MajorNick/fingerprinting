// Print the reviewed blank HTML sheets locally, with all network access disabled.
import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const root = new URL("../", import.meta.url);
const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH });
try {
  await mkdir(new URL("output/pdf/", root), { recursive: true });
  const page = await browser.newPage({ offline: true, javaScriptEnabled: false, serviceWorkers: "block" });
  for (const panel of ["android", "safari-normal", "safari-private"]) {
    await page.goto(new URL(`docs/study/v6/${panel}.html`, root).href);
    await page.pdf({
      preferCSSPageSize: true,
      printBackground: true,
      path: fileURLToPath(new URL(`output/pdf/v6-${panel}.pdf`, root)),
    });
  }
} finally {
  await browser.close();
}
