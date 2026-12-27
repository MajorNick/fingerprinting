// @ts-check
// Miniflare registers process.exit() on SIGINT and SIGTERM. Isolate those
// handlers from the stdio supervisor so both signals can drain D1 and await
// the exact same cleanup as EOF, even when interrupted during startup.
import { Worker } from "node:worker_threads";

const child = new Worker(new URL("./rehearsal-worker.mjs", import.meta.url), {
  stdin: true, stdout: true, stderr: true,
});
const stop = () => {
  process.stdin.unpipe();
  process.stdin.destroy();
  child.stdin?.end();
};
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
process.stdout.on("error", stop);
child.on("error", () => { process.exitCode = 1; });
child.on("exit", code => {
  if (code) process.exitCode = 1;
  stop();
});
child.stderr.resume();
child.stdout.pipe(process.stdout);
if (child.stdin) process.stdin.pipe(child.stdin);
