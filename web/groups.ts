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

function failed(status: "timeout" | "error", canvas: boolean): ClientObservation {
  return { version: 1, groups: [
    { status }, { status }, { status }, { status }, { status: canvas ? status : "skipped" },
  ] };
}

export async function collect(consent: Consent, signal: AbortSignal): Promise<ClientObservation> {
  const choice = checkedConsent(consent);
  const { canvas } = choice;
  signal.throwIfAborted();

  // Bound the lazy module load and all measurements together. Never allow a
  // late load to start reading after a cancellation or a collection timeout.
  const end = performance.now() + 3000;
  let timer: ReturnType<typeof setTimeout>;
  let cancel: () => void;
  let expired = false;
  const limit = new Promise<ClientObservation>((resolve, reject) => {
    timer = setTimeout(() => {
      expired = true;
      resolve(failed("timeout", canvas));
    }, 3000);
    cancel = () => reject(signal.reason);
    signal.addEventListener("abort", cancel, { once: true });
  });
  const readings = import("./measure").then(({ measure }) => {
    signal.throwIfAborted();
    if (expired || performance.now() >= end) return failed("timeout", canvas);
    return measure(choice);
  }).catch(() => failed("error", canvas));
  try {
    const result = await Promise.race([readings, limit]);
    signal.throwIfAborted();
    // A synchronous read may run past the deadline before the timer can fire.
    return performance.now() >= end ? failed("timeout", canvas) : result;
  } finally {
    clearTimeout(timer!);
    signal.removeEventListener("abort", cancel!);
  }
}
