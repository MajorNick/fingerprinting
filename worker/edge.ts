import ipaddr from "ipaddr.js";

type EdgeRequest = Request & { cf?: { asn?: number; worker?: unknown } };
type Tag = (domain: string, value: string) => Promise<string>;

export function loopback(hostname: string) {
  return hostname === "localhost" || hostname.endsWith(".localhost")
    || hostname === "[::1]" || /^127(?:\.\d{1,3}){3}$/.test(hostname);
}

// No local origin is trusted. A future direct HTTPS edge would require
// explicit configuration and a verified path with no intermediary workers.
export async function networkTags(request: EdgeRequest | undefined, tag: Tag) {
  const unknown = { address: null, operator: null };
  if (!request?.cf || request.cf.worker) return unknown;
  const url = new URL(request.url);
  if (url.protocol !== "https:" || loopback(url.hostname)) return unknown;
  const value = request.headers.get("CF-Connecting-IP");
  if (!value || request.headers.has("CF-Connecting-IPv6") || value.includes("%")) return unknown;
  if (!ipaddr.IPv4.isValidFourPartDecimal(value) && !ipaddr.IPv6.isValid(value)) return unknown;
  const address = ipaddr.parse(value);
  if (address.range() !== "unicast") return unknown;

  const asn = request.cf.asn;
  return {
    address: await tag("quality:address", address.toNormalizedString()),
    operator: typeof asn === "number" && Number.isSafeInteger(asn) && asn > 0 && asn < 2 ** 32
      ? await tag("quality:operator", String(asn)) : null,
  };
}
