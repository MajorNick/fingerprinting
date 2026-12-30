# Fieldbook · Android Chrome enrollment results

30 December 2026 UTC · [Explore the offline report](../../../output/android-collisions.html) · [Fixed protocol](protocol.md) · [Schedule](schedule.csv) · [Visit checks](visits.csv) · [Pool counts](summary.csv) · [Group counts](group-counts.csv)

**Stop before the 50-configuration benchmark.** In this BrowserStack panel, five of twelve configurations shared a complete reading with another model. Even if every entry repeated perfectly, the frozen rule could resolve at most **7/12 (58.3%)**. Separately, ten starts reported an existing session marker. The two issues each block progression under the [original decision rule](protocol.md#readout-fixed-in-advance).

This is a supervised lab observation and a conditional calculation. There were **no return visits, no unseen queries and no independently verified device identities**. No production decision follows.

## What tied

| Identical on all four groups | Positions | Equal pairs | Initial markers |
| --- | --- | ---: | --- |
| Pixel 10 on Android 16 and Pixel 9 on Android 15 | A03, A05 | 1 | Both present |
| Galaxy S25 Ultra on Android 15, Galaxy S24 Ultra and Galaxy A35 on Android 14 | A08, A09, A10 | 3 | All three present |

A pair and a trio give four equal pairs among 66 comparisons (6.1%). They affect five of twelve entries (41.7%). Seven singleton entries, one pair and one trio give **nine distinct combinations**. Counting distinct combinations as nine correct answers would give the rule credit for choosing between identical entries. The [frozen exact rule](../v4.md) abstains on ties. With one perfect repeat for every position, it would resolve seven and return unknown for five. At least eleven correct answers are needed to exceed 90% in twelve attempts.

| Pool considered separately | Complete | Fresh | Distinct | Singleton members | Tied members | Duplicate classes | Largest class | Equal pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All** | **12** | **2** | **9** | **7** | **5** | **2** | **3** | **4/66** |
| Android 16 | 4 | 1 | 4 | 4 | 0 | 0 | 1 | 0/6 |
| Android 15 | 4 | 1 | 4 | 4 | 0 | 0 | 1 | 0/6 |
| Android 14 | 4 | 0 | 3 | 2 | 2 | 1 | 2 | 1/6 |
| Samsung | 6 | 2 | 4 | 3 | 3 | 1 | 3 | 3/15 |
| Google | 6 | 0 | 5 | 4 | 2 | 1 | 2 | 1/15 |

**Pool composition matters.** One of 18 same-release pairs tied. Three of 48 cross-release pairs tied. Evaluating each release separately hides three of the four collisions. Within manufacturers, 4/30 pairs tied, compared with 0/36 across manufacturers. The subsets overlap. The manufacturer and Android labels were used only to describe the panel.

### What the four groups contributed

| Group | Distinct values | Equal pairs | Pairs differing only here |
| --- | ---: | ---: | ---: |
| Environment | 1 | 66/66 | 0 |
| Display | 7 | 7/66 | 24 |
| Hardware | 3 | 30/66 | 1 |
| Region | 3 | 45/66 | 1 |

In 24 pairs, display was the sole difference. On Android 15, all six pairs depended on display alone. A single reading cannot establish repeatability. No score was fitted and no optional measurements were taken.

**Why a different score cannot recover this panel.** With perfect repeats and only the four observed groups, a deterministic rule receives identical input from every member of a tie. Even if it always chose one member, only one could be right per group. That gives a separate mathematical maximum of 9/12, with at least three errors if every query is forced to a label. The prespecified rule abstains instead. Neither calculation estimates a population rate.

**Planned recheck.** The Galaxy S24 and S26 agreed on environment, display and hardware. Only region differed. In the [earlier normal comparison](../device-model-checks.csv) all four groups and the optional drawing agreed. Both runs flagged an existing S26 marker. Region combines language settings and time zone. We cannot tell which component differed, establish physical continuity across runs or attribute the change to a product improvement. Drawing was off here.

## Why the marker exceptions matter

Only A01 (Galaxy S24) and A07 (Galaxy S25) reported a fresh marker. Their single pair differed in hardware alone. Restricting to fresh starts therefore yields **0 equal pairs out of 1**, both Samsung. No fresh Google or Android 14 entry remains. Every tied configuration came from the other ten starts. The data cannot show what a clean twelve-entry panel would have produced.

The [client](../../../web/visit.ts) checks for a fixed session cookie after successful code validation and measurement. Every browser receives the same constant. A present marker establishes that the value was visible at that check. A fresh marker says it was absent and a write succeeded. Neither establishes who wrote a cookie, a distinct physical device or a first-ever visit. The marker never enters the equality comparison.

[BrowserStack's Live documentation](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) describes cookie persistence as disabled across sessions when the setting is off. We observed it off. We ended each booking and did not use Add Device. The first booking required manual navigation, while later sessions could open the existing test URL automatically. Session order and launch behavior were not randomized. The observed marker pattern remains unexplained. It does not demonstrate cookie transfer, a provider defect or a privacy breach.

## Execution and custody

* The protocol and schedule were recorded before the first submission in `1a0940c`. We used the existing hosted standard page and one ordinary Chrome submission per position. The Live device panel confirmed the scheduled model and Android release. Chrome showed a secure connection to the lab. There was no deployment, browser protection change, account sign-in on test phones, location change, recording request or multi-device testing.
* On each device we confirmed the supervised choice with both optional controls off. All 12 attempts produced exactly one joined redemption, evidence, quality and `study-v1` consent record. All had four available groups, a skipped drawing and no display breakdown. No measurement failed or was repeated. These were test-device choices, with no recruited participants or field witnesses.
* A01 needed address correction before navigation. The D1 controls changed during initial ticket issuance. A zero-row check preceded the successful issue. A02's first S26 booking lost its stream and ended before a ticket or submission. Only the replacement on the same configuration contributed. Catalog controls were reselected when their targets moved. No alternate configuration supplied any row.
* Each booking ended before the next. We removed only its test ticket, verified zero scoped counts and checked active table totals before proceeding. All final ticket, redemption, evidence, quality, consent, address-tag and operator-tag totals were zero. Service logs and recovery history are outside the scope of these checks.
* The existing [Worker](../../../worker/store.ts) keys each group. Scoped comparison values were independently remasked for this run and held in temporary local storage. Two calculations agreed before those records and their temporary key were removed. The retained CSVs contain public catalog labels, quality flags, anonymous tie relationships and counts. No raw values, keyed tags, visit codes, receipts or physical identifiers appear in the report.

## How to audit the counts

1. Join `visits.csv` to `schedule.csv` by slot. The last column lists the other slots in a full four-group tie. Blank means the entry stands alone. For a subset, keep only neighbors inside that subset.
2. Check that each relationship is symmetric and every member of a tied group lists every other member. Count nonempty lists to obtain tied members. Count listed neighbors and divide by two for equal pairs. Alternatively sum `size × (size − 1) / 2` across the groups.
3. Use `n × (n − 1) / 2` for the comparable pair denominator. A subset with fewer than two readings supplies zero comparisons. Do not interpret this as a zero collision rate. The dashboard reports a dash for those cases.
4. Python enumerated pairs and constructed classes separately. SQLite repeated the calculation in memory on the same remasked observations, including every subgroup and each group's sole-difference count. Agreement checks computation only. The deletion policy prevents a new comparison of original tags from the public files. The [group counts](group-counts.csv) preserve the descriptive totals.

The [offline regression checks](../../../tests/test_android_collisions.py) rebuild the twelve filtered views from the retained files. Run them from the project root with `python3 -m unittest discover -s tests -p test_android_collisions.py`. They check the fixed schedule, the visit log, symmetry and completeness of the tie groups, counts across manufacturers and releases, and the values in the self-contained HTML. The page was also checked offline in Chromium and WebKit at 320, 390 and 1,350 pixels, including empty subsets, keyboard navigation and print mode. These checks require no access to the lab.

## What to do next

**Diagnose session isolation before collecting more browser measurements.** In a separately approved BrowserStack-only control, use a dedicated test page with a constant, non-identifying session marker and no fingerprinting or server-side identifiers. Read its status before any write, check the write in the same tab and compare starts after a full stop and relaunch. Preselect launch order and repeat the check on both manufacturers, with ordinary protections and persistence off. Stop on an unexpected pre-existing marker or inconclusive control. Keep any follow-up separate from these twelve positions.

Even a clean control would leave the observed ties unresolved. Do not use a soft score to break identical readings. Retain abstention and reassess whether a workflow requiring explicit user confirmation is more appropriate. No additional live work or deployment was initiated.

The original normal-to-private, private-to-fresh-private, IP-change and time-gap questions remain unanswered by this panel. The 66 pairs reuse the same twelve purposively selected configurations, so a binomial interval over 66 purportedly independent trials would be misleading. No confidence interval for population recognition or false links can be estimated from these data. The unseen-browser target below 0.1% remains untested, the population wrong-return limit remains unset, and [V5 qualification](../v5.md) stays blocked.
