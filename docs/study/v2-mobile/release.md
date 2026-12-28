# Fieldbook V2 release check

28 December 2026 · [Device lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Operator guide](../device-lab.md) · [Phone protocol](protocol.md)

Cloudflare marked release `06120891` ready at 100% on the existing Worker. It replaced `7d4d17b4`. The supervised collector now retains groups completed before its three-second deadline. The ticket check, consent choices, five-group wire format, D1 schema and operator procedure stayed the same. The local component test, policy fitting and evaluation are separate from this deployment.

## Release verification

- Rebuilt the hosted lab from `0650d32` with Node 24.22.3. Checked the prior HTML, CSS, main script and measurement module against the saved previous build before changing anything.
- TypeScript, 95 unit and integration tests and five hosted Chromium checks passed before publication. The built module included neither the operator nor the local diagnostic app.
- The Cloudflare editor initially added indentation during input. Reading the draft back caught this before deployment. Replacing it with a single paste gave the correct checksum after restoring the final newline. The editor showed ten issues against generated JavaScript on both versions. The TypeScript source check passed.
- After deployment, all four public assets matched the new local files byte for byte. A code that was never issued returned 403. The operator and diagnostics paths returned 404. The landing response carried no cookie, disallowed storage by caches and restricted connections to its own origin. Worker logs and traces were disabled.
- During propagation an Orca tab loaded the old entry point and displayed disabled controls. A reload delivered the V2 entry point. Declining fetched no measurement module and submitted no visit. Check for active controls before issuing a code. If a page was open across the rollout, refresh it before starting.
- All active ticket, redemption, evidence, quality and consent tables were empty at baseline. Address and operator tag counts were zero.

The bundled module SHA-256 with its trailing newline is `4c26beaf03b38c05e5aaf3771d20508cd9ab8cc29ae5feea7e8c4cf17ab8bd2f`. The new scripts are `index-oInV1Ejh.js` and `measure-BEfEQJyC.js`. The stylesheet is `index-BIRbvYaC.css`.

## Isolated delay checks

Using the two verified asset sets, run each case three times per build in fresh offline Chromium contexts. Use the same 393 × 659 viewport, a fixture code, the drawing selected and local mock responses. In the two delayed cases leave only the specified group digest pending beyond the deadline. Count the available groups in the one submitted payload. No real tickets, device connections or Cloudflare writes are involved.

| Controlled case | Previous build | V2 | V2 readings that survived |
| --- | ---: | ---: | --- |
| No delay | 5/5 | 5/5 | All five |
| Drawing digest stalled | 0/5 | 4/5 | Environment, display, hardware and region |
| Display digest stalled | 0/5 | 3/5 | Environment, hardware and region |

All 18 checks returned the listed outcome with exactly one code check, one measurement module load and one submission each. A delayed basic reading can prevent the optional drawing from starting. If the module itself cannot load before the deadline, there are no completed groups to retain. These results describe two controlled failures. The earlier cloud timeouts have no known cause, and the phone study cannot replay them.

The [hosted browser suite](../../../test/hosted-lab.spec.ts) includes both stalled-reading cases as V2 regression checks. All seven hosted checks passed after the addition. Rebuilding produced the same module. To run them with installed dependencies, use `npm run test:browser -- test/hosted-lab.spec.ts`. The suite uses local fixtures and cannot issue or redeem real lab codes.
