import type { D1Database } from "@cloudflare/workers-types";
import type { ClientObservation, Consent, Group } from "../web/groups";
import { networkTags } from "./edge";

export type Visit = {
  ticket: string;
  consent: Consent & { displayParts?: true };
  freshness: "fresh" | "present" | "unverified";
  observation: ClientObservation & { displayParts?: { resolution: Group; depth: Group } };
};

const utf8 = new TextEncoder();
const names = ["environment", "display", "hardware", "region", "canvas"];

function hex(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}

async function tagger(studyKey: string) {
  const bytes = Uint8Array.from(studyKey.match(/../g)!, pair => parseInt(pair, 16));
  const key = await crypto.subtle.importKey(
    "raw", bytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
  );
  return async (domain: string, value: string) => {
    const message = utf8.encode(`fieldbook:v1:${domain}\0${value}`);
    return hex(await crypto.subtle.sign("HMAC", key, message));
  };
}

export async function redeem(db: D1Database, studyKey: string, visit: Visit, edge?: Request) {
  const tag = await tagger(studyKey);
  const rekey = async (domain: string, group: Group) =>
    group.status === "available"
      ? { status: group.status, token: await tag(domain, group.token) }
      : { status: group.status };
  const groups = await Promise.all(visit.observation.groups.map((group, index) =>
    rekey("group:" + names[index], group)));
  // The optional evidence field records the additional consent. Omit it on ordinary visits.
  const parts = visit.observation.displayParts;
  const displayParts = visit.consent.displayParts && parts ? {
    resolution: await rekey("display:resolution", parts.resolution),
    depth: await rekey("display:depth", parts.depth),
  } : undefined;
  const observation = JSON.stringify({ version: 1, groups, displayParts });
  const network = await networkTags(edge, tag);
  const digest = hex(await crypto.subtle.digest("SHA-256", utf8.encode(visit.ticket)));
  const receipt = hex(crypto.getRandomValues(new Uint8Array(16)).buffer);
  const now = Math.floor(Date.now() / 1000);

  // One D1 transaction. Only the winner can select its own random receipt
  // below. Any constraint failure, including a receipt collision, rolls back.
  const winner = "FROM redemptions WHERE digest = ? AND receipt = ?";
  const [previous, inserted] = await db.batch([
    db.prepare("SELECT 1 FROM redemptions WHERE digest = ?").bind(digest),
    db.prepare(`INSERT INTO redemptions (digest, receipt)
      SELECT digest, ? FROM tickets WHERE digest = ? AND valid_from <= ? AND valid_until > ?
      ON CONFLICT(digest) DO NOTHING`).bind(receipt, digest, now, now),
    db.prepare(`INSERT INTO evidence (receipt, observation) SELECT receipt, ? ${winner}`)
      .bind(observation, digest, receipt),
    db.prepare(`INSERT INTO quality (receipt, received_at, freshness, address_tag, operator_tag)
      SELECT receipt, ?, ?, ?, ? ${winner}`)
      .bind(now, visit.freshness, network.address, network.operator, digest, receipt),
    db.prepare(`INSERT INTO consents (receipt, revision, canvas) SELECT receipt, ?, ? ${winner}`)
      .bind(visit.consent.revision, Number(visit.consent.canvas), digest, receipt),
  ]);
  if (previous.results.length) return 409;
  if (inserted.meta.changes !== 1) return 403;
  return receipt;
}
