# Fieldbook · Session isolation stopped on a pre-existing marker

30 December 2026 UTC · [Offline summary](../../../output/cookie-isolation.html) · [Observations](observations.csv) · [Original method](protocol.md) · [Android 15 run](android15.md)

**Do not treat a new BrowserStack Live booking as a clean Chrome profile.** On the second Galaxy S25 booking, the dedicated cookie was visible **before any write**. We stopped at that first exception, removed the test cookie from the active Chrome context and verified absence both immediately and after a reload.

The result applies to the observed workflow. Both S25 bookings involved switching from Samsung Internet to Chrome. We did not observe an uninterrupted Chrome-only launch path across either boundary. We do not know the mechanism, whether the same physical device was assigned twice, or whether the earlier Fieldbook markers had the same cause.

## What happened

| Android 15 · normal Chrome | Before writing | After writing | After same-tab reload | Action |
| --- | --- | --- | --- | --- |
| D01 · Pixel 9 | Absent | Present | Present | Stop Session, then catalog |
| D02 · Galaxy S25 | Absent | Present | Present | Stop Session, then catalog |
| D03 · Galaxy S25 | **Present** | No new marker | No repeat test | Stop the chain and verify deletion |
| D04 · Pixel 9 | Unmeasured | — | — | Stopped before slot |
| D05 · Pixel 9 | Unmeasured | — | — | Stopped before slot |

Two of four planned boundaries were observed. The Pixel 9 to Galaxy S25 transition met the marker check. A repeat S25 catalog selection triggered the stop. Both source visits had passed the within-tab positive control. There were no direct Chrome-only boundaries. These are dependent observations from a short, sequential run with early stopping. They do not estimate a probability of cookie carryover.

### Setup and exceptions

* **Android 16** was registered first in `cbf2c65`. The [original order](schedule.csv) began on a Pixel 10. Live disabled DevTools for Android 16 Chrome. That booking ended without a marker read or write. The remaining four positions were held. The [support table](https://www.browserstack.com/docs/live/debug-website/devtools) is broader than the availability on this particular launch.
* **Android 15** had a separate [order](android15.csv), recorded in `4d325b1` before any control read. Two availability checks, one per manufacturer, ended without a control read or write. All three measured positions showed Android 15.0 and Chrome in Device Info. The Chrome application version was not recorded.
* An initial D01 launch opened Firefox and was stopped before the control. Only the verified Pixel 9 Chrome launch supplied a reading. D02 and D03 each opened Samsung Internet before Chrome was selected through Switch Browser. D03 required another selection when the first switch still displayed Samsung Internet. The operator confirmed the scheduled model, Chrome interface, HTTPS site and persistence switch before measuring. We make no claim of device continuity through these switches.
* An interrupted D02 console entry was cleared before execution. The completed write command checked for absence again before setting the cookie. The first observed outcome was retained. No control reading was replaced. Cleanup verification is separate from test readback.
* We used ordinary mode, one Live tab, one booking at a time and no Add Device. The operator confirmed a return to the catalog after each measured booking. There was no settings change, automated recording request, geographic change, real account login on a phone, public deployment, study ticket, fingerprint collection or submission.

## What was checked

The page was an existing first-party stylesheet opened as a top-level document on the Fieldbook HTTPS host. D01 navigated there from the unsubmitted landing page. The later bookings displayed the static file directly. Its body matched the local build before the run. The preflight response had no Set-Cookie header. The [Worker](../../../worker/lab.ts) serves this asset without creating a visit. The experiments did not invoke either study submission route.

The local operator used the standard browser console on that document. Each check required the exact origin, path, top-level context and CSS content type. Only the new name `fieldbook_isolation_control` was requested through the [named Cookie Store lookup](https://developer.mozilla.org/en-US/docs/Web/API/CookieStore/getAll). The original `fieldbook_session` cookie was neither queried nor changed by the control.

* **Absent** means no matching entry was returned.
* **Present** requires exactly one entry with the fixed value `1`, root path, Secure, SameSite Strict and no expiration. Creation omitted Domain and lifetime attributes. The name and value were constant across the test, with no per-device or per-booking identifier.
* **Stop** applies to an existing marker on entry, ambiguous attributes or a missing positive check. D03 performed no new positive write. A guarded expiration of only the matching control and two absence checks followed.
* **Cleanup** is verified for the active D03 context. A seed intentionally remained in each source context until Stop Session. The study cannot inspect previously released devices or provider storage. We did not use Clear stored cookies. Ordinary HTTPS requests can include same-origin cookies and may be logged by providers.

Before the live reads, isolated Chromium fixtures tested an empty context, a pre-existing marker, a different value, an expiring cookie and an unrelated origin. Those checks verified the procedure only. They contribute no live observations.

## Interpretation and next decision

[BrowserStack's documentation](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) describes disabling persistence as preventing restoration between sessions. We saw the switch off at all three checks. That does not identify the cause of this result. [MDN notes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) that session restoration can restore session cookies. There is no direct evidence here of a particular restore mechanism, provider bug, cross-account exposure or shared physical unit.

**Keep the 50-configuration benchmark on hold.** The [earlier Android panel](../android-collisions/results.md) remains a separate diagnostic. This test cannot reclassify any of those visits. It measures neither recognition, incognito persistence, IP changes nor false links.

The next useful check would be a separately approved, direct Chrome-to-Chrome pair with no intervening browser, using the same control design and a clean test namespace. Require a verified direct launch before both measurements. Stop if Live opens another browser or the marker is already present. Compare switching and direct workflows separately. A clean outcome would still leave the original enrollment ties unresolved.
