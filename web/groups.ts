export type Consent = Readonly<{ revision: "study-v1"; accepted: true; canvas: boolean }>;
type Missing = "absent" | "skipped" | "unsupported" | "unstable" | "blocked" | "timeout" | "error";
export type Group = { status: "available"; token: string } | { status: Missing };
export type ClientObservation = { version: 1; groups: [Group, Group, Group, Group, Group] };
type Collection = {
  observation: ClientObservation;
  phase: "complete" | "module_timeout" | "module_error" | "reading_timeout";
};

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

export async function collectDetailed(consent: Consent, signal: AbortSignal): Promise<Collection> {
  const choice = checkedConsent(consent);
  signal.throwIfAborted();

  // Use one budget for both phases. A synchronous getter can block the timer,
  // so also check the clock before starting work or recording a result.
  const end = performance.now() + 3000;
  let stopped = false;
  const active = () => !stopped && !signal.aborted && performance.now() < end;
  let stop!: () => void;
  const limit = new Promise<void>(resolve => {
    stop = () => { stopped = true; resolve(); };
  });
  const timer = setTimeout(stop, 3000);
  signal.addEventListener("abort", stop, { once: true });
  try {
    const loaded = await Promise.race([import("./measure").catch(() => null), limit]);
    signal.throwIfAborted();
    const observation = unavailable("timeout", choice.canvas);
    if (!active()) return { observation, phase: "module_timeout" };
    if (!loaded) return { observation: unavailable("error", choice.canvas), phase: "module_error" };

    await Promise.race([loaded.measure(choice, { active, observation }), limit]);
    signal.throwIfAborted();
    return { observation, phase: active() ? "complete" : "reading_timeout" };
  } finally {
    stopped = true;
    clearTimeout(timer);
    signal.removeEventListener("abort", stop);
  }
}
