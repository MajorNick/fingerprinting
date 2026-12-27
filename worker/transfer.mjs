// @ts-check
// Operator-only D1 operations. This module is never imported by the Worker.
/** @typedef {import("@cloudflare/workers-types").D1Database} DB */

const currentTime = () => Math.floor(Date.now() / 1000);
/** @param {number} now */
function cutoff(now) {
  if (!Number.isSafeInteger(now) || now < 0) throw Error("Invalid time");
  return now - 48 * 3600;
}

/** Restricted input to the coordinator, not a scoring file. @param {DB} db */
export async function snapshotIntake(db, now = currentTime()) {
  const after = cutoff(now);
  const eligible = "WHERE receipt IN (SELECT receipt FROM quality WHERE received_at > ?)";
  const [joins, evidence, quality, consents] = await db.batch([
    db.prepare(`SELECT digest, receipt FROM redemptions LEFT JOIN quality USING(receipt)
      WHERE received_at > ? OR received_at IS NULL`).bind(after),
    db.prepare(`SELECT receipt, observation FROM evidence ${eligible}`).bind(after),
    db.prepare("SELECT receipt, received_at, freshness, address_tag, operator_tag FROM quality WHERE received_at > ?").bind(after),
    db.prepare(`SELECT receipt, revision, canvas FROM consents ${eligible}`).bind(after),
  ]);
  if ([evidence, quality, consents].some(channel => channel.results.length !== joins.results.length)) {
    throw Error("Incomplete visit");
  }
  const observations = /** @type {{ receipt: string, observation: string }[]} */ (evidence.results);
  const choices = /** @type {{ receipt: string, revision: string, canvas: number }[]} */ (consents.results);
  return {
    joins: joins.results,
    evidence: observations.map(({receipt, observation}) => ({ receipt, observation: JSON.parse(observation) })),
    quality: quality.results,
    consents: choices.map(({receipt, revision, canvas}) => ({ receipt, revision, canvas: canvas === 1 })),
  };
}

/**
 * Remove verified exports or revoked codes in one transaction. Foreign keys
 * remove all visits for the supplied tickets, even if already redeemed.
 * @param {DB} db
 * @param {string[]} digests
 */
export async function purgeDigests(db, digests) {
  if (!Array.isArray(digests) || digests.some(id => typeof id !== "string" || !/^[0-9a-f]{64}$/.test(id))) {
    throw Error("Invalid digest");
  }
  const targets = "FROM tickets WHERE digest IN (SELECT value FROM json_each(?))";
  const ids = JSON.stringify(digests);
  const [deleted, remaining, orphans] = await db.batch([
    db.prepare(`DELETE ${targets}`).bind(ids),
    db.prepare(`SELECT 1 ${targets} LIMIT 1`).bind(ids),
    db.prepare("PRAGMA foreign_key_check"),
  ]);
  if (remaining.results.length || orphans.results.length) throw Error("Unverified deletion");
  return { rowsWritten: deleted.meta.rows_written };
}

/** Delete due intake even after a failed transfer. Report losses to the supervisor. @param {DB} db */
export async function expireIntake(db, now = currentTime()) {
  const deadline = cutoff(now);
  const due = `
    SELECT digest, receipt FROM redemptions LEFT JOIN quality USING (receipt)
      WHERE received_at <= ? OR received_at IS NULL
    UNION ALL
    SELECT digest, NULL AS receipt FROM tickets
      WHERE valid_until <= ? AND NOT EXISTS (SELECT 1 FROM redemptions r WHERE r.digest = tickets.digest)`;
  const [expired, deleted] = await db.batch([
    db.prepare(due).bind(deadline, now),
    db.prepare(`DELETE FROM tickets WHERE digest IN (SELECT digest FROM (${due}))`).bind(deadline, now),
  ]);
  return { expired: expired.results, rowsWritten: deleted.meta.rows_written };
}
