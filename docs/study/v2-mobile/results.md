# Fieldbook V2 on real phones

28 December 2026 · [Interactive report](../../../output/v2-mobile.html) · [Live lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Deployment checks](release.md) · [Preselected cases](schedule.csv)

**The V2 collector delivered all 120 readings across 24 visits.** Four basic groups agreed on 7 of 8 first private returns (87.5%). With the optional drawing, 6 of 8 agreed (75%). Both misses involving the drawing were on iPhone 16 bookings with iOS 18. Each second return produced the same agreement flags against its own starting visit.

**Recognition remains off.** A booking supplies a known pair. It does not establish which enrollment would win against other browsers. All 16 returns used the same observed address as their start. There were no independently unseen queries. The changed-IP, identification and false-link targets remain untested.

## What repeated

The four basic groups are environment, display, hardware and region. The fifth adds a canvas drawing selected separately on every visit. Each cell counts the returns where every required group was available and equal to the corresponding group at the start.

| Start → fresh private | First, four basic | First, all five | Second, four basic | Second, all five |
| --- | ---: | ---: | ---: | ---: |
| Normal | 3/4 | 3/4 | 3/4 | 3/4 |
| Private | 4/4 | 3/4 | 4/4 | 3/4 |
| Combined | 7/8 | 6/8 | 7/8 | 6/8 |

First returns are the primary checks. The second column pair is a repeat on the same bookings. The eight bookings represent four model and OS combinations with two starting modes each. BrowserStack does not supply independent physical identity labels for this study.

| Device and browser | Normal start, both returns | Private start, both returns |
| --- | --- | --- |
| iPhone 16 · iOS 18 Safari | M01 · Display and drawing changed | M05 · Drawing changed |
| iPhone 14 Pro · iOS 16 Safari | M07 · All five agreed, starting marker present | M03 · All five agreed |
| Pixel 9 · Android 15 Chrome | M06 · All five agreed | M02 · All five agreed |
| Galaxy S24 · Android 16 Chrome | M04 · All five agreed | M08 · All five agreed |

Environment, hardware and region agreed on all 16 returns. Display agreed on 14 and drawing on 12. These flags tell us whether each return agreed with its own start. Two differences from a start do not establish that the later values agreed with each other. The phones and OS versions vary together, which prevents assigning the Safari differences to a particular OS or hardware change.

## Timing and exceptions

- Every measured sequence used an uninterrupted BrowserStack Live allocation in Orca’s local browser. The [protocol](protocol.md) and schedule were fixed in `ae38091` before the first measurement. There were no model substitutions. Each private return followed an observed empty private state, had a fresh marker and arrived within the planned 300–1,800 seconds. The first returns took 305–307 seconds and the second took 367–409 seconds from the same original start. None of the address or network operator comparisons changed.
- **M07** had a marker on the initial normal visit. BrowserStack cookie persistence was off before the visit and when rechecked. The constant cookie cannot identify a device or establish the origin of the marker. We kept M07 in the primary results. With only the seven fresh starts, four-group agreement is 6/7 (85.7%) and five-group agreement is 5/7 (71.4%) at each return. The normal-start row falls to 2/3 for both variants. The private-start row is unchanged. Use **Fresh starts only** in the report to see this sensitivity check.
- **M02** had remote keyboard errors. One dropped character led to a placeholder during first-return setup. No code or reading went to that page. The operator re-entered the host, confirmed Chrome's secure site information and verified the Fieldbook page before issuing a ticket. Subsequent Android entries used individual keystrokes and a hostname check.
- Both choices fit on the iOS 16 screen, which had clipped Decline during the [earlier pilot](../cloud-pilot/results.md). iOS 18 offered to reduce protections during reloads. No browser protection was changed. Page reloads cleared the receipt display before tab closure and did not create additional submissions.

## What V2 changed

The new collector preserves completed groups when a later operation stalls. No mobile visit timed out in this run, so the live checks establish compatibility. In [separate offline controls](release.md#isolated-delay-checks) with the previous and current assets, V2 kept four readings when the drawing stalled and three when display stalled. The previous collector kept zero in both cases. A delay before any readings complete can still leave all groups unavailable. The earlier two live timeouts were on desktop bookings, and their cause remains unknown.

The [earlier 60-slot pilot](../cloud-pilot/results.md) used other configurations. Comparing its overall percentage to this phone-only sample would mix different populations. The next decision needs the [independent field procedure](../../research/field-protocol.md), including verified physical units, controlled network changes and independently unseen trials. A method that uses fewer groups may also confuse more similar devices. No threshold or matching policy was promoted.

## Verification and retention

All eight sessions ended. For every booking, the operator removed the three temporary tickets and checked ten zero counts for each ticket. The final D1 check showed zero tickets, redemptions, evidence rows, quality rows, consents, address tags and operator tags in active data. The [retention guide](../device-lab.md#remove-every-ticket) explains separate dashboard and recovery history. The [visit log](visits.csv) and [session notes](sessions.csv) retain only non-identifying comparisons, status, gaps and operational observations.

Run `python3 -m ops.mobile_rollout` from the project root for the checked JSON summary. Run `python3 -m unittest tests.test_mobile_rollout` to compare the embedded report with the source logs, and `npm run test:browser -- test/mobile-rollout.spec.ts` for the desktop and phone interactions. The offline HTML file works without a network connection.
