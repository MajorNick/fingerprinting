// @ts-check
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { startDisplayCheck } from "./diagnostics.mjs";
export { startDisplayCheck };

function httpsOptions() {
  if (process.argv.length === 2) return;
  const { values: { bind, cert, key }, tokens } = parseArgs({
    tokens: true,
    options: { bind: { type: "string" }, cert: { type: "string" }, key: { type: "string" } },
  });
  if (!bind || !cert || !key || tokens.length !== 3) throw Error("Incomplete HTTPS options");
  return { bind, cert, key };
}

if (import.meta.main ?? (process.argv[1] === fileURLToPath(import.meta.url))) {
  try {
    let count = 0;
    const running = await startDisplayCheck({
      https: httpsOptions(),
      onCode: code => {
        if (!count) console.log("Fieldbook · Display check\nUse two fresh browser contexts and obtain consent on both visits. " +
          "Share each code privately. Finish within 30 minutes. Press Ctrl+C to discard the pair.");
        console.log("Visit", ++count, "code", code);
      },
      onReport: ({ comparisons }) => console.table(comparisons),
    });
    console.log("Participant", running.url);
    process.once("SIGINT", running.stop);
    process.once("SIGTERM", running.stop);
  } catch {
    console.error("Could not start the display check. For HTTPS, use a private IPv4 address and matching PEM files.\n" +
      "Usage: node ops/display-check.mjs [--bind IP --cert CERT --key KEY]");
    process.exitCode = 2;
  }
}
