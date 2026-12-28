import {
  checkedConsent, deviceLab, hex, unavailable, type ClientObservation, type Consent, type DisplayParts, type Group,
} from "./groups";
import { guardedReadings, missing, readFailure } from "./readings";

type Name = "environment" | "display" | "hardware" | "region" | "canvas";
type Value = string | number | string[] | number[];
type Progress = { active: () => boolean; observation: ClientObservation; displayKey?: string };

// Cache failures as well as values. The whole display and its parts share one
// set of guarded reads, even if the browser blocks just one of them.
function once<T>(read: () => T) {
  let result: { value: T } | { error: unknown } | undefined;
  return () => {
    if (!result) {
      try { result = { value: read() }; }
      catch (error) { result = { error }; }
    }
    if ("error" in result) throw result.error;
    return result.value;
  };
}

async function compareParts(
  read: Pick<ReturnType<typeof guardedReadings>, keyof DisplayParts>,
  displayKey: string, parts: DisplayParts, active: () => boolean,
) {
  if (!active()) return;
  const encoder = new TextEncoder();
  let key: CryptoKey;
  try {
    key = await crypto.subtle.importKey("raw", encoder.encode(displayKey),
      { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  } catch {
    if (active()) parts.resolution = parts.depth = { status: "unsupported" };
    return;
  }
  await Promise.all((["resolution", "depth"] as const).map(async name => {
    if (!active()) return;
    try {
      const input = encoder.encode(JSON.stringify(["display-v3", name, read[name]()]));
      if (!active()) return;
      const token = hex(await crypto.subtle.sign("HMAC", key, input));
      if (active()) parts[name] = { status: "available", token };
    } catch (error) {
      if (active()) parts[name] = { status: readFailure(error) };
    }
  }));
}

function drawing(check: () => void): Value[] {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 24;
  check();
  const context = canvas.getContext?.("2d");
  if (!context) missing(undefined);
  context.fillStyle = "#136956";
  context.beginPath();
  context.arc(12, 12, 9.5, 0, 2 * Math.PI);
  context.fill();
  check();
  const pixels = context.getImageData(0, 0, 24, 24).data;
  if (pixels.length !== 24 * 24 * 4) missing(pixels);
  return [Array.from(pixels)];
}

export async function measure(consent: Consent, progress?: Progress): Promise<ClientObservation> {
  const choice = checkedConsent(consent);
  const observation = progress?.observation ?? unavailable("timeout", choice);
  const active = progress?.active ?? (() => true);

  function check() {
    if (!active()) throw new DOMException("", "TimeoutError");
  }

  async function digest(index: number, name: Name, values: () => Value[]) {
    if (!active()) return;
    let group: Group;
    try {
      if (!globalThis.crypto?.subtle) missing(undefined);
      const bytes = new TextEncoder().encode(JSON.stringify([name, ...values()]));
      if (!active()) return;
      const hash = await crypto.subtle.digest("SHA-256", bytes);
      if (!active()) return;
      group = { status: "available", token: hex(hash) };
    } catch (error) {
      group = { status: readFailure(error) };
    }
    if (active()) observation.groups[index] = group;
  }

  const read = guardedReadings(check);
  let tags: Promise<void> | undefined;
  if (deviceLab && choice.displayParts) {
    if (!progress?.displayKey || !observation.displayParts) throw new Error("Display key required.");
    read.resolution = once(read.resolution);
    read.depth = once(read.depth);
    tags = compareParts(read, progress.displayKey, observation.displayParts, active);
  }
  await Promise.all([
    digest(0, "environment", () => [read.platform(), read.vendor()]),
    digest(1, "display", () => [...read.resolution(), read.depth()]),
    digest(2, "hardware", () => [read.touch(), read.processors()]),
    digest(3, "region", () => [read.languages(), read.timezone()]),
  ]);
  // Let the basic digests settle before starting any blocking canvas work.
  if (choice.canvas) await digest(4, "canvas", () => drawing(check));
  // A stalled tag must not prevent the drawing from completing on time.
  if (tags) await tags;
  return observation;
}
