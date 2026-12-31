# Which Safari improvements could change the decision?

28 December 2026 · [Interactive pairs](../../output/safari-lookalikes.html) · [Run record](../study/safari-lookalikes/results.md) · [All 32 comparisons of rule and starting mode](2026-12-28-safari-subsets.csv)

**Test whether similar phones can be separated at enrollment before tuning another matcher.** Six of the 16 normal-start returns had two candidates whose original readings agreed in all five groups. A better model of how the same phone changes cannot distinguish two identical starting records. Keep ambiguous results unknown and leave recognition offline.

## Where the nine correct answers came from

The exploratory rule required environment, hardware and region, then checked display only to break ties. It selected the right phone on 9 of 16 normal-to-private returns. The [original analysis](../study/safari-lookalikes/results.md) also found that removing the correct phone caused it to accept the other phone on 10 of 16 queries. That second outcome is the reason to reject the rule.

| Which normal-start pairs supplied the nine? | Correct | What separated the candidates |
| --- | ---: | --- |
| L01, L05, L07 | 6/6 | Different region groups. Language and time zone were combined. |
| L03, L08 | 2/4 | Shared region, iOS 16. Only L08 separated, on display. |
| L04 | 1/2 | Shared region, iOS 18.5. One starting visit failed the freshness check. |
| L02, L06 | 0/4 | Shared region, iOS 17, all markers fresh. Even the five original groups agreed between the two starts in each pair. |

Only two pairs survived the combined checks for iOS 17–18, shared region and four fresh markers. Both were on iOS 17. **There was no clean shared-region iOS 18 normal pair.** This small breakdown was chosen after inspection. It cannot establish an iOS effect. The separate private-start panel used new allocations selected for difficulty. Its four iOS 17–18 returns yielded two correct selections, both on P03. The iOS 16 pair P01 tied on both.

### What an improved score can and cannot recover

* **Identical enrollments.** L02, L03 and L06 had identical starts on all five groups. One other pair had a skipped drawing. Among seven fully observed normal-start pairs, three had this problem. Comparing the four non-drawing groups gives three of eight normal-start pairs and two of three private-start pairs. Splitting an already equal group into its original, equally normalized parts adds no separation between those two starts.
* **Identical comparison outcomes.** For a given query, two distinct starts can also disagree with it in exactly the same places. With four groups, seven of 16 normal returns and four of six private returns gave identical comparison patterns. A rule using only those flags and abstaining on ties could select correctly at most 9/16 and 2/6. Both limits come from these selected pairs. They do not describe a representative population.
* **Lone candidates.** For normal starts, all four groups matched on 8/16 own-phone checks and 3/16 other-phone checks. Only display differed in another 8/16 own and 7/16 other checks. Every four-group pattern seen on a genuine return also occurred with a wrong phone. A single remaining candidate can still be wrong.
* **Network confounding.** All 22 same-phone returns kept the observed address. Every paired cross-model address differed. An address-only check would appear perfect in this setup, then lose its basis on a true address change. Keep network information solely for verifying the test conditions.

**What does that leave for better display comparisons?** Of the seven normal returns that the tie-breaker missed, six came from L02, L03 and L06. On those pairs even a perfect model of the existing components still sees two equal starts. Only the missed L04 return could potentially benefit. With the same inputs, one enrollment per phone and abstention on identical starts, the optimistic ceiling is therefore **10/16**, one above 9/16. After excluding L04 the tie-breaker already reached the **8/14** ceiling. These ceilings ignore the cost of false links and do not imply a safe operating point. On the private panel, the four misses came from P01 and P02, where the enrolled displays were equal. Splitting display alone cannot recover those four either.

## Check the contribution of each reading

