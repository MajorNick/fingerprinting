export function missing(value: unknown): never {
  throw new DOMException("", value === undefined ? "NotSupportedError" : "NotFoundError");
}

export function readFailure(error: unknown) {
  switch (error instanceof DOMException && error.name) {
    case "NotAllowedError":
    case "SecurityError": return "blocked";
    case "NotSupportedError": return "unsupported";
    case "InvalidStateError": return "unstable";
    case "NotFoundError": return "absent";
    case "TimeoutError": return "timeout";
    default: return "error";
  }
}

function text(value: string): string {
  if (typeof value !== "string" || !value.length) missing(value);
  return value;
}

function count(value: number, minimum = 1): number {
  if (!Number.isSafeInteger(value) || value < minimum) missing(value);
  return value;
}

// Keep browser access inside the readers. A check can stop a visit between
// individual getters, even when a single component has two of them.
export function guardedReadings(check: () => void) {
  function guard<T>(read: () => T) {
    return () => { check(); return read(); };
  }

  return {
    platform: guard(() => text(navigator.platform)),
    vendor: guard(() => {
      const vendor = navigator.vendor;
      // Some browsers report the empty string as their vendor.
      if (typeof vendor !== "string") missing(vendor);
      return vendor;
    }),
    resolution: guard((): [number, number] => {
      const width = count(screen.width);
      check();
      const height = count(screen.height);
      return [Math.min(width, height), Math.max(width, height)];
    }),
    depth: guard(() => count(screen.colorDepth)),
    touch: guard(() => count(navigator.maxTouchPoints, 0)),
    processors: guard(() => count(navigator.hardwareConcurrency)),
    languages: guard(() => {
      const languages = navigator.languages;
      if (!Array.isArray(languages) || !languages.length) missing(languages);
      return Array.from(languages, tag => text(tag).toLowerCase());
    }),
    timezone: guard(() => text(new Intl.DateTimeFormat().resolvedOptions().timeZone)),
  };
}

export const readings = guardedReadings(() => {});
