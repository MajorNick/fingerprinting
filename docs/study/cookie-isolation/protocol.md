# Fieldbook · Session cookie isolation control

30 December 2026 UTC · [Fixed order](schedule.csv) · [Reason for this check](../android-collisions/results.md#what-to-do-next)

**Question.** With BrowserStack Live cookie persistence off, is a dedicated fixed session marker from a supervised normal Chrome booking visible after using Stop Session and starting another booking in the same Orca Live tab? This tests an operational boundary. It cannot identify devices, attribute an observed marker to a particular source, or establish private-mode recognition.

## Before the first read

Use the listed Google and Samsung configurations on Android 16, no SIM, one Chrome booking and one tab at a time. The first booking seeds the check. Four possible boundaries cover each transition between the two listed models once. The schedule fixes catalog selections, not physical assignments. Keep browser protections unchanged. Check native mode, model, version, HTTPS and persistence on each booking. No Add Device, shared clipboard, session recording, sign-in on the phone, clearing general cookies or purchase. Record setup interruptions separately. A setup retry on the same entry is allowed only before the first read.

Use the [Live DevTools interface](https://www.browserstack.com/docs/live/debug-website/devtools) for the authorized Fieldbook HTTPS origin. The dedicated control surface is the existing public stylesheet opened directly as a top-level text document, without application code. Verify its origin, path and content type. Do not submit the landing page or create a ticket. The [Worker](../../../worker/lab.ts) serves the file statically. Normal web requests and provider logging remain possible. No deployment, new endpoint, observation export or identifier is needed.

## Checks and stopping rule

1. Use only the previously unused, non-identifying constant `fieldbook_isolation_control=1` for this run. Use the same host, root path, Secure and SameSite Strict attributes as the [study marker](../../../web/visit.ts). Omit Domain, Expires and Max-Age on creation. Leave the earlier marker alone. Inspect only the named control, retaining status labels. No browser attributes are measured.
2. Read before writing. An absent result permits a write. An existing marker, including unexpected attributes or multiple copies, **stops the chain**. Preserve the first result. Never overwrite it. A marker at the first booking is a baseline exception, not a cross-booking result.
3. On absence, recheck absence before setting the constant. Require readback as one valid session cookie. Reload the static document in the same tab and require the same result again. If any operation or session boundary is inconclusive, stop. Do not substitute another test or repeat a measurement to obtain a pass. End the booking through Stop Session and confirm the catalog before relaunching. Leave the constant in place through intended boundaries.
4. On the final booking or an early stop, remove only a confirmed matching control established in this run if present and accessible. Verify absence. Do not clear other cookies or change BrowserStack settings. Close the booking. Report any limits on cleanup.
5. Report planned, attempted and valid boundaries separately. A clean boundary requires a verified preceding seed and stop, then absence on entry and successful positive checks on the new booking. A positive entry blocks progression even if its origin is unknown. No run qualifies another study or reclassifies the prior ten marker exceptions.

[BrowserStack describes its persistence switch](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) as controlling restoration across sessions. Document the observed switch separately from the marker itself.
