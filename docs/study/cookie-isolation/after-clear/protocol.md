# Fieldbook · Isolation after clearing stored cookies

31 December 2026 UTC · [Fixed order](schedule.csv) · [Earlier direct launches](../direct/results.md)

**Question.** After one explicit BrowserStack Live stored-cookie clear, with persistence disabled, do six direct normal Chrome bookings begin without visible Fieldbook site state? These are six catalog bookings on two models. Physical assignments and whole-profile resets cannot be verified here.

## Setup

1. In Orca's existing Live tab, use one setup session solely to request **Clear stored cookies** under Live settings. Confirm persistence is off. Check the service response and end this session through Stop Session, then confirm the catalog. [BrowserStack's guide](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) describes deletion after the session ends. Record the acknowledgment separately from the evidence of site isolation. No direct access to backend deletion status. Do not toggle persistence on, erase local Orca data, remove history or reset any device. No repeated purge between measurements.
2. If Live explicitly reports no stored cookies, record that distinct outcome. A refused or unconfirmed clear blocks the after-clear claim. This setup is excluded from the six. There is no seeding or preflight measurement on that device.
3. Use one Live tab and one single-device session at a time. Select No SIM and the scheduled Android 15 row, verify focus on Chrome and launch directly. Confirm the model, OS, browser, ordinary mode, secure Fieldbook site and persistence setting each time. No Add Device, browser switch, forced waiting interval, setting change, recording request, purchase, deployment, sign-in on the phone or lab submission. A selection that demonstrably never launched may be corrected.

## Measurements

Use the existing top-level Fieldbook stylesheet. Preflight confirmed HTTPS 200, CSS identical to the local build and no Set-Cookie. Require its exact HTTPS URL, document type and top-level context before every operation. No browser attributes, network addresses, identifiers or underlying storage contents are recorded.

* Before any test write, check six surfaces in order for reporting. Check script-visible cookies for this document, local storage, session storage, IndexedDB database names, Cache Storage names and service worker registrations or current control. Report each as empty, matching control, other state, or unavailable. Never export names or values. Visible cookies exclude HttpOnly and out-of-scope entries. Cache Storage excludes the HTTP cache.
* Use a single new constant name `fieldbook_reset_control` across the test. On an empty entry, recheck before writing. Set a host-only session cookie with value `1`, Secure, SameSite Strict and root path. Use the same fixed value for local and session storage, plus an empty database and an empty cache with the fixed name. No service worker is installed. It is a passive check. Require the five controls to be present and the sixth surface empty, immediately and again after a same-tab reload.
* Leave the test controls across Stop Session for F01 through F05 if all checks passed. Confirm the catalog before the next selection. F01 measures first entry after the clear. Only F02 through F06 can provide a boundary with a verified seed. There are at most five such boundaries.
* **Stop on the first nonempty or unverified entry, unexpected browser, failed positive control or uncertain session boundary.** No replacement, manual cleaning to earn a pass, overwriting a first read or new seed after a failed entry. Partial checks remain partial. Preserve the original reading and record every unattempted position.
* At F06 or an early stop, remove only confirmed matching controls established during this run from the accessible test context. For the database and cache require empty contents before removal. Recheck after removal and again after a reload when possible. Other data stays untouched. Previously released devices and provider storage cannot be inspected. Normal HTTPS requests can include cookies and service logging.

## Interpretation

Report the initial state, positive controls, cleanup and release separately. A failure on F01 is a baseline exception. A later nonempty entry prevents treating that boundary as isolated. Even success on all six would establish only the observed site checks for this sequence. No recognition rate, independent device count, general failure probability or causal effect of the clear can be inferred. The wider benchmark remains on hold.
