import type { D1Database } from "@cloudflare/workers-types";
import intake, { readJsonBody } from "./index";
import { headers } from "./policy.mjs";

declare const __LAB_HOST__: string;
declare const __LAB_ASSETS__: Record<string,string>;
type Lab = { DB: D1Database; STUDY_KEY: string };
const assets = __LAB_ASSETS__;
const labHeaders = { ...headers, "X-Robots-Tag": "noindex, nofollow, noarchive" };

function empty(status: number) {
  return new Response(null, {status, headers:labHeaders});
}

// Validate only. The atomic submission still checks expiry and single use.
async function check(request:Request, env:Lab) {
  if(request.method !== "POST") return empty(405);
  if(request.headers.get("Origin") !== new URL(request.url).origin) return empty(403);
  if(!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(request.headers.get("Content-Type") ?? "")) return empty(400);
  const body = await readJsonBody(request);
  if(typeof body === "number") return empty(body);
  const value = body.json;
  if(typeof value !== "object" || !value || !("ticket" in value) || Object.keys(value).length !== 1
      || typeof value.ticket !== "string" || !/^[a-f0-9]{32}$/.test(value.ticket)) return empty(400);
  const hash = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(value.ticket));
  const digest = Array.from(new Uint8Array(hash),byte=>byte.toString(16).padStart(2,"0")).join("");
  const now = Math.floor(Date.now()/1000);
  const ready = await env.DB.prepare(
    `SELECT 1 FROM tickets t WHERE t.digest=? AND t.valid_from<=? AND t.valid_until>?
     AND NOT EXISTS (SELECT 1 FROM redemptions r WHERE r.digest=t.digest)`
  ).bind(digest,now,now).first();
  return empty(ready ? 204 : 403);
}

const ASSETS = {
  async fetch(request:Request) {
    const path = new URL(request.url).pathname;
    if(!Object.hasOwn(assets,path)) return empty(404);
    const mime = path === "/" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
    return new Response(assets[path], {headers:{"Content-Type":mime+"; charset=utf-8"}});
  },
};

export default {
  async fetch(request:Request,env:Lab) {
    try {
      const url = new URL(request.url);
      if(url.origin !== "https://" + __LAB_HOST__ || url.search) return empty(404);
      if(!env.DB || typeof env.STUDY_KEY !== "string" || !/^[a-f0-9]{64}$/.test(env.STUDY_KEY)) return empty(503);
      if(url.pathname === "/v4" || url.pathname === "/v4/") {
        if(request.method !== "GET" && request.method !== "HEAD") return empty(405);
        return new Response(request.method === "HEAD" ? null : assets["/v4"], {
          headers: {...labHeaders,"Content-Type":"text/html; charset=utf-8"},
        });
      }
      if(url.pathname === "/v1/check") return await check(request,env);
      const response = await intake.fetch(request,{
        DB:env.DB,STUDY_KEY:env.STUDY_KEY,ASSETS,
        LAB_DISPLAY_PARTS:true,
        TRUSTED_EDGE:!request.headers.has("CF-Worker"),
      });
      const output = new Response(response.body,response);
      output.headers.set("X-Robots-Tag",labHeaders["X-Robots-Tag"]);
      return output;
    } catch {
      return empty(503);
    }
  },
};
