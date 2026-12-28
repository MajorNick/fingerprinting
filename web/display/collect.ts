import { withinDeadline } from "../deadline";

export const consent = "display-v3";
type Values = { resolution: string; depth: string };

export async function collectDisplay(
  salt: string, signal: AbortSignal, grant: { deadline: number; confirm: () => Promise<void> },
) {
  if (!/^[a-f0-9]{32}$/.test(salt)) throw Error("Invalid pair key");
  const current = () => performance.now() < grant.deadline;
  if (!current()) throw Error("Expired pair");
  const { phase, observation: values } = await withinDeadline(
    signal, () => import("../readings"),
    (status): Values => ({ resolution: status, depth: status }),
    async ({ guardedReadings, readFailure }, active, result) => {
      const live = () => active() && current();
      const encoder = new TextEncoder();
      let key: CryptoKey;
      try {
        key = await crypto.subtle.importKey("raw", encoder.encode(salt),
          { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
      } catch {
        if (live()) result.resolution = result.depth = "unsupported";
        return;
      }
      if (!live()) return;
      await grant.confirm();
      const readers = guardedReadings(() => {
        if (!live()) throw new DOMException("", "TimeoutError");
      });
      // Only the two consented readers may run, even if more are added to guardedReadings.
      await Promise.all((["resolution", "depth"] as const).map(async name => {
        if (!live()) return;
        try {
          const input = encoder.encode(JSON.stringify([consent, name, readers[name]()]));
          if (!live()) return;
          const tag = new Uint8Array(await crypto.subtle.sign("HMAC", key, input));
          if (live()) result[name] = Array.from(tag, byte => byte.toString(16).padStart(2, "0")).join("");
        } catch (error) {
          if (live()) result[name] = readFailure(error);
        }
      }));
    },
    result => Object.values(result).includes("timeout"),
  );
  if (!current()) throw Error("Expired pair");
  return { values, phase };
}
