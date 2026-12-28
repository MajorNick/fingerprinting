# BrowserStack pilot findings

**27–28 December 2026 UTC** · [Decision brief](../../../output/pdf/cloud-pilot-decision.pdf) · [Browse all cases](../../../output/fieldbook/lab/cloud-pilot.html) · [Reproduce the counts](data.md#reproduce-the-offline-report)

**Keep recognition off.** The four basic groups agreed with the original visit on 29 of 40 first private returns (72.5%). Adding the drawing reduced agreement to 21 of 40 (52.5%). An exact rule can select the correct reference only when the readings agree. Ties can lower performance further. These counts describe the comparisons in this run.

All 60 scheduled slots closed. Cloudflare accepted 140 visits and 138 supplied all five readings. The 24 mobile bookings and 36 desktop VM bookings used 54 distinct combinations of catalog model, OS and browser. There were 12 slots per browser group. The 20 standalone visits exercised the private workflow. They have no independent proof of newness, so **the false-link rate is unknown**. These within-booking checks cannot score a similarity model or a search across all prior browsers.

## How stable were the readings?

Each cell shows **four basic groups · all five with the drawing**. The basic groups are environment, display, hardware and region. Both returns compare with the original start. The last column requires agreement twice in the same booking. A timeout earns no agreement.

| Starting mode | First return | Second return | Both returns |
| --- | ---: | ---: | ---: |
| Normal → private | 11/20 · 10/20 | 11/20 · 10/20 | 11/20 · 10/20 |
| Private → fresh private | 18/20 · 11/20 | 20/20 · 13/20 | 18/20 · 11/20 |
| Both starting modes | 29/40 · 21/40 | 31/40 · 23/40 | 29/40 · 21/40 |

| Browser group | Both returns after a normal start | Both returns after a private start |
| --- | ---: | ---: |
| iOS Safari | 1/4 · 0/4 | 4/4 · 1/4 |
| Android Chrome | 4/4 · 4/4 | 4/4 · 4/4 |
| Windows Chrome | 4/4 · 4/4 | 3/4 · 3/4 |
| macOS Safari | 0/4 · 0/4 | 4/4 · 0/4 |
| Desktop Firefox | 2/4 · 2/4 | 3/4 · 3/4 |

Across all 80 returns, the four groups agreed 60 times (75%) and all five agreed 44 times (55%). In each of the 38 complete sequences, the same groups agreed with the start on both returns. When both returns differed from the start on a group, the logs cannot tell whether they matched each other.

**What if the timeouts had succeeded?** Even crediting every missing reading as equal yields at most 31/40 (77.5%) on the first return for four groups and 23/40 (57.5%) for five. Removing the substituted slots and the unexpected start marker leaves 28/37 · 21/37 on the first return. These exclusions are a check on the conclusion. The main table retains the exceptions.

All 80 private returns were in the 300–1,800 second window. First returns arrived at 314–451 seconds (median 317), second returns at 351–502 (median 361.5). Both times are measured from the same start. The two returns were 37–101 seconds apart. The operator observed prior closure on every return, and all return markers were fresh. No 1-, 7- or 30-day result follows from these short gaps.

### Which groups changed?

| Comparison with start | Same | Different | Unpaired |
| --- | ---: | ---: | ---: |
| Environment | 78 | 0 | 2 |
| Display | 64 | 14 | 2 |
| Hardware | 74 | 4 | 2 |
| Region | 78 | 0 | 2 |
| Drawing | 48 | 30 | 2 |

The drawing differed on 30 of 32 Safari returns. The drawing agreed on all 46 comparable returns in other browsers, with two more unpaired. Display differed on 14/16 Safari returns from a normal start and 0/16 from a private start. Of the Safari bookings, only B07 on iOS 16 had equal drawings both times. The sample spans several versions. The optional drawing was selected separately on every visit.

Omitting the drawing from the exact comparison restores agreement on 8 first returns. It can also create more ties. In a [separate earlier check](../device-results.md#separate-comparison-of-similar-phones), a Galaxy S24 and S26 shared all five groups. An exact rule would have to say unknown if both were enrolled. The pilot provides no basis to relax a matching threshold.

## Which returns had a different edge address?

The edge compared each return with its own start. Same and different refer to the observed public address. Each booking can contribute to both address rows within its starting mode. The four- and five-group columns count returns, with incomplete pairs retained.

| Start | Observed address | Returns | Bookings | Four equal | Five equal |
| --- | --- | ---: | ---: | ---: | ---: |
| Normal | Same | 35 | 19 | 17/35 | 15/35 |
| Normal | Different | 5 | 4 | 5/5 | 5/5 |
| Private | Same | 37 | 20 | 35/37 | 21/37 |
| Private | Different | 3 | 3 | 3/3 | 3/3 |

**No controlled network switch occurred.** Eight of 80 returns had a different edge address from the start. All eight came from seven Windows bookings (B25, B26, B27, B28, B30, B32, B53). All five groups agreed on those eight returns. The network operator stayed the same on all 80 returns.

Only 6 of the 40 returns scheduled for a different address showed one. Two other returns had a different address where the schedule called for the original one. In B26 both returns differed from the start. We cannot tell whether those two addresses were the same as each other.

Only 6/40 bookings showed both address relations. Of these, 5 followed the planned order (B25, B27, B28, B30, B53), and 4 also supplied complete readings in both positions (B25, B27, B28, B30). All four used Windows Chrome. Spontaneous changes do not establish performance after a real Wi-Fi to mobile-data handoff.

## What the evidence means

The [pilot protocol](protocol.md) deliberately separates supervised lab observations from independent field labels.

Each measured sequence stayed in one uninterrupted BrowserStack allocation. A Cloudflare receipt confirms delivery. The operator saw the native mode and kept the starting visit fixed. Each private return required closing earlier private contexts, opening a fresh one and repeating the consent step. The constant marker is a check on session separation. It carries no identity. All elapsed times use the Worker's receipt clock, relative to that slot's original start.

A recorded group agreement requires two available readings. A verified difference rules out exact equality on that group. A missing reading earns no agreement. A single timeout can make all five comparisons unavailable. A pair of equal readings can still be shared by many devices. For an exact match, exactly one reference must agree. Two identical candidates mean the decision is unknown.

The retained logs contain catalog configurations, timing gaps, operator notes, status and comparison outcomes. The cloud study has no independently verified pool of physical units. We cannot construct all other candidate comparisons, resolve ties, estimate the frequency of each reading or distinguish a truly new device from a reused allocation. No similarity model was fitted or scored on these flags. No recognition endpoint was enabled. The separate [field roster](../../research/pilot-roster.csv) stays unused.

## Exceptions worth investigating

| Case | What the operator observed | What to do with it |
| --- | --- | --- |
| B02 | The initial normal visit on an iPhone 15 saw the constant marker. Cookie persistence was off. | The marker's origin remains unresolved. Keep the discrepancy visible and treat start freshness as unverified. |
| B04, B08, B12 | Four managed iOS 26 launches blocked private browsing before any code was issued. B08 included a second attempted model. | B04 used an iPhone 16 Plus and B08 a 16 Pro Max, both with iOS 18. B12 used a 15 Pro Max with iOS 17. All three planned iOS 26 slots remain unmeasured on that release. |
| B07 | A narrow Safari 16 page clipped the consent notice and its Decline button. Scrolling horizontally revealed both choices before each decision. | The three visits used the original build. The layout check below took place after the pilot. |
| B20, B25 | The first browser opened was Samsung Internet on B20. A resize prompt blocked keyboard entry on B25. | B20 switched to the assigned Chrome before measurement. The operator removed the three unused B25 codes before reopening. No failed setup contributed a measurement. |
| B32, B53 | Both first returns arrived 340 seconds after the start with all five readings timed out. The next private return gave five usable readings in each case. | Keep both timeouts. The 340 seconds include the planned wait and delivery. They do not measure collection time. |
| B50, B51, B54, B55 | The four timed macOS Firefox sequences displayed a sandbox warning. Standalone B58 and B59 did too. Hardware differed on both returns for the two normal starts with Firefox 162. The two private starts with Firefox 161 were stable. | Starting mode and version changed together. Replicate on stock, version-balanced installations before attributing the difference to private mode. |
| B59 | Orca restarted after a standalone visit had been accepted. | The recorded visit was reconciled and cleared once. A standalone visit contributes no return pair. |

The [setup ledger](setups.csv) lists all attempts that ended or switched browser before measurement. The [session notes](sessions.csv) also record other warnings, keyboard corrections and delayed delivery. A delay alone is insufficient evidence that a particular measurement timed out. No warning prompted a change to browser protections.

### Which delays affect the readings?

The [browser controls](../../../test/hosted-lab.spec.ts) use local, mocked responses with dummy submissions. The [client](../../../web/groups.ts) starts its three-second budget after code approval. It includes loading the measurement module. The receipt arrives after that phase.

| Delay isolated in an offline test | Observed outcome |
| --- | --- |
| Hold code approval for 3.1 seconds | The client waited. It obtained all five readings after approval. |
| Hold the measurement module past the deadline | One visit reported five timeouts. The monitored platform getter saw no late read after release. |
| Hold the receipt for 3.1 seconds after submission | All five readings were already in the one submitted visit. The code field was empty and disabled until the receipt arrived. |

These controls separate three possible delays. They cannot diagnose the two live timeouts retrospectively. Check delivery against the existing code before considering any new attempt. Keep the first result even when a later visit succeeds. In the next supervised lab wave, record the **phase** of a failure using a fixed status on the operator sheet. Avoid detailed timing histories.

### Safari 16 consent layout

The measured run used one release. On iOS 16 the right edge of [the original private page](../../../output/fieldbook/lab/cloud-pilot/B07-private.png) clipped Decline. The operator [scrolled to read both choices](../../../output/fieldbook/lab/cloud-pilot/B07-notice2.png) before continuing. Four other iOS launches showed a separate [managed restriction](../../../output/fieldbook/lab/cloud-pilot/B08-notice.png) that a layout change cannot address.

The original production CSS minifier emitted width and height ranges. [WebKit added that media-query syntax in Safari 16.4](https://webkit.org/blog/13966/). The [lab build](../../../ops/build-lab.mjs) now sets [Vite's CSS target](https://vite.dev/config/build-options.html#build-csstarget) to cover Safari and iOS 16.0. Six media queries now use max-width and max-height. The JavaScript inputs, measurement budget, consent requirements and comparison protocol stayed the same.

The [build check](../../../test/lab-client.test.ts) examines the minified CSS. The [offline phone check](../../../test/hosted-lab.spec.ts) verifies both actions at 393 × 659, declines after selecting the optional drawing and checks for requests, cookies and observed reads.

After all 60 slots closed, the updated Worker went live. In a separate BrowserStack allocation on the same model and OS, an iPhone 14 Pro with iOS 16.0, both choices fit without horizontal scrolling in [normal](../../../output/fieldbook/lab/cloud-pilot/B07-notice3.png) and [private](../../../output/fieldbook/lab/cloud-pilot/B07-notice4.png) Safari. Tapping Decline displayed the declined state in each mode. In private mode, restarting cleared the optional choice, Continue opened an empty code form and Cancel ended it. This visual check issued no codes and contributed no measurements.

## What to improve next

1. **Collect independent labels.** Follow the [operator protocol](../../research/field-protocol.md) and [label guide](../labels.md). A coordinator verifies the physical unit, installation, browser profile and household outside the app. Assign one anonymous unit alias for all visits on that browser. Reserve unseen units independently and check they were never enrolled. Use a new random code and separate consent per visit. The coordinator checks the full receipt and keeps the mapping offline. A label must never come from the predicted match, browser measurements, marker or booking name.
2. **Verify the transition and network.** Balance browser versions across modes. Keep stock protections and test managed builds separately. Observe closure of all private contexts. Use two real connections, rotate their order and verify each actual relation at the edge. Retain deviations. Use at most one prespecified return per unit per condition.
3. **Finish enrollment first.** Use enough parallel operators for the pool to exist before the first scored query. Anchor each immediate return to its own start, at 5–30 minutes. Study 100, 1,000, 10,000 and 100,000 references and intervals of 1, 7 and 30 days only where the corresponding real units and elapsed time are available. Keep all other cells unmeasured.
4. **Compare the same candidates offline.** Separate fitting, tuning and blind cohorts by device and household within one wave. Use the same mixed pool for both methods. Compare exact and interpretable similarity rules with and without the optional drawing. Count correct links, wrong links, unknowns and collection failures. Keep a separate lookalike panel. Seal predictions before the evaluator joins the labels. A locked configuration that clears every gate in a fresh blind evaluation can enter review for a restricted shadow evaluation only. No automatic account or fraud decisions follow.

### Labels, sample sizes and stopping decisions

The next step is a **60-unit field rehearsal**. Assign 12 independently verified units per group. Four start normally and four in private. The other four are verified new units with a single private visit each. Keep the cloud bookings out of this count. The [field workflow](../labels.md) currently supports P01–P60, one immediate checkpoint and two exact variants. It needs a separate intake, authenticated transfer and encrypted coordinator records. Its 48-hour ticket expiry cannot support a 30-day study.

| Stage at one checkpoint | Independent units | Planned visits | Decision |
| --- | ---: | ---: | --- |
| Field rehearsal | 60 | 140 | Can operators verify 40 references, 80 returns and 20 new units? Check exact ties and collection failures. |
| First discovery comparison | 300 | 700 | Fit on 100 references with 200 returns. Tune separately on 100 more references, 200 returns and 100 new units. |
| Example blind test with a 100-reference pool | 4,705 | 4,905 | Needs 50/50 correct in each of four return conditions and no false links on 4,605 new queries. |
| Example blind test with a 1,000-reference pool | 5,605 | 7,605 | Needs at least 466/500 correct in each condition and no false links on 4,605 new queries. |

These are separate rosters. The two blind rows are **alternative** examples. They exclude fitting, tuning and the deliberately similar devices. No unit or household can cross cohorts. Each 100-reference pool contains ten normal and ten private starts per browser group. Each reference supplies one same-address and one changed-address return in the designated mode. Each independently unseen unit supplies one query against the entire frozen pool. Count queries against the whole pool, regardless of how many candidate pairs each query produces.

For one locked pool, method and checkpoint, the [design](../../superpowers/specs/2026-12-27-browser-recognition-design.md#counts-and-decision-rules) assigns 1% one-sided error to each of five tests. The targets are **more than 90% correct per return condition** and **below 0.1% linked on new queries**. With zero false links in n independent new queries, the upper bound is `1 − 0.01^(1/n)`. It is 20.57% at 20 and 4.50% at 100. It first falls below 0.1% at 4,603. Equal group sizes require 4,605, or 921 per group. More claims need a new error budget. These counts illustrate numerical thresholds. They do not establish independence, adequate power or a pass on these bookings.

For each starting mode, count the designated returning units whose references are complete and unique in the entire frozen pool. Divide by all units designated to return in that mode. This is the ceiling for exact recognition even with perfect repeats. Include distractors when checking for duplicates. Only designated returners enter the denominator. Stop an exact variant if this ceiling is at or below 90%. Keep the decision unknown whenever the evidence is inconclusive.

## Run and retention

The [Live product description](https://www.browserstack.com/live) distinguishes physical phones from desktop VMs. BrowserStack also documents [shared devices on its public cloud](https://www.browserstack.com/docs/custom-device-lab/references/frequently-asked-questions), [multi-device plan requirements](https://www.browserstack.com/docs/live/multi-device-testing/single-tab) and [IP geolocation availability](https://www.browserstack.com/docs/live/device-settings/change-location). The available Live slot ran sequentially. Analysis and independent review ran in parallel. There was no location override, plan upgrade or use of the Fingerprint Pro trial.

[Apple's management guidance](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web) explains that administrators can restrict Safari Private Browsing. A notice on a managed allocation does not establish that the feature is unavailable on all phones with that OS. [WebKit's account of private browsing](https://webkit.org/blog/15697/private-browsing-2-0/) documents deliberate changes to drawing readback and reported screen metrics. These are plausible context for the Safari differences. The comparison log cannot identify the cause of an individual difference.

All 140 accepted tickets and the three unused tickets from the interrupted B25 setup were removed. Scoped checks verified ten zero counts per ticket. After the last measured visit and again after the layout check, the D1 console showed zero tickets, redemptions, evidence rows, quality rows, consents, address tags and operator tags. The [deletion procedure](../device-lab.md#remove-every-ticket) covers active tables. Dashboard query history and [Cloudflare D1 Free recovery history](https://developers.cloudflare.com/d1/platform/limits/) are separate. Recovery history can persist for seven days.

The [schedule](schedule.csv) is unchanged from the pre-collection revision `147f45c`. The [visit log](visits.csv), [session log](sessions.csv) and [setup attempts](setups.csv) are fixed in `7ec67f8`. The Worker served release `e681db0a` for this pilot. The later release `7d4d17b4` changed responsive CSS and the linked asset filenames. The delivered HTML, CSS and both JavaScript assets were checked against their respective local builds. Cloudflare’s editor reported the same ten type diagnostics on the minified module before and after the change. The TypeScript source check passed. The offline reports and captures contain no live codes, receipts, network addresses or measurement tokens.
