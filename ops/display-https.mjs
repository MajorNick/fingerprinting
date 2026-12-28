// @ts-check
import { X509Certificate } from "node:crypto";
import { readFile } from "node:fs/promises";
import { isIPv4 } from "node:net";
import ipaddr from "ipaddr.js";

/** @typedef {{bind: string, cert: string, key: string}} DisplayTLS */

/** @param {DisplayTLS} options */
export async function loadDisplayTLS({ bind, cert, key }) {
  // Require a canonical literal. No wildcard, DNS lookup or interface discovery.
  if (!isIPv4(bind) || (bind !== "127.0.0.1" && ipaddr.parse(bind).range() !== "private")) {
    throw Error("Expected a private IPv4 bind address");
  }
  if (typeof cert !== "string" || !cert || typeof key !== "string" || !key) {
    throw Error("Certificate and key paths required");
  }
  const certificate = await readFile(cert);
  if (!new X509Certificate(certificate).checkIP(bind)) throw Error("Certificate does not cover this address");
  return { bind, cert: certificate, key: await readFile(key) };
}
