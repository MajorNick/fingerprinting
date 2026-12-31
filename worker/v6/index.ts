import { headers } from "../policy.mjs";
import { hex32, hex64 } from "../../web/v6/types";
import { authorize, type Env } from "./store";
import { code, read, valid } from "./validate";

declare const __V6_HOST__: string;
declare const __V6_BUILD__: string;
declare const __V6_ASSETS__: Record<string, string>;

const assets = __V6_ASSETS__;
const policy = {...headers, "X-Robots-Tag":"noindex, nofollow, noarchive"};
const stop = (status: number) => new Response(null, {status, headers:policy});

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    try {
      const url = new URL(request.url);
      if (url.origin !== "https://" + __V6_HOST__ || request.url.includes("?") || url.hash) return stop(404);
      const path = url.pathname;
      if (Object.hasOwn(assets, path)) {
        if (request.method !== "GET" && request.method !== "HEAD") return stop(405);
        const type = path === "/v6" ? "text/html" : path.endsWith(".css") ? "text/css" : "text/javascript";
        return new Response(request.method === "HEAD" ? null : assets[path], {
          headers: {...policy, "Content-Type":type+"; charset=utf-8"}});
      }
      const checking = path === "/v6/check";
      if (!checking && path !== "/v6/visits") return stop(404);
      if (request.method !== "POST") return stop(405);
      if (request.headers.get("Origin") !== url.origin) return stop(403);
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(request.headers.get("Content-Type") ?? "")) {
        return stop(400);
      }
      if (!env.V6_DB || typeof env.V6_KEY !== "string" || !hex64.test(env.V6_KEY)
          || typeof env.V6_NONCE !== "string" || !hex32.test(env.V6_NONCE)) return stop(503);
      const body = await read(request);
      if (typeof body === "number") return stop(body);
      const value = body.value;
      if (checking) {
        if (!code(value)) return stop(400);
        const active = await authorize(env, __V6_BUILD__, value.ticket);
        if (!active || active.used) return stop(403);
        return Response.json(active.profile, {headers:policy});
      }
      if (!valid(value)) return stop(400);
      const active = await authorize(env, __V6_BUILD__, value.ticket);
      if (!active) return stop(403);
      if (active.used) return stop(409);
      const receipt = await active.redeem(value);
      if (typeof receipt === "number") return stop(receipt);
      return Response.json({receipt}, {status:201, headers:policy});
    } catch { return stop(503); }
  },
};
