# Fieldbook · The marker was visible after a direct Chrome relaunch

31 December 2026 UTC · [Offline report](../../../../output/direct-cookie-isolation.html) · [Protocol](protocol.md) · [Schedule](schedule.csv) · [Observed checks](observations.csv)

**Keep the 50-configuration benchmark on hold.** In BrowserStack Live, a second direct Chrome booking showed the test cookie before any new write. Both bookings showed cookie persistence off. We observed this outcome without switching browsers. Starting another booking is insufficient evidence of an empty browser profile for this study.

## One scheduled boundary, one exception

The [procedure](protocol.md) and [two positions](schedule.csv) were committed locally in `4c5655f` before Live access. Both positions ran once, in order. The single planned boundary was attempted and observed. It failed the isolation check. No position was skipped or substituted.

| Check in normal Chrome | E01 · Seed | E02 · Relaunch |
| --- | --- | --- |
| Marker on entry | Absent | **Present** |
| Immediately after setting the marker | Present | No write allowed |
| After reloading with the marker | Present | Skipped under the stop rule |
| Immediately after removal | Left in place through stop | Absent |
| After reloading following removal | No removal attempted | Absent |
| Stop Session and return to catalog | Confirmed | Confirmed |

* Orca restarted after preparation and before either booking. The restored Live tab loaded the catalog. On both launches, the operator selected the No SIM Galaxy S25 row for Android 15, verified keyboard focus on Chrome and launched it directly. Device Info showed Samsung Galaxy S25, Android 15.0 and Chrome. The native Chrome interface, secure Fieldbook host and persistence setting were checked separately both times. No intermediate browser was observed or selected. The Chrome build was not recorded.
* E01 passed the write and reload controls. After Stop Session, the catalog was confirmed at 09:21:29 UTC. The next launch request was logged 11 seconds later in that same Live tab. These are local operator checkpoints. They do not measure the provider's teardown time, cookie lifetime or assignment interval.
* E02 returned `DIRECT BEFORE PRESENT`. This was the first check in E02. The operator confirmed the displayed label, stopped immediately and made no new positive write. Reading the displayed label again adds no cookie observation. Both removal checks refer only to the accessible E02 context. The second catalog return was confirmed at 09:23:35 UTC.
* In the CSV, blank checks were deliberately omitted under the protocol. Times refer to logged actions or confirmations in UTC, including time spent checking the display. The schedule supplies browser, model, OS, mode and role.

## What the control measured

The only named lookup was for `fieldbook_direct_control`. Creation used a constant value of `1`, omitted Domain and expiration, and specified Secure, SameSite Strict and the root path. A positive result required exactly one matching name with those checked value, lifetime, path, Secure and SameSite attributes. It provides no unique source label. Other cookie names were never queried or changed by the test.

The [static asset handler](../../../../worker/lab.ts) served the top-level stylesheet used for the control. Preflight returned HTTP 200 with a CSS body identical to the local build and no Set-Cookie header. Each operation checked the top-level context, exact HTTPS URL and CSS document type. We did not inspect every remote response header. Ordinary requests may carry cookies and generate provider logs.

The test did not change settings, use Add Device, request a recording, clear account-wide storage, submit the application, collect a fingerprint or deploy code. We intentionally left the E01 marker through Stop Session. We cannot inspect released devices or verify deletion from provider storage.

Offline Chromium fixtures separately checked absence, positive readback, reload, refusal to overwrite, removal, retained unrelated data, unexpected values or lifetime or SameSite, and the document guards. Those checks validate the method only.

## Which explanation changed?

| Workflow on Galaxy S25 with Android 15.0 | Source | Next booking before a write |
| --- | --- | --- |
| [D02 → D03](../results.md) · Samsung Internet then Chrome in both bookings | Absent, then present through reload | Present |
| E01 → E02 · Chrome launched directly in both bookings | Absent, then present through reload | Present |

The two runs used different cookie names. We now have an example of the marker appearing on return without a deliberate browser switch. These short, purposive runs cannot measure a switching effect, establish a carryover rate or identify a cause. They do not tell us whether the same device or profile was assigned, whether any state was restored, or whether the earlier enrollment markers came from the same mechanism. There is no evidence here about other accounts.

[BrowserStack's Live guide](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) covers Android Chrome and describes persistence off as preventing cookies from following a session into the next one. It separately describes retention of stored cookies. The observed entry conflicts with that expected isolation. This does not establish a provider defect or a restoration mechanism.

## Decision and next useful check

Use BrowserStack for compatibility checks and supervised diagnostics. Keep its booking labels out of ground truth for fresh profiles, known returns or unseen devices. Seek clarification of the reset boundary before booking more devices. A useful question for BrowserStack support, **unsent**, is the following.

> With cookie persistence off in Live on Android 15 Chrome, should Stop Session followed by a direct launch of the same Galaxy S25 selection in the same Live tab start with an empty first-party session cookie store? Is there a documented reset-complete signal or delay before a new selection?

Even verified isolation would leave the [earlier ties](../../android-collisions/results.md) unresolved. Under perfect repetition, only seven of twelve enrollment records in that panel could be uniquely selected by the frozen exact rule. That ceiling describes that panel only. This cookie check adds no recognition trials, unseen queries, private visits, IP changes or independently verified identities. Neither population target can be evaluated. [V5 qualification](../../v5.md) remains blocked.
