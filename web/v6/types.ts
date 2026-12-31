import type { Phase } from "../deadline";

export const fields = ["platform", "vendor", "resolution", "depth", "touch", "processors",
  "languages", "timezone", "androidMajor"] as const;
export const stores = ["cookies", "local", "session", "indexedDB", "cache", "serviceWorker"] as const;
export const hex32 = /^[a-f0-9]{32}$/;
export const hex64 = /^[a-f0-9]{64}$/;
export const missing = ["absent", "blocked", "unsupported", "unstable", "timeout", "error", "skipped"] as const;

export type Field = typeof fields[number];
export type Part = {status: "available"; token: string} | {status: typeof missing[number]};
export type Observation = {version: 6; fields: Record<Field, Part>};
export type Consent = {revision: "study-v6"; accepted: true; androidMajor: boolean};
export type Marker = "fresh" | "reload";
export type Profile = {build: string; nonce: string; marker: Marker; android: boolean; limited: boolean; expires: number};
export type State = "empty" | "expected_marker_only" | "unavailable" | "unexpected";
export type StorageChecks = Record<typeof stores[number], State>;
export type Quality = {marker: Marker; phase: Phase; storage: StorageChecks};
export type Visit = {ticket: string; build: string; consent: Consent; quality: Quality; observation: Observation};

export function exact(value: unknown, names: readonly string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    && Object.keys(value).length === names.length && names.every(k => Object.hasOwn(value, k));
}

export function hex(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}
