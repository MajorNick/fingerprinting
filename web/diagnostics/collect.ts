import { withinDeadline } from "../deadline";
import { fields } from "./fields.mjs";

// Called only after the operator's one-use code has been redeemed.
export async function collectComponents(
  salt: string, signal: AbortSignal, grant: { expiresAt: number; confirm: () => Promise<void> },
) {
  if (!/^[0-9a-f]{32}$/.test(salt)) throw Error("Missing pair key");
  const current = () => Date.now() < grant.expiresAt;
  if (!current()) throw Error("Expired pair");
  const { observation: values, phase } = await withinDeadline(
    signal, () => import("./readings"),
    (status): Record<string, string> => Object.fromEntries(fields.map(name => [name, status])),
    (module, active, result) => module.readComponents(salt, () => active() && current(), result, grant.confirm),
    result => Object.values(result).includes("timeout"),
  );
  if (!current()) throw Error("Expired pair");
  return { values, phase };
}
