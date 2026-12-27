import { checkedConsent, type ClientObservation, type Consent, type Group } from "./groups";

type Name = "environment" | "display" | "hardware" | "region" | "canvas";
type Value = string | number | string[] | number[];

function missing(value: unknown): never {
  throw new DOMException("", value === undefined ? "NotSupportedError" : "NotFoundError");
}

function text(value: string): string {
  if (typeof value !== "string" || !value.length) missing(value);
  return value;
}

function count(value: number, minimum = 1): number {
  if (!Number.isSafeInteger(value) || value < minimum) missing(value);
  return value;
}

function environment(): Value[] {
  const platform = text(navigator.platform);
  const vendor = navigator.vendor;
  // Some browsers report the empty string as their vendor.
  if (typeof vendor !== "string") missing(vendor);
  return [platform, vendor];
}

function display(): Value[] {
  const width = count(screen.width);
  const height = count(screen.height);
  return [Math.min(width, height), Math.max(width, height), count(screen.colorDepth)];
}

function hardware(): Value[] {
  return [count(navigator.maxTouchPoints, 0), count(navigator.hardwareConcurrency)];
}

function region(): Value[] {
  const languages = navigator.languages;
  if (!Array.isArray(languages) || !languages.length) missing(languages);
  return [
    Array.from(languages, tag => text(tag).toLowerCase()),
    text(new Intl.DateTimeFormat().resolvedOptions().timeZone),
  ];
}

function drawing(): Value[] {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 24;
  const context = canvas.getContext?.("2d");
  if (!context) missing(undefined);
  context.fillStyle = "#136956";
  context.beginPath();
  context.arc(12, 12, 9.5, 0, 2 * Math.PI);
  context.fill();
  const pixels = context.getImageData(0, 0, 24, 24).data;
  if (pixels.length !== 24 * 24 * 4) missing(pixels);
  return [Array.from(pixels)];
}

async function digest(name: Name, read: () => Value[]): Promise<Group> {
  try {
    if (!globalThis.crypto?.subtle) return { status: "unsupported" };
    const bytes = new TextEncoder().encode(JSON.stringify([name, ...read()]));
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    const token = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
    return { status: "available", token };
  } catch (error) {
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
}

export async function measure(consent: Consent): Promise<ClientObservation> {
  const { canvas } = checkedConsent(consent);
  const groups = await Promise.all([
    digest("environment", environment),
    digest("display", display),
    digest("hardware", hardware),
    digest("region", region),
    canvas ? digest("canvas", drawing) : { status: "skipped" } as const,
  ]);
  return { version: 1, groups };
}
