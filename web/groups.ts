import { withinDeadline } from "./deadline";

export type Consent = Readonly<{ revision: "study-v1"; accepted: true; canvas: boolean }>;
type Missing = "absent" | "skipped" | "unsupported" | "unstable" | "blocked" | "timeout" | "error";
export type Group = { status: "available"; token: string } | { status: Missing };
export type ClientObservation = { version: 1; groups: [Group, Group, Group, Group, Group] };

export function checkedConsent(choice: Consent): Consent {
  const { revision, accepted, canvas } = choice ?? {};
  if (revision !== "study-v1" || accepted !== true || typeof canvas !== "boolean") {
    throw new Error("Consent required.");
  }
  return { revision, accepted, canvas };
}

export function unavailable(status: "timeout" | "error", canvas: boolean): ClientObservation {
  return { version: 1, groups: [
    { status }, { status }, { status }, { status }, { status: canvas ? status : "skipped" },
  ] };
}

export async function collect(consent: Consent, signal: AbortSignal): Promise<ClientObservation> {
  return (await collectDetailed(consent, signal)).observation;
}

export async function collectDetailed(consent: Consent, signal: AbortSignal) {
  const choice = checkedConsent(consent);
  return withinDeadline(
    signal, () => import("./measure"), status => unavailable(status, choice.canvas),
    (module, active, observation) => module.measure(choice, { active, observation }),
    observation => observation.groups.some(group => group.status === "timeout"),
  );
}
