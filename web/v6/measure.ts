import { guardedReadings, missing, readFailure } from "../readings";
import { fields, hex, type Observation } from "./types";

type Hints = {
  platform?: string;
  getHighEntropyValues?: (keys: string[]) => Promise<{platformVersion?: unknown}>;
};

async function androidMajor(check: () => void) {
  const data = (navigator as Navigator & {userAgentData?: Hints}).userAgentData;
  if (!data || data.platform !== "Android") missing(undefined);
  check();
  const request = data.getHighEntropyValues;
  if (typeof request !== "function") missing(undefined);
  check();
  const hints = await request.call(data, ["platformVersion"]);
  check();
  const text = hints?.platformVersion;
  check();
  if (typeof text !== "string" || !/^[0-9]+(?:\.[0-9]+)*$/.test(text)) missing(null);
  const first = Number(text.split(".", 1)[0]);
  if (!Number.isSafeInteger(first) || first < 1) missing(null);
  return String(first);
}

export async function measure(nonce: string, opted: boolean, active: () => boolean, observation: Observation) {
  function check() {
    if (!active()) throw new DOMException("", "TimeoutError");
  }
  const read = guardedReadings(check);
  // Each component is dispatched exactly once. Even errors are cached in its final status.
  await Promise.all(fields.map(async name => {
    if (!active() || (name === "androidMajor" && !opted)) return;
    try {
      if (!globalThis.crypto?.subtle) missing(undefined);
      const value = name === "androidMajor" ? await androidMajor(check) : read[name]();
      check();
      const bytes = new TextEncoder().encode(JSON.stringify(["fieldbook-v6", nonce, name, value]));
      const token = hex(await crypto.subtle.digest("SHA-256", bytes));
      if (active()) observation.fields[name] = {status: "available", token};
    } catch (error) {
      if (active()) observation.fields[name] = {status: readFailure(error)};
    }
  }));
}
