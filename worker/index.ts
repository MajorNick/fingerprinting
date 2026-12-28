import type { D1Database } from "@cloudflare/workers-types";
import type { Group } from "../web/groups";
import { redeem, type Visit } from "./store";
import { loopback } from "./edge";
import { assetPath, headers, maxBytes } from "./policy.mjs";

type Env = {
  DB: D1Database;
  STUDY_KEY: string;
  TRUSTED_EDGE?: boolean;
  LAB_DISPLAY_PARTS?: true;
  ASSETS: { fetch(request: Request): Promise<Response> };
};
const missing = new Set(["absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error"]);
const hex64 = /^[0-9a-f]{64}$/;
const errors = {
  400: "invalid", 403: "forbidden", 404: "missing", 405: "method", 409: "consumed",
  413: "oversize", 503: "unavailable",
};
function failure(status: keyof typeof errors) {
  return Response.json({ error: errors[status] }, { status, headers });
}

function exact(value: unknown, fields: string[]): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    && Object.keys(value).length === fields.length && fields.every(k => Object.hasOwn(value, k));
}

function validGroup(value: unknown): value is Group {
  if (exact(value, ["status", "token"])) {
    return value.status === "available" && typeof value.token === "string" && hex64.test(value.token);
  }
  return exact(value, ["status"]) && typeof value.status === "string" && missing.has(value.status);
}

function validDisplayPart(value: unknown) {
  return validGroup(value) && value.status !== "skipped";
}

function validate(value: unknown, allowDisplayParts: boolean): Visit | 400 | 403 {
  if (!exact(value, ["ticket", "consent", "freshness", "observation"])) return 400;
  const { ticket, consent, freshness, observation } = value;
  const split = allowDisplayParts && exact(consent, ["revision", "accepted", "canvas", "displayParts"]);
  if (split) {
    if (consent.displayParts !== true) return 403;
  } else if (!exact(consent, ["revision", "accepted", "canvas"])) return 400;
  if (typeof ticket !== "string" || !/^[0-9a-f]{32}$/.test(ticket)
      || consent.revision !== "study-v1" || consent.accepted !== true || typeof consent.canvas !== "boolean") return 403;
  if (freshness !== "fresh" && freshness !== "present" && freshness !== "unverified") return 400;
  const fields = split ? ["version", "groups", "displayParts"] : ["version", "groups"];
  if (!exact(observation, fields) || observation.version !== 1
      || !Array.isArray(observation.groups) || observation.groups.length !== 5
      || !observation.groups.every(validGroup)) return 400;
  if (!consent.canvas && observation.groups[4].status !== "skipped") return 403;
  if (split) {
    const parts = observation.displayParts;
    if (!exact(parts, ["resolution", "depth"])
        || !validDisplayPart(parts.resolution) || !validDisplayPart(parts.depth)) return 400;
  }
  return value as Visit;
}

export async function readJsonBody(request: Request): Promise<{ json: unknown } | 400 | 413> {
  if (Number(request.headers.get("Content-Length")) > maxBytes) return 413;
  if (!request.body) return 400;
  const reader = request.body.getReader();
  const bytes = new Uint8Array(maxBytes);
  let length = 0;
  for (;;) {
    const chunk = await reader.read();
    if (chunk.done) break;
    if (length + chunk.value.byteLength > maxBytes) {
      await reader.cancel();
      return 413;
    }
    bytes.set(chunk.value, length);
    length += chunk.value.byteLength;
  }
  try {
    return { json: JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, length))) };
  } catch {
    return 400;
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    try {
      const url = new URL(request.url);
      if (url.protocol !== "https:" && !(url.protocol === "http:" && loopback(url.hostname))) return failure(403);
      if (url.search) return failure(404);
      if (!env.DB || !env.ASSETS || typeof env.STUDY_KEY !== "string" || !hex64.test(env.STUDY_KEY)) {
        return failure(503);
      }
      if (url.pathname === "/" || assetPath.test(url.pathname)) {
        if (request.method !== "GET" && request.method !== "HEAD") return failure(405);
        const asset = await env.ASSETS.fetch(request);
        if (asset.status !== 200) return failure(404);
        const contentType = asset.headers.get("Content-Type") ?? "application/octet-stream";
        return new Response(request.method === "HEAD" ? null : asset.body, {
          headers: { ...headers, "Content-Type": contentType },
        });
      }
      if (url.pathname !== "/v1/visits") return failure(404);
      if (request.method !== "POST") return failure(405);
      if (request.headers.get("Origin") !== url.origin) return failure(403);
      const type = request.headers.get("Content-Type") ?? "";
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(type)) return failure(400);
      const body = await readJsonBody(request);
      if (typeof body === "number") return failure(body);
      const visit = validate(body.json, env.LAB_DISPLAY_PARTS === true);
      if (typeof visit === "number") return failure(visit);
      const result = await redeem(env.DB, env.STUDY_KEY, visit, env.TRUSTED_EDGE === true ? request : undefined);
      if (typeof result === "number") return failure(result);
      return Response.json({ receipt: result }, { status: 201, headers });
    } catch {
      return failure(503);
    }
  },
};
