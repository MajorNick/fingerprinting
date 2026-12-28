# Hosted V3 release verification

28 December 2026 · [Participant site](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Operator procedure](protocol.md) · [Local V3 tools](../v3.md)

Cloudflare marked `e6bb4173` active, latest and ready at 100% for the existing Fieldbook Worker. Prior release `06120891` remains the V2 rollback point. Database, bindings, secret and host did not change. Logs and traces were disabled. No matching model, roster, panel, dashboard, private key or ticket issuer is in the public bundle.

## Changes to the supervised lab

The participant can choose V3's display comparison separately from the optional drawing. Both begin unchecked. With display comparison selected the operator uses the [local three-visit tool](../../../ops/lab-codes/v3.html) and a different 64-character code for each visit. Its SQL contains only digests. This installation uses a 15-minute validity window measured at D1 insertion. Without the extra choice, the existing [single-visit tool](../../../ops/lab-codes/index.html) and 32-character codes still work. No code is permanently valid.

A successful code check permits the previously approved browser readings. The V3 page uses the existing screen readings once and derives two temporary comparison tags. Screen size means the sorted pair of reported width and height. The second tag represents reported color depth. Neither tag can tell which numeric value changed. A separate booking uses a different key, so the operator page does not compare across bookings.

## Verification before real devices

- Checked the editor contents against the saved V2 bundle. Built the participant module from commit `951c13a` with Node 24.22.3. Repeated clean builds gave the same digest. Replaced an earlier draft when the final client change landed. Read back and compared the exact final draft before deployment.
- TypeScript passed. The final build passed 138 unit and integration cases and 77 Chromium browser checks, including approval before reads, legacy visits, a blocked component, delivery deadlines and the file-only operator. The existing Python suite passed 291 checks. Synthetic operator tests verified order, negative gaps, preserved unrelated data and cascaded deletion.
- Checked the public HTML, CSS and two scripts byte for byte. The server used no-store, restricted connections to the site and did not set a landing cookie. The operator and diagnostics paths returned 404. A never-issued code returned 403. Declining in Orca loaded only the entry script and CSS, with no receipt, measurement module or visit request.
- Checked the comparison query in the live D1 console with three unissued tickets. Initial active counts were zero for tickets, redemptions, evidence, quality, consents and both kinds of network tag.

| Release artifact | Verified value |
| --- | --- |
| Worker SHA-256 including final newline | `f31995bab6e1fbdc4a01ebeaf857aa2436522c9b184a41fde95cda741e8d76a5` |
| Entry | `index-7nfGSmIY.js` |
| Measurement | `measure-abT3cCZb.js` |
| Styles | `index-fdbqHp8q.css` |

Use [the lab build procedure](../device-lab.md#rebuild-locally) with the existing production domain. The rehearsal configuration is local only. Never upload the operator page or private study materials.
