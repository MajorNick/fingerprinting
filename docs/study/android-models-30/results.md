# Fieldbook · Thirty Android phone models in Chrome

31 December 2026 UTC · [Explore the offline dashboard](../../../output/android-models-30.html) · [Two-page report](../../../output/pdf/android-models-30.pdf) · [Fixed protocol](protocol.md) · [Schedule](schedule.csv)

**No-go for the current four-group rule.** All 30 scheduled models passed the six storage checks. Twelve models shared a complete reading with at least one other model. With one perfect repeat per model and all 30 enrolled, the [frozen exact rule](../v4.md) could resolve **18/30 (60%)** and would return unknown for 12. The goal of more than 90% requires at least 28 correct. The [protocol](protocol.md#analysis-fixed-before-the-first-reading) stops advancement on any collision.

This was a supervised BrowserStack Live benchmark in Orca. We measured **enrollment collisions**. There were no return or unseen queries. Correct, wrong and unknown rates on real returns and false links on unseen browsers are all **unmeasured**. The 60% figure is a conditional ceiling for the specified panel.

## Which phones tied?

| Identical reading across all four groups | Schedule positions | Android releases in order | Equal pairs |
| --- | --- | --- | ---: |
| Galaxy S25 Ultra, Galaxy S24 Ultra, Galaxy A34, Galaxy A35 | B25, B26, B28, B29 | 15, 14, 13, 14 | 6 |
| Galaxy S25 and Galaxy S23 | B01, B05 | 15, 13 | 1 |
| Pixel 7 and Vivo V30 | B06, B17 | 13, 14 | 1 |
| Oppo Reno 8T 5G and Oppo F29 | B18, B19 | 14, 15 | 1 |
| Realme P3 and Realme 11X 5G | B20, B21 | 15, 13 | 1 |

All 435 planned unordered pairs were comparable. **10/435 (2.30%)** of pairs tied, affecting **12/30 (40%)** of models. Pair frequency, the fraction of tied models and the probability of falsely linking an unseen browser answer different questions. The four-way tie alone contributes six pairs. The 18 singletons, four two-member groups and one four-member group give **23 distinct readings**.

The rule requires exactly one matching entry. For any tied entry, an exact repeat matches multiple entries and any changed return misses its own entry. No tied entry can be correctly resolved by this rule. A model with a unique enrollment can still change, fail to match or attract a wrong match.

**Choosing a winner would still miss the goal.** With one perfect repeat per model, a fixed deterministic decision based solely on these four groups must give identical inputs the same answer. A forced choice can get at most one member right per group, or 23/30 (76.7%), with at least seven wrong. This calculation assumes a fixed pool, no side information and no use of query order. It is separate from the abstaining rule.

## Where small pools mislead

| Models in scope | Count | Unique against all 30 | Unique inside selection | Distinct inside | Equal pairs inside |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All** | **30** | **18** | **18** | **23** | **10/435** |
| Android 13 | 10 | 6 | 10 | 10 | 0/45 |
| Android 14 | 10 | 6 | 8 | 9 | 1/45 |
| Android 15 | 10 | 6 | 10 | 10 | 0/45 |
| Samsung | 9 | 3 | 3 | 5 | 7/36 |
| Google | 6 | 5 | 6 | 6 | 0/15 |
| OnePlus | 3 | 3 | 3 | 3 | 0/3 |
| Motorola | 3 | 3 | 3 | 3 | 0/3 |
| Xiaomi | 3 | 3 | 3 | 3 | 0/3 |
| Vivo | 2 | 1 | 2 | 2 | 0/1 |
| Oppo | 2 | 0 | 0 | 1 | 1/1 |
| Realme | 2 | 0 | 0 | 1 | 1/1 |

Pooling matters. **Nine of ten equal pairs cross Android releases.** Summing the three isolated release results gives a misleading 28/30 unique (93.3%). The matcher would have to search all 30, where only six of ten on each release stand alone. Manufacturer and Android labels describe the bookings. Neither label breaks ties.

* One of 135 same-release pairs tied, compared with nine of 300 cross-release pairs. The only same-release tie was the Galaxy S24 Ultra and A35 on Android 14.
* Nine of 63 within-brand pairs tied, compared with one of 372 across brands. The Pixel 7 and Vivo V30 matched on all four groups despite different model, manufacturer and Android labels.
* These are two partitions of the same 435 pairs. The [joint counts](pair-counts.csv) split the pairs both ways. The tiny, deliberately selected brand groups cannot support a ranking of manufacturers.

## What the groups contributed

The [client](../../../web/measure.ts) and [readers](../../../web/readings.ts) define the four groups. A sole difference means the other three groups agreed. The final two columns are an additional descriptive check, calculated after collection by omitting one group at a time.

| Group | Distinct values | Equal pairs | Sole difference | Equal pairs if omitted | Unique models if omitted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Environment | 1 | 435 | 0 | 10 | 18 |
| Display | 17 | 21 | 111 | 121 | 2 |
| Hardware | 3 | 352 | 4 | 14 | 16 |
| Region | 4 | 162 | 7 | 17 | 11 |

Display was the only difference for 111 pairs. Environment offered no separation in this set. Seven pairs relied on region alone. Region combines language settings and time zone, so the panel cannot establish which component differed or whether it would repeat. No group values or optional display components are retained. A contribution to separation on one visit says nothing about stability on another.

## Comparison with the earlier panel

An exploratory comparison used only the two public schedules and their within-run tie relationships. The [earlier panel](../android-collisions/results.md) had 12 positions, including four on Android 16. Eight models matched this schedule on manufacturer, model and Android release. Across those eight positions, **the same three of 28 pairs tied in each run**. The remaining 25 pairs differed in both. We did not compare stored tokens between runs.

The Galaxy S25 Ultra, S24 Ultra and A35 formed the earlier trio. Each had a pre-existing marker then. All three tied again here after empty preflight checks and with fresh markers, and the newly included A34 matched them. This shows that the tie can occur without a visible pre-existing marker. It does not explain the earlier markers or establish that any particular handset, profile or value was reused. The earlier Pixel 10 and Pixel 9 pair could not be repeated because Pixel 10 was outside this schedule.

## Execution, exceptions and deletion

* Before measurement, commit `c21f6a0` fixed 30 different catalog names from eight manufacturers, ten each on Android 13, 14 and 15. Android 16 and above were excluded due to the earlier DevTools limitation. The standard HTTPS lab's HTML, stylesheet, main script and measurement bundle matched the local build during preflight. We used the existing deployment with normal Chrome, No SIM, cookie persistence off and ordinary protections. No new deployment, account-wide cookie clear, recording request or network switch occurred.
* BrowserStack selection and Device Info confirmed each model, Android release and Chrome. We checked the native interface and secure host. The labels are supervised configuration observations. No independent witness verified distinct physical devices or profiles. No account login on the phones, hardware identifiers or recruited participants were used.
* All 30 measured starts passed all six read-only checks on the lab origin before the affirmative test-device choice. The checks covered script-visible cookies, local storage, session storage, the IndexedDB database list, Cache Storage names, and service worker registrations and controller. They cannot inspect HttpOnly cookies, other origins, the HTTP cache or all profile state. Every visit also reported a fresh fixed session marker after collection.
* We added one cleanup step after successful delivery. We removed only the confirmed, newly written Fieldbook session marker and checked that it was absent before ending the booking. No failed start was cleared and reclassified. This prevents using these transitions to infer BrowserStack's natural reset behavior. The [six-booking isolation control](../cookie-isolation/after-clear/results.md) remains separate.
* There were 31 bookings for 30 submissions. At B05 the first Galaxy S23 booking opened the default page. After correcting the address, DevTools still lacked a verified active document. The origin guard prevented the storage read. That booking ended before a ticket, choice or measurement. We relaunched the same scheduled configuration once. No model was replaced or measured twice.
* At B02 the remote keyboard left an empty field. We refocused and verified the entered code before submitting. Delayed confirmations at B17, B18 and B20 were resolved by checking the prior action. At B22 the browser layout changed. We used keyboard navigation, checked the database label and verified zero scoped rows before issuing the ticket. There were no extra submissions, missing records or excluded measurements.
* One new single-use ticket per position yielded one redemption joined by receipt to evidence, quality and `study-v1` consent. All 120 baseline group statuses were available. Drawing was skipped and display parts omitted. The [Worker](../../../worker/store.ts) may store network tags in the quality row. Network fields were excluded from the comparison. The analysis used temporary run-specific remasking of the four keyed group values.
* All 31 bookings returned to the catalog. Each removal targeted the exact ticket. All five scoped counts and all five active table totals were verified zero before moving on, including after the last booking. The operator ticket was cleared each time. After reconciliation we removed the 30 temporary comparison records, temporary key and private run log. These checks cover active lab rows and local working files. They cannot verify provider logs, browser history or database recovery history.

## How to audit this result

1. Join [visits](visits.csv) to the [fixed order](schedule.csv) by slot. A blank `tied_with` means that no other entry matched all four groups. Check that each relationship is symmetric and every group lists all its other members.
2. Count nonempty lists for tied members. Sum neighbor counts and halve for equal pairs. Separately sum `size × (size − 1) / 2` across groups. Count all one-member groups for the ceiling. Each denominator uses `n × (n − 1) / 2`.
3. In the [pool summaries](summary.csv), `singletons_full` and `tied_full` retain all competitors. Other group and pair counts use just that row's selection. In [group counts](group-counts.csv), removing a group adds exactly its sole-difference pairs to the original tie count. The first four groups are always in the same order.
4. Direct Python enumeration, grouping by class and a separate in-memory SQLite calculation agreed on the same temporary observations, including the 12 pools, 48 group rows and nine pair splits. This cross-check verifies arithmetic only. Removing the comparison values prevents recomputing the individual group equalities from public files. The full tie graph remains auditable.
5. Run `python3 -B -m unittest discover -s tests -p test_android_models_30.py` from the project root. The [offline checks](../../../tests/test_android_models_30.py) cover the schedule, quality flags, graph, partitions, prior overlap and dashboard data. Chromium and WebKit exercised every model and subset selection at widths from 320 to 1,350 pixels, including arrow keys and offline loading. The two-page PDF was rendered and inspected separately.

## Decision

**Keep the separate 50-configuration expansion on hold.** The panel fails its collision criterion. Even resolving the four-way Galaxy tie alone would raise the best case only to 22/30. At least ten of the twelve tied positions would have to become unique without losing any current singleton to reach 28. A score change cannot distinguish exactly equal inputs. Keep ties unknown and require explicit user verification for consequential decisions.

These 30 purposively selected enrollments are a diagnostic panel. The 435 pairs share endpoints and do not justify an independent binomial interval. There is no estimate of normal-to-private or private-to-fresh-private performance, of repeatability after IP or time changes, or of false links on previously unseen browsers. The target below 0.1% remains untested and the population limit for wrong returns remains unset. [V5 qualification](../v5.md) stays blocked. No follow-up experiment or production use was initiated.
