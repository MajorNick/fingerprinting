/// <reference types="vite/client" />
import { withinDeadline } from "./deadline";

export const deviceLab = import.meta.env.MODE === "lab";
export type Consent = Readonly<{ revision: "study-v1"; accepted: true; canvas: boolean; displayParts?: true }>;
type Missing = "absent" | "unsupported" | "unstable" | "blocked" | "timeout" | "error";
type Reading = { status: "available"; token: string } | { status: Missing };
export type Group = Reading | { status: "skipped" };
export type DisplayParts = { resolution: Reading; depth: Reading };
export type ClientObservation = {
  version: 1;
  groups: [Group, Group, Group, Group, Group];
  displayParts?: DisplayParts;
};

export function hex(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}

export function checkedConsent(choice: Consent): Consent {
  const { revision, accepted, canvas } = choice ?? {};
  if (revision !== "study-v1" || accepted !== true || typeof canvas !== "boolean") {
    throw new Error("Consent required.");
  }
  if (deviceLab && choice.displayParts !== undefined) {
    if (choice.displayParts !== true) throw new Error("Consent required.");
    return { revision, accepted, canvas, displayParts: true };
  }
  return { revision, accepted, canvas };
}

export function unavailable(status: "timeout" | "error", choice: Consent): ClientObservation {
  const observation: ClientObservation = { version: 1, groups: [
    { status }, { status }, { status }, { status }, { status: choice.canvas ? status : "skipped" },
  ] };
  if (deviceLab && choice.displayParts) observation.displayParts = { resolution: { status }, depth: { status } };
  return observation;
}

export async function collect(consent: Consent, signal: AbortSignal, displayKey?: string): Promise<ClientObservation> {
  return (await collectDetailed(consent, signal, displayKey)).observation;
}

export async function collectDetailed(consent: Consent, signal: AbortSignal, displayKey?: string) {
  const choice = checkedConsent(consent);
  return withinDeadline(
    signal, () => import("./measure"), status => unavailable(status, choice),
    (module, active, observation) => module.measure(choice, { active, observation, displayKey }),
    observation => observation.groups.some(group => group.status === "timeout")
      || (deviceLab && Object.values(observation.displayParts ?? {}).some(part => part.status === "timeout")),
  );
}
