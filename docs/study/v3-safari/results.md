# Safari V3 on real iPhones

28 December 2026 · [Explore the results](../../../output/v3-safari.html) · [Release verification](release.md) · [Protocol](protocol.md) · [Data guide](data.md)

## Original six cases

**On the iPhone 16 running iOS 18.6, the display difference came from the reported dimensions. Color depth agreed.** The drawing differed on both starting modes. On the iPhone 14 Pro running iOS 16.3, all five original groups and both display parts agreed on both starting modes. These patterns held on both returns in each completed booking.

Four of six scheduled cases completed all three visits. The Worker accepted 13 of 18 planned visits and received all 91 expected readings on those 13 visits. Each visit contributed five original groups plus two parts of the display group. The five remaining visits could not be made on the managed iOS 26 devices.

| Case | Native Safari on | Start | First private return | Repeat against start | Differences observed on each return |
| --- | --- | --- | ---: | ---: | --- |
| S01 | iPhone 16 · iOS 18.6 | Normal | 304 s | 426 s | Drawing and display dimensions |
| S02 | iPhone 14 Pro · iOS 16.3 | Private | 304 s | 413 s | None |
| S03 | iPhone 17 · iOS 26.5 | Normal | Missing | Missing | Private browsing unavailable after the start |
| S04 | iPhone 16 · iOS 18.6 | Private | 305 s | 411 s | Drawing only |
| S05 | iPhone 14 Pro · iOS 16.3 | Normal | 305 s | 416 s | None |
| S06 | iPhone 17 · iOS 26.6 | Private planned | Missing | Missing | Private browsing unavailable before the start |

All eight completed returns used a fresh native private tab after the operator confirmed the private group was empty. Every accepted visit had a fresh session marker. The start and both returns stayed within a continuous Live allocation for each completed case. The four repeats supply a consistency check. The four first returns are the primary observations.

| Agreement with the original visit | First returns out of 6 planned | First returns out of 4 observed | Repeats out of 4 observed |
| --- | ---: | ---: | ---: |
| Five original groups | 2/6 | 2/4 | 2/4 |
| Four groups without the drawing | 3/6 | 3/4 | 3/4 |
| Environment, hardware and region | 4/6 | 4/4 | 4/4 |
| Screen dimensions | 3/6 | 3/4 | 3/4 |
| Color depth | 4/6 | 4/4 | 4/4 |

Among the four cases with observed returns, one of two normal-first cases and one of two private-first cases agreed on all five groups. Omitting drawing left agreement on one of the two completed normal-first cases and both completed private-first cases. Missing visits stay in the planned total and never count as observed differences. [Session notes](sessions.csv) and [visit flags](visits.csv) preserve the checks behind these counts.

## Managed private browsing

Safari reported that private browsing was unavailable under app or device management on the allocated iPhone 17 with iOS 26.5. Later allocations of an iPhone 17 and an iPhone 17 Pro, both on iOS 26.6, showed the same message before any code was issued. The devices retained their settings. A launch that returned to the dashboard before a phone view supplied no observations. The [availability log](availability.csv) keeps the extra setup check separate from S06.

Apple lists a [private browsing restriction for managed devices](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web). This evidence only establishes what was available on these allocations. **Private Safari on an unrestricted iOS 26 phone is unmeasured.**

## Separate iOS 17 follow-up

After the first managed-device restriction, the operator scheduled two exploratory cases on the iPhone 15 running iOS 17.5. They remain outside the original six-case totals. [Separate schedule](exploratory/schedule.csv) · [Visit flags](exploratory/visits.csv) · [Session notes](exploratory/sessions.csv)

| Case | Start | First private return | Repeat against start | Differences on each return |
| --- | --- | ---: | ---: | --- |
| E01 | Normal | 304 s | 420 s | Drawing and display dimensions |
| E02 | Private | 305 s | 421 s | Drawing only |

All six planned visits arrived, all 42 readings were available and all six markers were fresh. Both first returns showed a drawing difference. Screen dimensions changed only from a normal start. Color depth stayed the same. Both repeat checks reproduced their own first-return patterns. The four return addresses and operators matched their respective starts. These findings agree with the iPhone 16 running iOS 18.6 on this small set of checks. No causal explanation follows from the comparison.

## Network coverage

In the original schedule the four observed first returns and their four repeats had the same public address and network operator as their respective starts. There was no controlled switch. BrowserStack's [Live IP Location documentation](https://www.browserstack.com/docs/live/device-settings/change-location) specifies eligible multi-user plans and a device restart. These bookings used the existing single-user plan. No plan changes or paid add-ons were made.

## Cleanup and verification

All Live sessions ended. Across both schedules the Worker accepted 19 study visits with 133 of 133 readings available. This is an operational total. The comparisons above keep the two schedules separate. The operator removed all 21 issued tickets, including the two unused tickets from S03. S06 used no ticket. After each booking the operator checked the scoped flags and the active tables. Final counts were zero for tickets, redemptions, evidence, quality, consents, address tags and operator tags.

The offline report contains only approved catalog labels, status flags and elapsed seconds. Active deletion does not erase Cloudflare dashboard history or [D1 recovery data](https://developers.cloudflare.com/d1/platform/limits/). No matching model was deployed. See [how to reproduce the report](data.md#regenerate-from-the-project-root).

## What this establishes

The display split isolates which reported reading changed within a booking. The flags reveal neither the values nor the reason they differed. The two display parts must not be counted as independent votes alongside their combined group. The drawing and display patterns in S01, S02, S04 and S05 repeat those from [V2's four Safari checks](../v2-mobile/results.md) on the corresponding model and major OS. Those earlier bookings had no component split.

**Recognition remains off.** Environment, hardware and region repeated in all four completed bookings. The study did not search a pool of enrolled browsers or test unfamiliar visitors. Different phones can share all three groups. Each model here used a different OS, and a new booking can reuse hardware. These checks do not establish a causal OS effect, a recognition percentage, changed-IP persistence or the false-link limit.

For the remaining conditions, use an independently labeled, consenting field panel. Verify the same physical phone through a Wi-Fi and cellular handoff, confirm the edge change, and include similar models and unfamiliar browsers. See the [network procedure](../v3-network.md) and [field design](../../research/field-protocol.md).
