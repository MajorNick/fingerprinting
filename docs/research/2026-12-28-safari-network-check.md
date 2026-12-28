# Safari and a change of public IP

28 December 2026 · Exploratory analysis and proposed test · [Field protocol](field-protocol.md)

**Recommendation.** Keep the current collector for the next controlled test. Compare exact agreement with a model that does not require canvas or display equality. Test on verified, similar devices before deciding whether the change helps. Keep IP and network information outside the score.

## What changed on Safari

Each row counts the first fresh private return against its own start. Four groups exclude drawing. Three groups also exclude display, leaving platform and vendor, touch and processor counts, and languages and time zone. The three-group column is an exploratory check selected after seeing the results.

| Study | Start | All five agree | Four agree | Three agree | Different edge IP |
| --- | --- | ---: | ---: | ---: | ---: |
| Earlier iOS | Normal | 0/4 | 1/4 | 4/4 | 0/4 |
| Earlier iOS | Private | 1/4 | 4/4 | 4/4 | 0/4 |
| Earlier macOS | Normal | 0/4 | 0/4 | 4/4 | 0/4 |
| Earlier macOS | Private | 0/4 | 4/4 | 4/4 | 0/4 |
| V2 iOS | Normal | 1/2 | 1/2 | 2/2 | 0/2 |
| V2 iOS | Private | 1/2 | 2/2 | 2/2 | 0/2 |

To reproduce, join the [earlier visits](../study/cloud-pilot/visits.csv) and [V2 visits](../study/v2-mobile/visits.csv) to their respective [earlier schedule](../study/cloud-pilot/schedule.csv) and [V2 schedule](../study/v2-mobile/schedule.csv) by case. Keep Safari and `r1`. Require `same` for every included pair flag. A missing comparison stays in the denominator. Excluding the [M07 starting marker exception](../study/v2-mobile/results.md) leaves V2 at 1/3, 2/3 and 3/3 across both starts. Neither study saw an address change on any Safari return, including repeats.

The two iOS 18 bookings in V2 reproduced different failures. Drawing changed on both. Display also changed on the normal start. [WebKit describes noise in canvas readback and adjustments to screen metrics](https://webkit.org/blog/15697/private-browsing-2-0/). The [collector](../../web/measure.ts) combines dimensions and color depth, so the existing records cannot tell which component moved. Leave Safari protections enabled.

## What could actually improve decisions

1. Measure how many **different** verified browsers agree on the same three groups. Include two or more similar iPhones with the same OS, language and time zone in a separate challenge set. In the [iPhone 13 versus 14 normal comparison](../study/device-model-checks.csv), only the region group differed. That comparison leaves the shared-region case open.
2. Use the [offline study design](../superpowers/specs/2026-12-27-browser-recognition-design.md). Compare exact agreement, agreement without drawing, and an interpretable model that learns how often each group agrees on genuine versus unrelated pairs. Keep missing readings separate from disagreements. Estimate weights on separate devices. Avoid making a display difference an automatic rejection. If the leading candidates tie or evidence is weak, return unknown. Exclude IP, network, starting mode, marker, ticket and device labels from scoring.
3. Report correct links, wrong links and unknowns across each whole pool. Count unknowns as missed recognitions on genuine returns. Check how often a never-enrolled browser links to **anyone**. The historical pair flags cannot reconstruct the competing enrollments. If a high-agreement subset merges many similar phones, it fails as a recognition rule. The [qualification thresholds](2026-12-27-evidence.md) remain above 90% correct in each return condition and below 0.1% false links for new browsers.

## Which network test to run

| Setup | What it establishes |
| --- | --- |
| Current single-user BrowserStack Live subscription | Run same-allocation compatibility checks. Log spontaneous public address changes separately. [IP Location](https://www.browserstack.com/docs/live/device-settings/change-location) requires an eligible multi-user plan. Changing GPS supplies no evidence about the address. |
| Eligible Live subscription | After the baseline, close private tabs and choose **Change Location → IP Location**. Select a different location, leave **Set as Default** off and confirm. BrowserStack restarts the device and disables Local Testing. Record the restart. If continuity is uncertain, end the pair and classify it as unverified. A separate booking of the same model cannot restore the evidence. |
| BrowserStack Local on an approved test network | [Force Local](https://www.browserstack.com/docs/live/local-testing/force-local-proxy) routes web traffic through that network and restarts the session when enabled. This can check routing. It does not establish physical continuity or a cellular handoff. |
| Supervised iPhone or Mac | Best evidence for the field pilot. Switch the iPhone between Wi-Fi and cellular, or a Mac between Wi-Fi and an independent hotspot. BrowserStack [SIM devices support SMS but lack mobile data](https://www.browserstack.com/docs/live/device-settings/sim). |

## Run one verified sequence

Use controlled lab devices or consenting volunteers under the [field protocol](field-protocol.md). The [roster](pilot-roster.csv) reserves four normal starts, four private starts and four unseen units for **each** Safari platform. Keep the balanced five-platform pool for recognition scoring. A Safari-only rehearsal can check the procedure.

1. Confirm the physical unit and profile independently. Record a normal or private start on connection A. Keep language, time zone, location settings, orientation and browser settings fixed. Use a new code and explicit consent on each visit.
2. Test one fresh private return on A and one on B, both 5–30 minutes from the original start. Reverse the order for half of each starting group. Close **all** private tabs and windows before every return, verify the empty state and record the fresh marker. Record any restart, failure or unexpected marker.
3. Compare each return to the original start with the [existing pair query](../../ops/lab-codes/pair.sql). The [Worker](../../worker/edge.ts) checks the public address seen by Cloudflare. Require `edge=same` for A and `edge=diff` for B. A change of network operator (`net`) is optional. Keep `unverified` separate. A switch with the wrong observed relation is a deviation. Never select a better retry or store a raw address.
4. Retain only the permitted comparison flags and audit notes. Follow the [lab deletion checks](../study/device-lab.md) for hosted compatibility tests. Keep field labels in the separate controlled study. Report normal → private and private → fresh private separately, each with unchanged and changed public IP.