I applied the measurement-removal idea in [#04, sections 3.5–3.6](https://research.mozilla.org/files/2026/11/large-Scale_measurement_and_real-world_mitigation_of_web_browser_fingerprinting_in_the_wild_extended_version.pdf#page=6) to independently labeled comparisons. The paper studied Firefox populations. The counts below come from our Safari visits.

| Exact rule | Unique correct, normal start | Other phone alone, normal start | Unique correct, private start | Other phone alone, private start |
| --- | ---: | ---: | ---: | ---: |
| All five groups | 2/16 | 2/15 | 0/6 | 2/6 |
| Drop drawing | 5/16 | 3/16 | 2/6 | 4/6 |
| Drop drawing and display | 6/16 | 10/16 | 0/6 | 6/6 |
| Drop drawing and region | 3/16 | 5/16 | 2/6 | 4/6 |

No exact subset of three or more groups exceeded 6/16 or 2/6. The best normal-start subset produced no unique private-start selections. These are sensitivity checks on reused data. The one-phone challenge is deliberately hard and cannot estimate the false-link rate on genuinely new visitors.

On iOS 17–18, drawing matched the same phone in **0/11** available normal-start checks and **0/4** private-start checks. On iOS 16 it matched the same phone in 4/4 and 2/2 checks, and also matched the other phone just as often. [WebKit explains canvas changes and reduced screen information](https://webkit.org/blog/15697/private-browsing-2-0/). Leave drawing out of the main comparison. Keep a display mismatch separate from evidence of a different phone. The [earlier V3 checks](../study/v3-safari/results.md) traced certain display changes to dimensions while color depth repeated. Neither result proves that color depth can distinguish similar phones.

## Which research should guide the next step?

| Reading | How to use it here |
| --- | --- |
| [#04, Mozilla and UC San Diego](https://research.mozilla.org/files/2026/11/large-Scale_measurement_and_real-world_mitigation_of_web_browser_fingerprinting_in_the_wild_extended_version.pdf#page=6) and [#35, statistical linkage](https://www.gov.uk/government/publications/joined-up-data-in-government-the-future-of-data-linking-methods/quality-assessment-in-data-linkage) | First measure how often a group separates phones the rest confuse. Compare agreement on genuine and unrelated pairs. Fit the approved interpretable model on separate representative data only. Avoid counting correlated readings twice. |
| [#02, Predictive-FP, Table 5](https://www.cs.uic.edu/~polakis/papers/lin_imc26.pdf#page=9) | The reported 94.37% measures consistency. About 6.45 million returners had 1.23 million distinct consistent values. Save this line of research for verified 1-, 7- and 30-day drift, after demonstrating separation at enrollment. |
| [#03, LearnedFP, Tables 3–4 and Appendix D](https://www.xlin.online/papers/learnedfp-ccs26.pdf#page=10) | Safari Private ranked first correctly for five lab instances in a 653-entry gallery. The entire lab inventory listed two iPhones. The separate 1,022-device experiment reached 58.3% correct links in its best configuration. Neither experiment qualifies our two thresholds or measures our four return conditions. |
| [#36, WebKit for Safari 26](https://webkit.org/blog/17333/webkit-features-in-safari-26-0/) | Safari limits access by known fingerprinting scripts and the iOS user agent no longer reports the current OS version. Test default protections on unmanaged devices. BrowserStack inventory versions are evaluation labels only. |
| [#19, FingerprintJS iOS issue](https://github.com/fingerprintjs/fingerprintjs/issues/1130) and [#01, commercial fingerprinting study](https://www.sysnet.ucsd.edu/~voelker/pubs/server-fp-www26.pdf) | The open-source maintainers describe the stability cost of separating similar iPhones. The commercial study used desktop experiments and server context. Neither provides a measured success rate on same-model iPhones after a verified network switch. |

## Next experiment I would fund

**A separate 12-phone challenge with 28 visits.** This is a proposed rejection test. It cannot certify accuracy or replace the [balanced field study](field-protocol.md). Use controlled equipment or informed volunteers. Keep independent labels and verify physical continuity. The current single-visit compatibility records cannot reconstruct a full search pool.

1. Make four groups of three physically distinct phones. Match model, OS release, language, time zone and initial Wi-Fi within each group. Aim for two comparable groups on iOS 18 and two on unmanaged iOS 26. Assign one group per release to each starting mode. Confirm private browsing is available before scheduling.
2. Enroll two phones per group and reserve the third as genuinely unseen. Freeze one eight-phone challenge pool before any query. Check which enrollments are identical on the permitted evidence. For equal representation and mandatory abstention on identical enrollments, a duplicate share of 10% or more within a return condition rules out a result above 90% for that condition on this pool.
3. For each enrolled phone, make two fresh private returns, one on Wi-Fi and one on cellular. Reverse the order across the two phones. Confirm actual public address equality or change separately at the edge. Use the [timing and teardown sheet](../../output/safari-ip-check.html). Give each unseen phone one private visit on the shared Wi-Fi. The schedule totals eight enrollments, 16 returns and four unseen queries.
4. Compare all eight candidates for each query. Keep the exact baseline frozen. Evaluate a weighted rule only if it was fitted elsewhere and locked before testing. Count correct, wrong and unknown results separately. Report every link on an unseen phone. Do not substitute a friendly pair for a failure. Keep the address, enrollment order, starting mode, device labels, marker and ticket outside the score.

The first funding decision is whether any apparent improvement persists on matched phones **without increasing wrong links**. If equal starts dominate, stop tuning those inputs. A higher-risk action can request explicit verification. Record that separately from the pre-login outcome, consistent with [#40, NIST SP 800-63B-4 §2](https://pages.nist.gov/800-63-4/sp800-63b.html). The required standard remains over 90% correct in each return condition and under 0.1% linked to anyone for never-enrolled browsers.

### Audit trail

The [normal](../study/safari-lookalikes/comparisons.csv) and [private](../study/safari-lookalikes/private-starts/comparisons.csv) files use the [documented visit labels](../study/safari-lookalikes/data.md). For the [subset table](2026-12-28-safari-subsets.csv), enumerate every combination of three, four or five groups. Compare each return with its own start and the other start using the [existing comparison function](../../ops/safari_lookalikes.py). A missing required reading leaves that two-candidate choice incomplete. The single-other check uses available comparisons only. Each pair supplies two related directions. One direction uses a later reference and is valid only for this retrospective comparison. The visits were seconds apart, with no controlled IP changes.
