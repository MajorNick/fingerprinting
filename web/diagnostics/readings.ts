import { guardedReadings, readFailure } from "../readings";

export async function readComponents(
  salt: string, active: () => boolean, values: Record<string, string>, confirm: () => Promise<void>,
) {
  const encoder = new TextEncoder();
  let key: CryptoKey;
  try {
    key = await crypto.subtle.importKey("raw", encoder.encode(salt),
      { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  } catch {
    if (active()) for (const field of Object.keys(values)) values[field] = "unsupported";
    return;
  }
  // A withdrawal can arrive during either import. Confirm immediately before the getters.
  if (!active()) return;
  await confirm();
  const readers = guardedReadings(() => {
    if (!active()) throw new DOMException("", "TimeoutError");
  });
  await Promise.all(Object.entries(readers).map(async ([name, read]) => {
    if (!active()) return;
    try {
      const input = encoder.encode(JSON.stringify(["components-v2", name, read()]));
      if (!active()) return;
      const tag = new Uint8Array(await crypto.subtle.sign("HMAC", key, input));
      if (active()) values[name] = Array.from(tag, byte => byte.toString(16).padStart(2, "0")).join("");
    } catch (error) {
      if (active()) values[name] = readFailure(error);
    }
  }));
}
