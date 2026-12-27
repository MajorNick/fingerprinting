// @ts-check
// One disposable Worker. Never load this module on a participant origin.
import { createInterface } from "node:readline";
import { startParticipant, snapshotIntake, expireIntake, purgeDigests } from "../worker/rehearsal.mjs";

const messages = createInterface({ input: process.stdin, terminal: false });
/** @type {Awaited<ReturnType<typeof startParticipant>> | undefined} */
let worker;
const stop = () => {
  messages.close();
  process.stdin.destroy();
};
process.stdout.on("error", stop);

/** @param {unknown} value @param {string[]} keys */
function exact(value, keys) {
  return value !== null && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === keys.length && keys.every(k => Object.hasOwn(value, k));
}
/** @param {unknown} value */
function digest(value) {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

/** @param {Record<string, unknown>} message */
async function command(message) {
  if (!worker && message.op === "start" && exact(message, ["op", "key", "tickets"])) {
    const { tickets, key } = message;
    if (typeof key !== "string" || !digest(key) || !Array.isArray(tickets) ||
        !tickets.length || tickets.length > 140 || !tickets.every(row =>
          exact(row, ["digest", "valid_from", "valid_until"]) && digest(row.digest) &&
          Number.isSafeInteger(row.valid_from) && row.valid_from >= 0 &&
          Number.isSafeInteger(row.valid_until) && row.valid_until > row.valid_from)) throw Error();
    worker = await startParticipant({ studyKey: key });
    const { db, url } = worker;
    await db.batch(tickets.map(row =>
      db.prepare("INSERT INTO tickets(digest,valid_from,valid_until) VALUES (?,?,?)")
        .bind(row.digest, row.valid_from, row.valid_until)));
    return { url };
  }
  if (!worker) throw Error();
  const { db } = worker;
  if (message.op === "snapshot" && exact(message, ["op"])) return snapshotIntake(db);
  if (message.op === "expire" && exact(message, ["op"])) return (await expireIntake(db)).expired;
  if (message.op === "purge" && exact(message, ["op", "digests"]) &&
      Array.isArray(message.digests) && message.digests.length <= 140 &&
      message.digests.every(digest)) return purgeDigests(db, message.digests);
  // Never erase a just-received visit when recording a no-show or decline.
  if (message.op === "revoke_unused" && exact(message, ["op", "digest"]) && digest(message.digest)) {
    const removed = await db.prepare(`DELETE FROM tickets WHERE digest = ?
      AND NOT EXISTS (SELECT 1 FROM redemptions WHERE digest = tickets.digest)`)
      .bind(message.digest).run();
    return removed.meta.changes === 1;
  }
  throw Error();
}

try {
  for await (const line of messages) {
    if (line.length > 32768) throw Error();
    const message = JSON.parse(line);
    if (message.op === "close" && exact(message, ["op"])) break;
    const result = await command(message);
    process.stdout.write(JSON.stringify({ result }) + "\n");
  }
} catch {
  process.stdout.write('{"error":"unavailable"}\n');
  process.exitCode = 1;
} finally {
  stop();
  try { await worker?.close(); }
  catch { process.exitCode = 1; }
  process.exit(process.exitCode ?? 0);
}
