// @ts-check
import { fields } from "../web/diagnostics/fields.mjs";
import { randomBytes } from "node:crypto";

export const lifetime = 30 * 60 * 1000;
const missing = new Set(["blocked", "absent", "unsupported", "timeout", "error", "unstable"]);
const tag = /^[0-9a-f]{64}$/;
const random = () => randomBytes(16).toString("hex");

/** @param {any} data @param {string[]} names */
function fieldsMatch(data, names) {
  return data && typeof data === "object" && !Array.isArray(data) &&
    Object.keys(data).length === names.length && names.every(key => Object.hasOwn(data, key));
}

/** @param {string[]} names @param {string} phase @param {Record<string, string>} values */
function valid(names, phase, values) {
  if (!fieldsMatch(values, names)) return false;
  const rows = Object.values(values);
  if (!rows.every(x => typeof x === "string" && (tag.test(x) || missing.has(x)))) return false;
  if (phase === "module_error") return rows.every(x => x === "error");
  if (phase === "module_timeout") return rows.every(x => x === "timeout");
  if (phase === "reading_timeout") return rows.includes("timeout");
  return phase === "complete";
}

/** @param {string} a @param {string} b */
function compare(a, b) {
  const first = tag.test(a) ? "available" : a;
  const second = tag.test(b) ? "available" : b;
  const result = first !== "available" || second !== "available"
    ? "unpaired" : a === b ? "same" : "different";
  return { first, second, result };
}

/** One supervised pair. The server drops both visits before returning the comparison. */
export class DiagnosticPair {
  #now;
  #expires;
  #consent;
  #fields;
  #code = random();
  #salt = random();
  #permit = "";
  /** @type {{permit: string, phase: string, values: Record<string, string>} | undefined} */
  #first;

  /** @param {() => number} [now] @param {"components-v2" | "display-v3"} [consent] */
  constructor(now = Date.now, consent = "components-v2") {
    if (consent !== "components-v2" && consent !== "display-v3") throw Error("Unknown consent scope");
    this.#now = now;
    this.#expires = now() + lifetime;
    this.#consent = consent;
    this.#fields = consent === "display-v3" ? ["resolution", "depth"] : fields;
  }

  get closed() {
    if (this.#now() >= this.#expires) this.close();
    return !this.#salt;
  }

  get code() {
    return this.closed || !this.#code ? null : this.#code;
  }

  /** @param {any} request */
  begin(request) {
    const code = this.code;
    if (!code || !fieldsMatch(request, ["code", "consent"]) ||
        request.consent !== this.#consent || request.code !== code) return null;
    this.#code = "";
    this.#permit = random();
    return { permit: this.#permit, salt: this.#salt, expiresAt: this.#expires };
  }

  /** A waiting visit may watch or withdraw, but cannot authorize new reads.
   * @param {any} request */
  allows(request, includeWaiting = false) {
    return !this.closed && fieldsMatch(request, ["permit"]) && !!request.permit &&
      (request.permit === this.#permit || (includeWaiting && request.permit === this.#first?.permit));
  }

  /** @param {any} request */
  accept(request) {
    if (this.closed || !this.#permit || !fieldsMatch(request, ["permit", "phase", "values"]) ||
        request.permit !== this.#permit || !valid(this.#fields, request.phase, request.values)) return null;
    const { permit, phase, values } = request;
    this.#permit = "";
    if (!this.#first) {
      this.#first = { permit, phase, values: { ...values } };
      this.#code = random();
      return /** @type {const} */ ({ status: "waiting" });
    }
    const first = this.#first;
    const comparisons = Object.fromEntries(this.#fields.map(key => [key, compare(first.values[key], values[key])]));
    this.close();
    return { status: /** @type {const} */ ("complete"), phases: [first.phase, phase], comparisons };
  }

  /** @param {any} request */
  withdraw(request) {
    if (!this.allows(request, true)) return false;
    this.close();
    return true;
  }

  close() {
    this.#first = undefined;
    this.#code = this.#permit = this.#salt = "";
  }
}
