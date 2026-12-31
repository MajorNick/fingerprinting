import { withinDeadline } from "../deadline";
import { preflight } from "./preflight";
import { exact, fields, hex32, hex64, type Consent, type Observation, type Profile } from "./types";

export type Options = {
  build: string;
  android: boolean;
  signal: AbortSignal;
  confirmLimited: () => Promise<boolean>;
  onChecks?: () => void;
  onMarker: () => void;
  onSending: () => void;
};

export class WrongNotice extends Error {
  constructor(readonly android: boolean) { super("Check the collection profile"); }
}
export class InvalidCode extends Error {}
export class Unconfirmed extends Error {}

export function collect(nonce: string, opted: boolean, signal: AbortSignal,
                        load = () => import("./measure")) {
  return withinDeadline(
    signal, load,
    (status): Observation => ({
      version: 6, fields: Object.fromEntries(fields.map(name => [name, {
        status: name === "androidMajor" && !opted ? "skipped" : status,
      }])) as Observation["fields"],
    }),
    (module, active, obs) => module.measure(nonce, opted, active, obs),
    obs => Object.values(obs.fields).some(part => part.status === "timeout"),
  );
}

async function post(path: string, payload: object, signal: AbortSignal, expected: number) {
  signal.throwIfAborted();
  const scope = new AbortController();
  const cancel = () => scope.abort();
  const timer = setTimeout(cancel, 12000);
  signal.addEventListener("abort", cancel, {once: true});
  try {
    const response = await fetch(path, {method:"POST", mode:"same-origin", credentials:"omit",
      redirect:"error", referrerPolicy:"origin", cache:"no-store", headers:{"Content-Type":"application/json"},
      body:JSON.stringify(payload), signal:scope.signal});
    if (response.status !== expected) return null;
    const data: unknown = await response.json();
    scope.signal.throwIfAborted();
    return data;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", cancel);
  }
}

function valid(value: unknown): value is Profile {
  return exact(value, ["build", "nonce", "marker", "android", "limited", "expires"])
    && typeof value.build === "string" && hex64.test(value.build)
    && typeof value.nonce === "string" && hex32.test(value.nonce)
    && typeof value.android === "boolean" && typeof value.limited === "boolean"
    && (value.marker === "fresh" || value.marker === "reload") && Number.isSafeInteger(value.expires);
}

export async function visit(ticket: string, consent: Consent, options: Options) {
  const {android, signal, build} = options;
  if (!exact(consent, ["revision", "accepted", "androidMajor"]) || consent.accepted !== true
      || consent.revision !== "study-v6" || typeof consent.androidMajor !== "boolean"
      || (!android && consent.androidMajor) || typeof ticket !== "string" || !hex32.test(ticket)) {
    throw new InvalidCode();
  }
  const profile = await post("/v6/check", {ticket}, signal, 200);
  signal.throwIfAborted();
  if (!valid(profile) || profile.build !== build) throw new InvalidCode();
  if (profile.android !== android) throw new WrongNotice(profile.android);
  const remaining = () => profile.expires * 1000 - Date.now();
  const check = () => {
    signal.throwIfAborted();
    if (remaining() <= 0) throw new InvalidCode();
  };
  const storage = await preflight(profile, signal, check, options.confirmLimited, options.onMarker, options.onChecks);
  check();
  const active = new AbortController();
  const abort = () => active.abort();
  signal.addEventListener("abort", abort, {once:true});
  const timer = setTimeout(abort, Math.min(remaining(), 900000));
  try {
    const {observation, phase} = await collect(profile.nonce, consent.androidMajor, active.signal);
    check();
    const quality = {marker:profile.marker, storage, phase};
    options.onSending();
    const result = await post("/v6/visits", {ticket, build, consent, quality, observation}, signal, 201);
    if (!exact(result, ["receipt"]) || typeof result.receipt !== "string"
        || !hex32.test(result.receipt) || result.receipt === ticket) throw new Unconfirmed();
    signal.throwIfAborted();
    const unavailable = Object.values(observation.fields).some(
      part => part.status !== "available" && part.status !== "skipped",
    );
    return {receipt:result.receipt, phase, unavailable, limited:Object.values(storage).includes("unavailable")};
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}
