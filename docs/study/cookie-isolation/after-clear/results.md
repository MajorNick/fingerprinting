# Fieldbook · All six Chrome bookings passed the site storage checks

31 December 2026 UTC · [Interactive offline report](../../../../output/after-clear-isolation.html) · [Protocol](protocol.md) · [Order](schedule.csv) · [Session log](bookings.csv) · [Storage readings](observations.csv)

**Five of five transitions passed the Fieldbook isolation checks.** The first booking provided a baseline, then each of the next five began with no visible state after the preceding booking had demonstrably stored five controls. There were three Galaxy S25 and three Pixel 9 selections. We have no independent count of the phones or browser profiles involved.

## What changed

The [earlier direct S25 pair](../direct/results.md) found a cookie at the start of the second booking with persistence off. This time the operator used **Clear stored cookies** once in a separate setup session, with persistence already off. Live acknowledged the request with “Cookies will be cleared after the session”. The operator ended that session using Stop Session and confirmed the catalog at 09:50:15 UTC. No further stored-cookie clear occurred. [BrowserStack describes this as an end-of-session action](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance). Backend deletion is outside our view.

The setup session had no storage measurement. The [order and stop rule](protocol.md) were committed locally in `70c5579` before the clear. All six scheduled positions ran exactly once, in one Orca Live tab with no SIM, direct normal Chrome and Android 15.0. The operator checked the selected Chrome control, Device Info, native interface, secure Fieldbook host and persistence switch on each booking. Each booking ended through Stop Session with a verified return to the catalog. No browser switch, Add Device, new deployment, fingerprint measurement or study submission occurred.

## What we observed

| Booking | Selection | Gap | Entry | After write | After reload |
| --- | --- | ---: | --- | --- | --- |
| F01 | Galaxy S25 | 69 s from setup | Empty | Five controls | Five controls |
| F02 | Galaxy S25 | 10 s | Empty | Five controls | Five controls |
| F03 | Galaxy S25 | 10 s | Empty | Five controls | Five controls |
| F04 | Pixel 9 | 19 s | Empty | Five controls | Five controls |
| F05 | Pixel 9 | 8 s | Empty | Five controls | Five controls |
| F06 | Pixel 9 | 4 s | Empty | Five controls | Five controls |

Gaps run from the prior catalog confirmation to the next launch request. They are local operator checkpoints. The times do not measure teardown duration, device allocation or an exact interval to the next site request. The 69-second setup gap included an offline check of the procedure. No minimum delay was imposed.

* **Entry.** All six storage categories were empty at the first check of every booking. No booking required manual site clearing. There were no missing positions or substituted readings.
* **Positive controls.** All six bookings showed the fixed test cookie, local and session storage entries, empty IndexedDB database and empty Cache Storage container immediately after creation and again after reloading. The service worker check remained empty. We never registered one, so its removal behavior was not challenged.
* **Between bookings.** The first five bookings retained their test controls through Stop Session. Both S25 repeats, the S25 to Pixel transition and both Pixel repeats began with empty checks. This is one ordered sequence. The five controls in a booking share a context and do not supply five independent trials.
* **Cleanup.** F06 removed the five controls from its active context. All six checks were empty immediately afterward at 10:03:08 UTC and again after a reload at 10:03:39. The last catalog return was confirmed at 10:03:47. No earlier device or provider store could be audited after release.

## Reading the evidence

The [session log](bookings.csv) includes the separate setup session. The [observation file](observations.csv) contains 20 rows. There are six entry, six write and six reload checks, plus two cleanup checks for F06. Each row records the time the result was confirmed, with `empty` or `control` for each category. A second look at a displayed status was never counted as another reading.

The control page was the existing top-level HTTPS stylesheet. A preflight response matched the local CSS file and had no Set-Cookie header. Operations checked the exact URL, document type and top-level context. Only result labels were retained. The cookie check covers entries visible to script at that URL. It cannot see HttpOnly or out-of-scope cookies. The site checks do not cover the HTTP cache, other origins, browser history, settings or device identity. Closing a tab alone can remove session storage. Network requests may carry cookies and generate service logs.

The operator collapsed an overlapping toolbar and closed an incidental Local Testing popover on F01. No Local connection was established. On F04 the Device Info panel did not open during startup and was opened successfully before reading. On some launches Chrome briefly displayed its default page before the requested document loaded. No control was executed on that page. No measurement was repeated to obtain a pass.

Offline Chromium checks covered an empty context, positive writes, reloads, a second tab, refusal to overwrite, preservation of unrelated data, a simulated restricted API and service worker, and wrong document guards. These checks contributed no live observations.

## Decision

**Use the pre-write checks for supervised Fieldbook diagnostics. Keep the 50-configuration recognition benchmark on hold.** The observations show that the intended empty starting state was attainable here. Any later booking with nonempty or unavailable checks should be recorded and excluded from an empty-start analysis without silently cleaning and relabeling it.

The two direct S25 repeats here were requested after 10 seconds each. The [earlier direct exception](../direct/observations.csv) followed an 11-second gap. The [earlier switched-browser exception](../results.md) also remains on record. There was no randomized comparison or verified device assignment. The runs used different control names and differed in timing and storage coverage. We cannot identify a reliable delay, show that the clear caused the change or estimate a general failure rate.

A verified empty site does not establish a new profile or a previously unseen device. A future recognition test still needs independently verified assignments, consent and a separate approved study. The [Android enrollment ties](../../android-collisions/results.md) remain unresolved. This study contributes no private visits, known-return trials, IP-change tests or false-link estimates.
