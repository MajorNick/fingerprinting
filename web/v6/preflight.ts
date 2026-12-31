import { stores, type Profile, type State, type StorageChecks } from "./types";

export const marker = "fieldbook_v6_control=1";
const attributes = "; Path=/; Secure; SameSite=Strict";

function cookieState(): State {
  const raw = document.cookie;
  if (typeof raw !== "string") return "unavailable";
  return raw === "" ? "empty" : raw === marker ? "expected_marker_only" : "unexpected";
}

function listState(value: unknown, signal: AbortSignal): State {
  signal.throwIfAborted();
  if (!Array.isArray(value)) return "unavailable";
  return value.length === 0 ? "empty" : "unexpected";
}

function storageState(value: Storage): State {
  const n = value.length;
  if (!Number.isSafeInteger(n) || n < 0) return "unavailable";
  return n === 0 ? "empty" : "unexpected";
}

async function inspect(signal: AbortSignal): Promise<StorageChecks> {
  const probes = {
    cookies: cookieState,
    local: () => storageState(localStorage),
    session: () => storageState(sessionStorage),
    indexedDB: async () => listState(await indexedDB.databases(), signal),
    cache: async () => listState(await caches.keys(), signal),
    serviceWorker: async (): Promise<State> => {
      const sw = navigator.serviceWorker;
      const controller = sw.controller;
      if (controller) return "unexpected";
      const result = listState(await sw.getRegistrations(), signal);
      return controller !== null && result === "empty" ? "unavailable" : result;
    },
  };
  const result = Object.fromEntries(stores.map(k => [k, "unavailable"])) as StorageChecks;
  let stop!: () => void;
  const timeout = new Promise<void>(resolve => { stop = resolve; });
  const timer = setTimeout(stop, 2000);
  signal.addEventListener("abort", stop, {once:true});
  try {
    const all = Promise.all(stores.map(async name => {
      try {
        signal.throwIfAborted();
        result[name] = await probes[name]();
      } catch { result[name] = "unavailable"; }
    }));
    await Promise.race([timeout, all]);
    signal.throwIfAborted();
    return {...result}; // late operations cannot change this snapshot
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", stop);
  }
}

export class StorageStop extends Error {
  constructor(readonly checks: StorageChecks, readonly reason: "unexpected" | "unavailable" | "marker") {
    super("Storage check stopped");
  }
}

export async function preflight(profile: Profile, signal: AbortSignal, check: () => void,
                                confirm: () => Promise<boolean>, onMarker: () => void, onChecks?: () => void) {
  check();
  onChecks?.();
  const result = await inspect(signal);
  check();
  const initial = profile.marker === "fresh" ? "empty" : "expected_marker_only";
  function verifyStorage() {
    // A missing reload marker can look empty even when another store is occupied.
    if (result.cookies !== initial) throw new StorageStop(result, "marker");
    if (Object.values(result).includes("unexpected")) throw new StorageStop(result, "unexpected");
  }
  verifyStorage();
  if (Object.values(result).includes("unavailable")) {
    if (!profile.limited || !await confirm()) throw new StorageStop(result, "unavailable");
    check();
    // Recheck after confirmation. A new conflict must stop the visit, and a clean
    // second check cannot erase an earlier unavailable category.
    const current = await inspect(signal);
    check();
    for (const name of stores) {
      if (result[name] !== "unavailable" || current[name] === "unexpected") result[name] = current[name];
    }
    verifyStorage();
  }
  check();
  try {
    // The confirmation may have taken time. Never replace an existing marker.
    if (cookieState() !== initial) throw new StorageStop(result, "marker");
    if (profile.marker === "fresh") {
      check();
      document.cookie = marker + attributes;
      if (cookieState() !== "expected_marker_only") throw new StorageStop(result, "marker");
    }
  } catch {
    check();
    throw new StorageStop(result, "marker");
  }
  onMarker();
  return result;
}

export function removeMarker(confirmedOwn: boolean) {
  try {
    if (!confirmedOwn || cookieState() !== "expected_marker_only") return false;
    document.cookie = marker + attributes + "; Max-Age=0";
    return cookieState() === "empty";
  } catch { return false; }
}
