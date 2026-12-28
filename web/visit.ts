import { checkedConsent, collect, deviceLab, hex, type Consent } from "./groups";

export type Receipt = { receipt: string };
export { deviceLab };
export class CodeCheckError extends Error {}
const code = /^[0-9a-f]{32}$/;

function post(path: "/v1/check" | "/v1/visits", payload: object, signal: AbortSignal) {
  return fetch(path, {
    method: "POST",
    mode: "same-origin",
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "origin",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

function checkSession(): "present" | "fresh" | "unverified" {
  const marker = "fieldbook_session=1";
  const present = () => document.cookie.split(";").some(item => item.trim() === marker);
  try {
    if (present()) return "present";
    const secure = globalThis.location?.protocol === "https:" ? "; Secure" : "";
    document.cookie = marker + "; Path=/; SameSite=Strict" + secure;
    return present() ? "fresh" : "unverified";
  } catch {
    return "unverified";
  }
}

export async function visit(
  input: string,
  choice: Consent,
  signal = new AbortController().signal,
): Promise<Receipt> {
  const consent = checkedConsent(choice);
  if (typeof input !== "string") throw new CodeCheckError("Invalid code.");
  let ticket: string;
  let displayKey: string | undefined;
  if (deviceLab && consent.displayParts) {
    if (!/^[0-9a-f]{64}$/.test(input)) throw new CodeCheckError("Invalid code.");
    signal.throwIfAborted();
    try {
      const bytes = new TextEncoder().encode("fieldbook:lab-v3:" + input);
      ticket = hex(await crypto.subtle.digest("SHA-256", bytes)).slice(0, 32);
    } catch {
      signal.throwIfAborted();
      throw new CodeCheckError("Code check unavailable");
    }
    displayKey = input.slice(32);
  } else {
    if (!code.test(input)) throw new CodeCheckError("Invalid code.");
    ticket = input;
  }
  if (deviceLab) {
    signal.throwIfAborted();
    const check = await post("/v1/check", { ticket }, signal).catch(() => undefined);
    signal.throwIfAborted();
    if (check?.status !== 204) {
      throw new CodeCheckError(check && [400, 403, 409].includes(check.status)
        ? "Code invalid, expired or already used" : "Code check unavailable");
    }
  }
  const observation = await collect(consent, signal, displayKey);
  signal.throwIfAborted();
  const freshness = checkSession();
  try {
    const response = await post("/v1/visits", { ticket, consent, freshness, observation }, signal);
    if (response.status === 201) {
      const data = await response.json();
      if (typeof data?.receipt === "string" && data.receipt !== ticket
          && code.test(data.receipt) && Object.keys(data).length === 1) {
        return { receipt: data.receipt };
      }
    }
  } catch {
    signal.throwIfAborted();
  }
  throw new Error("Visit not confirmed.");
}
