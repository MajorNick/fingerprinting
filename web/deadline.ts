export type Phase = "module_timeout" | "module_error" | "reading_timeout" | "complete";

// The timer covers the lazy import as well as the work. A synchronous getter
// may block the event loop, so guard each read and each update with active().
export async function withinDeadline<M, T>(
  signal: AbortSignal,
  load: () => Promise<M>,
  unavailable: (status: "timeout" | "error") => T,
  measure: (module: M, active: () => boolean, observation: T) => Promise<unknown>,
  hasTimeout: (observation: T) => boolean,
): Promise<{ observation: T; phase: Phase }> {
  signal.throwIfAborted();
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
    const loaded = await Promise.race([load().catch(() => null), limit]);
    signal.throwIfAborted();
    const observation = unavailable("timeout");
    if (!active()) return { observation, phase: "module_timeout" };
    if (!loaded) return { observation: unavailable("error"), phase: "module_error" };
    await Promise.race([measure(loaded, active, observation), limit]);
    signal.throwIfAborted();
    // Promise.all can settle after the deadline even if every guarded write was on time.
    const timedOut = !active() && hasTimeout(observation);
    return { observation, phase: timedOut ? "reading_timeout" : "complete" };
  } finally {
    stopped = true;
    clearTimeout(timer);
    signal.removeEventListener("abort", stop);
  }
}
