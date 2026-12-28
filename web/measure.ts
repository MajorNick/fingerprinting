import { checkedConsent, unavailable, type ClientObservation, type Consent, type Group } from "./groups";
import { guardedReadings, missing } from "./readings";

type Name = "environment" | "display" | "hardware" | "region" | "canvas";
type Value = string | number | string[] | number[];
type Progress = { active: () => boolean; observation: ClientObservation };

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

function failure(error: unknown): Group {
  switch (error instanceof DOMException && error.name) {
    case "SecurityError":
    case "NotAllowedError": return { status: "blocked" };
    case "NotFoundError": return { status: "absent" };
    case "NotSupportedError": return { status: "unsupported" };
    case "InvalidStateError": return { status: "unstable" };
    case "TimeoutError": return { status: "timeout" };
    default: return { status: "error" };
  }
}

export async function measure(consent: Consent, progress?: Progress): Promise<ClientObservation> {
  const { canvas } = checkedConsent(consent);
  const observation = progress?.observation ?? unavailable("timeout", canvas);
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
      const token = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
      group = { status: "available", token };
    } catch (error) {
      group = failure(error);
    }
    if (active()) observation.groups[index] = group;
  }

  const read = guardedReadings(check);
  await Promise.all([
    digest(0, "environment", () => [read.platform(), read.vendor()]),
    digest(1, "display", () => [...read.resolution(), read.depth()]),
    digest(2, "hardware", () => [read.touch(), read.processors()]),
    digest(3, "region", () => [read.languages(), read.timezone()]),
  ]);
  // Let the basic digests settle before starting any blocking canvas work.
  if (canvas) await digest(4, "canvas", () => drawing(check));
  return observation;
}
