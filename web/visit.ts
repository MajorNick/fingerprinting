/// <reference types="vite/client" />
import { checkedConsent, collect, type Consent } from "./groups";

export type Receipt = { receipt: string };
export const deviceLab = import.meta.env.MODE === "lab";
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
  ticket: string,
  choice: Consent,
  signal = new AbortController().signal,
): Promise<Receipt> {
  const consent = checkedConsent(choice);
  if (typeof ticket !== "string" || !code.test(ticket)) throw new CodeCheckError("Invalid code.");
  if (deviceLab) {
    signal.throwIfAborted();
    const check = await post("/v1/check", { ticket }, signal).catch(() => undefined);
    signal.throwIfAborted();
    if (check?.status !== 204) {
      throw new CodeCheckError(check && [400, 403, 409].includes(check.status)
        ? "Code invalid, expired or already used" : "Code check unavailable");
    }
  }
  const observation = await collect(consent, signal);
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
