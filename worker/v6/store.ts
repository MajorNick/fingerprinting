import type { D1Database } from "@cloudflare/workers-types";
import { fields, hex, hex32, stores, type Marker, type Observation, type Visit } from "../../web/v6/types";

export type Env = {V6_DB: D1Database; V6_KEY: string; V6_NONCE: string};
type Ticket = {marker: Marker; android: number; limited: number; valid_from: number; valid_until: number; used: number};
const bytes = (items: unknown[]) => new TextEncoder().encode(JSON.stringify(items));
const now = () => Math.floor(Date.now()/1000);

export async function authorize(env: Env, build: string, ticket: string) {
  const {V6_DB:db, V6_NONCE:nonce} = env;
  const raw = Uint8Array.from(env.V6_KEY.match(/../g)!, pair => parseInt(pair, 16));
  const key = await crypto.subtle.importKey("raw", raw, {name:"HMAC", hash:"SHA-256"}, false, ["sign"]);
  const tag = async (...data: unknown[]) => hex(await crypto.subtle.sign(
    "HMAC", key, bytes(["fieldbook-v6", nonce, ...data])));
  const source = "(SELECT installation FROM v6_intake WHERE singleton=1)";
  const installation = await db.prepare("SELECT installation FROM v6_intake WHERE singleton=1")
    .first<string>("installation");
  if (!installation || !hex32.test(installation)) return null;
  const binding = await tag("binding", build, installation);
  const digest = hex(await crypto.subtle.digest("SHA-256", bytes(["fieldbook-v6-ticket", nonce, ticket])));
  const at = now();
  const row = await db.prepare(`SELECT marker, android, limited, valid_from, valid_until,
    EXISTS (SELECT 1 FROM redemptions WHERE digest=t.digest) AS used FROM tickets t
    WHERE digest=? AND nonce=? AND build=? AND binding=? AND revoked_at IS NULL
    AND valid_from<=? AND valid_until>? AND ${source}=?`)
    .bind(digest, nonce, build, binding, at, at, installation).first<Ticket>();
  if (!row) return null;
  const profile = {build, nonce, marker:row.marker, android:!!row.android, limited:!!row.limited,
                   expires:row.valid_until};

  async function redeem(visit: Visit) {
    const {quality, consent} = visit;
    if (visit.build !== build || (consent.androidMajor && !profile.android)
        || quality.marker !== profile.marker
        || (!profile.limited && Object.values(quality.storage).includes("unavailable"))) return 403;
    const entries = await Promise.all(fields.map(async name => {
      const part = visit.observation.fields[name];
      return [name, part.status === "available"
        ? {status:part.status, token:await tag("field", name, part.token)} : {status:part.status}];
    }));
    const evidence: Observation = {version:6, fields:Object.fromEntries(entries)};
    const receipt = hex(crypto.getRandomValues(new Uint8Array(16)).buffer);
    const time = now();
    // Bind the exact record to its ticket so a later swap cannot preserve the join.
    const signature = await tag("record", build, digest, receipt, time, profile.marker,
      profile.android, profile.limited, consent.androidMajor, quality.phase,
      stores.map(k => quality.storage[k]), fields.map(k => {
        const part = evidence.fields[k];
        return [part.status, part.status === "available" ? part.token : null];
      }));
    const winner = " FROM redemptions WHERE digest=? AND receipt=?";
    const [prior, inserted] = await db.batch([
      db.prepare("SELECT 1 FROM redemptions WHERE digest=?").bind(digest),
      db.prepare(`INSERT INTO redemptions (digest,receipt,accepted_at,signature)
        SELECT digest,?,?,? FROM tickets WHERE digest=? AND nonce=? AND build=? AND binding=?
          AND valid_from=? AND valid_until=? AND marker=? AND android=? AND limited=?
          AND revoked_at IS NULL AND valid_from<=? AND valid_until>? AND ${source}=?
        ON CONFLICT(digest) DO NOTHING`)
        .bind(receipt, time, signature, digest, nonce, build, binding, row!.valid_from,
              profile.expires, profile.marker, Number(profile.android), Number(profile.limited), time, time, installation),
      db.prepare("INSERT INTO evidence SELECT receipt,?" + winner)
        .bind(JSON.stringify(evidence), digest, receipt),
      db.prepare("INSERT INTO quality SELECT receipt,?,?,?" + winner)
        .bind(quality.marker, quality.phase, JSON.stringify(quality.storage), digest, receipt),
      db.prepare("INSERT INTO consents SELECT receipt,?,1,?" + winner)
        .bind(consent.revision, Number(consent.androidMajor), digest, receipt),
    ]);
    if (prior.results.length) return 409;
    return inserted.meta.changes === 1 ? receipt : 403;
  }
  return {profile, used:!!row.used, redeem};
}
