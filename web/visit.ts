import { checkedConsent, collect, type Consent } from "./groups";

export type Receipt = { receipt: string };
const code = /^[0-9a-f]{32}$/;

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
  if (typeof ticket !== "string" || !code.test(ticket)) throw new Error("Invalid code.");
  const observation = await collect(consent, signal);
  signal.throwIfAborted();
  const freshness = checkSession();
  try {
    const response = await fetch("/v1/visits", {
      method: "POST",
      mode: "same-origin",
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "origin",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ticket, consent, freshness, observation }),
      signal,
    });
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
