import { exact, fields, hex32, hex64, missing, stores, type Visit } from "../../web/v6/types";
import { maxBytes } from "../policy.mjs";

export async function read(request: Request): Promise<{value: unknown} | 400 | 413> {
  if (Number(request.headers.get("content-length")) > maxBytes) return 413;
  const stream = request.body?.getReader();
  if (!stream) return 400;
  const bytes = new Uint8Array(maxBytes);
  let pos = 0;
  try {
    for (;;) {
      const chunk = await stream.read();
      if (chunk.done) break;
      if (pos + chunk.value.byteLength > bytes.length) {
        void stream.cancel().catch(() => {});
        return 413;
      }
      bytes.set(chunk.value, pos);
      pos += chunk.value.byteLength;
    }
    const raw = new TextDecoder("utf-8", {fatal:true, ignoreBOM:false}).decode(bytes.subarray(0, pos));
    // Every object member has one colon outside strings. Even escaped duplicate
    // names disappear in JSON.parse, so a mismatch at any nesting level is fatal.
    let keys = 0;
    const value: unknown = JSON.parse(raw, (_, item) => {
      if (item && typeof item === "object" && !Array.isArray(item)) keys += Object.keys(item).length;
      return item;
    });
    const separators = raw.replace(/"(?:[^"\\]|\\.)*"/g, "").split(":").length - 1;
    return keys === separators ? {value} : 400;
  } catch { return 400; }
}

export function code(data: unknown): data is {ticket: string} {
  return exact(data, ["ticket"]) && typeof data.ticket === "string" && hex32.test(data.ticket);
}

export function valid(data: unknown): data is Visit {
  if (!exact(data, ["ticket", "build", "quality", "consent", "observation"])) return false;
  const {ticket, build, quality, consent, observation} = data;
  if (typeof ticket !== "string" || !hex32.test(ticket) || typeof build !== "string" || !hex64.test(build)
      || !exact(consent, ["revision","accepted","androidMajor"]) || consent.revision !== "study-v6"
      || consent.accepted !== true || typeof consent.androidMajor !== "boolean"
      || !exact(observation, ["version","fields"]) || observation.version !== 6
      || !exact(observation.fields, fields) || !exact(quality, ["phase","marker","storage"])) return false;
  const {phase, marker, storage} = quality;
  if ((marker !== "fresh" && marker !== "reload") || !exact(storage, stores)
      || storage.cookies !== (marker === "fresh" ? "empty" : "expected_marker_only")
      || stores.slice(1).some(name => storage[name] !== "empty" && storage[name] !== "unavailable")) return false;
  const statuses = new Set<string>();
  for (const field of fields) {
    const item = observation.fields[field];
    if (exact(item, ["status", "token"])) {
      if (item.status !== "available" || typeof item.token !== "string" || !hex64.test(item.token)) return false;
    } else if (!exact(item, ["status"]) || !missing.some(x => x === item.status)) return false;
    if ((item.status === "skipped") !== (field === "androidMajor" && !consent.androidMajor)) return false;
    if (item.status !== "skipped") statuses.add(item.status as string);
  }
  return phase === "complete" || (phase === "reading_timeout" && statuses.has("timeout"))
    || (phase === "module_timeout" && statuses.size === 1 && statuses.has("timeout"))
    || (phase === "module_error" && statuses.size === 1 && statuses.has("error"));
}
