# Fieldbook V5 evidence review

28 December 2026 · [Technical audit](2026-12-28-fieldbook-v5-audit.md) · [Design for review](../superpowers/specs/2026-12-28-fieldbook-v5-design.md)

**Feasibility remains open.** The recorded observations expose two separate obstacles. Some phones change readings between ordinary and private browsing. Other phones share readings that repeat perfectly. Neither the historical work nor the external papers demonstrate both targets on the intended population. Recognition and live experiments should remain off.

## What I independently reproduced

I recomputed the following results from the retained categorical CSV files using a separate standard-library calculation without importing the project reducers. I then replayed the existing renderers and compared outputs. This is an independent check of the arithmetic on the same artifacts. No physical inventory, independent signer or raw receipts survive in those public artifacts. I did not re-run an experiment on people or devices.

**Definitions.** A four-group repeat requires environment, display, hardware and region to equal that booking's start. Five also requires the optional drawing. Neither comparison permits missing evidence to count as agreement. A return with insufficient readings stays in the observed denominator. A blocked visit with no observation remains in planned coverage. Each second return shares its start with the first.

| Supervised evidence | Visits or attempts | First-return four / five | Repeat four / five | Observed edge changes |
| --- | --- | --- | --- | --- |
| [Early device checks](../study/device-checks.csv) | 12 timed transitions, 1 incomplete | 8/12 and 6/12 across transitions | Separate repeat controls | 2/12 |
| [V1 cloud pilot](../study/cloud-pilot/visits.csv) | 140 accepted, 40 sequences and 20 standalone visits | 29/40 and 21/40 | 31/40 and 23/40 | 8/80 in 7 Windows bookings |
| [V2 mobile](../study/v2-mobile/visits.csv) | 24 accepted in 8 bookings | 7/8 and 6/8 | 7/8 and 6/8 | 0/16 |
| [V3 Safari planned](../study/v3-safari/visits.csv) | 13/18 accepted, 4 of 6 first returns observed | 3/4 and 2/4 | 3/4 and 2/4 | 0/8 |
| [V3 Safari additional](../study/v3-safari/exploratory/visits.csv) | 6 accepted in 2 bookings | 1/2 and 0/2 | 1/2 and 0/2 | 0/4 |
| [V4 Safari planned](../study/v4-safari/visits.csv) | 6/12 accepted, 2 of 4 first returns observed | 1/2, drawing skipped | 1/2, drawing skipped | 0/4 |
| V4 Safari additional, same file | 6/6 accepted, 2 additional bookings | 1/2, drawing skipped | 1/2, drawing skipped | 0/4 |

**Do not rank the versions by these fractions.** V1 spans five groups. V2 deliberately revisits four mobile configurations. V3 and V4 selected Safari versions with different coverage. Optional instrumentation and incomplete launches differ. No row tests a frozen population gallery. A 0 numerator for changed addresses means no exposure to that condition. The corresponding recognition outcome is missing.

### V1 and V2

I joined the V1 visit rows by case and step to the [schedule](../study/cloud-pilot/schedule.csv), [actual sessions](../study/cloud-pilot/sessions.csv) and [setup exceptions](../study/cloud-pilot/setups.csv). I counted repeated fields directly from the comparison flags. Across the 140 submissions 138 supplied all five readings. Three iOS 26 slots used earlier releases instead. One start showed the existing marker. The 60 allocations spanned 54 configurations. One configuration does not specify a unique physical unit.

| V1 browser group | Normal start, first private return, four / five equal | Private start, first fresh private return, four / five equal |
| --- | --- | --- |
| iOS Safari | 1/4 · 0/4 | 4/4 · 1/4 |
| Android Chrome | 4/4 · 4/4 | 4/4 · 4/4 |
| Windows Chrome | 4/4 · 4/4 | 3/4 · 3/4 |
| macOS Safari | 0/4 · 0/4 | 4/4 · 0/4 |
| Desktop Firefox | 2/4 · 2/4 | 3/4 · 3/4 |
| All bookings | 11/20 · 10/20 | 18/20 · 11/20 |

The two incomplete first returns occurred in Windows bookings. With both optimistically restored to agreement, the four-group count could reach 31/40. Scanning all 16 fixed subsets of three to five existing readings, the best minimum across the two starting modes was 18/20. That is exactly 90%, still short of the strict target even for repeatability in this sample. This retrospective scan does not validate a model. In an earlier [Android model check](../study/device-model-checks.csv) every available cross-model comparison between a Galaxy S24 and S26 agreed on all five readings.

| V1 plan versus edge | Actual same | Actual different |
| --- | ---: | ---: |
| Planned same | 38 | 2 |
| Planned different | 34 | 6 |

Of the 80 return visits, 35 normal-start same-address visits produced 17 four-group repeats, 5 changed produced 5. For private starts the corresponding counts were 35/37 and 3/3. All address changes were spontaneous, with the operator tag unchanged. No controlled switch can be inferred. The first and second visits were 314–451 and 351–502 seconds after the same start, respectively. Their median offsets were 317 and 361.5 seconds. Counting 80 independent devices here would be incorrect.

The [V2 changes](../study/v2.md) allow individual readings to finish within a shared deadline. All 120 group slots were available in the mobile logs. One start had an existing marker. The four-group first-return split was 3/4 normal and 4/4 private, with 3/4 per arm including drawing. This sample has no comparable randomized control or changed-address visits from which to estimate a V2 effect.

### V3, V4 and the two-candidate Safari checks

In V3's four completed planned sequences, resolution changed on two of eight returns and depth repeated on all eight. The additional two sequences had two resolution differences in four returns and four matching depths. A consistently reported depth could be common to every phone. [Managed restrictions](../study/v3-safari/availability.csv) left one planned normal enrollment without returns and another sequence with no start. In V4 the iPhone 16 and additional 16 Pro were both on iOS 18.6. Both normal starts had two display changes. Both private starts had two four-group repeats. Both planned iOS 26 bookings were blocked. These data contain **zero** verified controlled address switches.

For the uncommitted [normal-start](../study/safari-lookalikes/comparisons.csv) and [private-start](../study/safari-lookalikes/private-starts/comparisons.csv) panels, I indexed every comparison by pair and unordered visit endpoints. Each pair supplied a complete set of six edges. I evaluated both directions against the two assigned starts and counted the different outcomes. I then enumerated each 3-, 4- and 5-group subset. All 32 rows matched the [saved analysis](2026-12-28-safari-subsets.csv), including incomplete comparisons and the other-start-only denominators.

| Four required groups | Normal → private | Private → fresh private |
| --- | ---: | ---: |
| Two-model panels | 8 | 3 |
| Returns, two related directions per panel | 16 | 6 |
| Own start repeated | 8 | 6 |
| Own start alone matched | 5 | 2 |
| Other start alone matched while own start was present | 0 | 0 |
| Both starts matched, hence ambiguous | 3 | 4 |
| Neither start matched | 8 | 0 |
| Unknown under the abstaining rule | 11 | 4 |
| Pairs with identical starts on these groups | 3/8 | 2/3 |
| Would link if only the other reference remained | 3/16 | 4/6 |

The 44 visits came from 22 supervised allocations. All 22 within-allocation comparisons used the same observed address. Normal-start returns took 38–78 seconds and private-start returns 45–53 seconds. One normal start had a prior marker. These are deliberately difficult, short, retrospective comparisons. They are outside the timing window and half use a reference from the future. The one-other-reference experiment removes the correct candidate on purpose. Neither it nor the zero observed wrong-only links estimates the population false-link rate.

In the exploratory secondary-display comparison, normal unique correct results increased from 5 to 9 of 16, alongside other-only links increasing from 3 to 10 of 16. The [original analysis](../study/safari-lookalikes/results.md) traced the gain to region differences. On the private panel the count stayed at 2/6 and other-only links rose from 4 to 6. This is evidence against adopting that change on these data.

### Synthetic results and missing field data

* The offline V1 rehearsal has 40 reference positions and 20 unseen slots, with fabricated departures from the protocol. Its four-group control returned 70 correct, 0 wrong and 7 unknown among 77 eligible returns, with 1 link among 18 eligible unseen queries.
* The V2 and V3 fabricated main comparisons each give the four-group control 5 correct, 1 wrong, 12 unknown among 18 eligible returns and 2 links among 5 unseen queries. Their other policies and stress fixtures illustrate trade-offs. Results can be reproduced with `python3 -m study.comparison --summary` and `python3 -m study.v3 --summary`.
* The V4 rehearsal has four singleton starts among eight. By N-S, N-C, P-S and P-C its correct/wrong/unknown tuples are (1,0,3), (0,0,4), (2,0,2), (2,1,1). It links one of four unseen queries. `./start-study --v4` reproduces the example. None of these observations was made on the Safari release bookings.
* All **80** entries in [the field grid](study-grid.csv) remain unmeasured. Neither the [12-phone schedule](../study/v4-schedule.csv) nor the [balanced 60-slot roster](pilot-roster.csv) is a completed field study. No verified blind result exists at any of the four sizes, four time gaps or five conditions.

## A larger population can make an apparently unique answer unsafe

I independently recomputed the existing [18-row collision table](collision-counts.csv) from the [public Mozilla Phase 3 release](https://fingerprinting.study/download.html). I verified the [specified 64 MiB prefix](reproduction.md) using SHA-256 `d617bda85808b839714bd80d8c5f62869e81c79567b066338564a70309e185a2`. I read the first million complete records, retained only the population code and modeled comparison value in memory, and removed the temporary archive. No external individual was identified, no Fieldbook record was joined and no raw data entered the project.

For a separate SQL calculation I assigned a row number in source order within each population. For each complete block of twice the gallery size I counted each value in the gallery half and held-out half. A value occurring exactly once in the gallery contributes one singleton enrollment. Its held-out count contributes that many singleton hits. For a value occurring multiple times the held-out count contributes only to any-hit. I summed block counts and independently recomputed the percentages. All integers and percentages matched across the four sizes and available populations.

| Gallery | Complete blocks | Distinct values / starts | Singleton starts / starts | Held-out singleton hit | Held-out any hit |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 5,000 | 99.9486% | 99.8974% | 0.1138% | 0.1152% |
| 1,000 | 500 | 99.4970% | 99.0200% | 0.8962% | 0.9732% |
| 10,000 | 50 | 96.4864% | 94.0102% | 3.6448% | 5.9694% |
| 100,000 | 5 | 87.6478% | 82.5528% | 6.0688% | 17.4418% |

Each pooled row uses 500,000 enrollments and 500,000 held-out rows. The 100-entry median block had zero singleton hits even though 569 held-out rows hit a singleton across all blocks. The five largest blocks ranged from 5.843% to 6.229% on that metric. The same records recur across sizes. The prefix contained 485,092 Windows, 358,680 Android, 82,439 Darwin and 73,789 Linux records, all from the Firefox study.

These are modeled **row collisions**. There is no independent proof of physical newness, private mode, return timing or network changes. They are neither a Fieldbook false-link estimate nor a measurement of the commercial service. Their value here is to demonstrate why a large fraction of unique enrollments and a low unseen-link rate must be measured independently.

## What the literature supports

I reviewed the supplied 40-entry reading list, the [original evidence](2026-12-27-evidence.md), [upgrade review](2026-12-28-upgrade-priorities.md), [network review](2026-12-28-safari-network-check.md) and [Safari panel review](2026-12-28-safari-separation.md). I checked the following decisive claims against the primary sources. A public discussion can motivate a test case. Neither a forum anecdote nor a vendor identifier provides independent truth.

| Primary source checked | Finding and implication for Fieldbook |
| --- | --- |
| [Lin et al., IMC 2026, Table 5 and the definitions above it](https://www.cs.uic.edu/~polakis/papers/lin_imc26.pdf#page=9) | Bank-A recorded 6,453,649 consistent values for returning accounts out of 6,838,475 at six months, or 94.37% consistency. Those values included 1,229,837 distinct identifiers. The paper's distinct count is different from the number of singleton enrollments. This cannot validate 94.37% correct open-set recognition. Our six private Safari repeats but only two unique correct outcomes illustrate the distinction. |
| [Lin, CCS 2026, sections 5.5–5.6, Tables 3, 4 and 6](https://www.xlin.online/papers/learnedfp-ccs26.pdf#page=8) | The top-ranked Safari Private result covered five lab instances per configuration in a 653-entry ranking experiment. The 13-device lab inventory lists two iPhones. A different 1,022-entry evaluation used 305 returning devices. Table 3's best correct-link mean was 58.3% with a reported 0.31% false-link measure. A separate deterministic baseline had 9.95% of 593 cold-start devices collide with an enrollment. Different galleries, denominators and decision rules explain the apparent contradiction. The paper does not certify a 1-in-1,000 unseen-browser limit for Fieldbook. |
| [Luo et al., The Web Conference 2026, Table 3](https://www.sysnet.ucsd.edu/~voelker/pubs/server-fp-www26.pdf#page=6) | In 13 of 26 single-attribute interventions a client result changed and the server identifier persisted. The attribute experiment used Chrome and Edge on macOS and Windows. Controlled persistence does not quantify wrong or unseen links in a blinded iPhone pool. The trial service remains outside this study. |
| [Ritter et al., CCS 2026, sections 2–3](https://research.mozilla.org/files/2026/11/large-Scale_measurement_and_real-world_mitigation_of_web_browser_fingerprinting_in_the_wild_extended_version.pdf#page=5) | The authors measured nearly 25 million Firefox clients and demonstrated population-size and platform effects on uniqueness. Their simulations use modeled surfaces. The independent recount above reinforces the need to fix a gallery and report results at each size. |
| [Berke et al., PoPETs 2026](https://petsymposium.org/popets/2026/popets-2026-0102.pdf#page=2) | Normalized entropy is sensitive to sample size. V5 should show singleton share, complete-pair collision probability, tie rate and coverage with their denominators. A single entropy number cannot rank unequal studies. |
| [Şamlıoğlu et al., IEEE Access 2025, institutional data](https://research.sabanciuniv.edu/id/eprint/52205/1/ThresholdFP.pdf#page=8) | The institutional comparison excluded 35,578 mobile observations. Account identifiers were available, browser identifiers were absent. Neither its duration nor precision estimates establish private iPhone performance. |
| [Rethinking Fingerprinting, PoPETs 2025](https://www.petsymposium.org/popets/2025/popets-2025-0158.php) | This longitudinal study concerns browsing behavior across sessions. Its combined F1 statistic answers a different question. Behavioral histories are outside Fieldbook's consent, privacy and feature budget. |
| [UK government, quality assessment in data linkage](https://www.gov.uk/government/publications/joined-up-data-in-government-the-future-of-data-linking-methods/quality-assessment-in-data-linkage) and [NIST one-to-many evaluation definitions](https://pages.nist.gov/frvt/html/frvt1N.html) | Evaluate missed and erroneous links separately. A non-enrolled query that returns any prior reference counts once, irrespective of pool size. NIST's example is from another domain. Only the evaluation distinction transfers. |

### Browser and infrastructure controls

* [WebKit's private browsing explanation](https://webkit.org/blog/15697/private-browsing-2-0/) documents readback noise and reduced screen metrics. [Safari 26 release notes](https://webkit.org/blog/17333/webkit-features-in-safari-26-0/) describe protections for known scripts and a frozen iOS version in the user agent. The recorded display and drawing differences are compatible with these protections, but the flags cannot isolate their cause. Leave safeguards enabled and have the witness verify OS and mode outside the page.
* [Apple's device management reference](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web) documents an iOS 26 restriction on private browsing. [Locked private windows can remain open](https://support.apple.com/en-us/105028). Record managed unavailability. Verify closure instead of counting a lock or mode switch as a new session.
* [Chrome desktop](https://support.google.com/chrome/answer/95464?hl=en) and [Chrome Android](https://support.google.com/chrome/answer/95464?hl=en&co=GENIE.Platform%3DAndroid) share an Incognito session until its windows or tabs close. [Mozilla's session guidance](https://support.mozilla.org/en-US/kb/private-browsing-use-firefox-without-history) similarly describes the last private window. [Firefox protection settings](https://support.mozilla.org/en-US/kb/firefox-protection-against-fingerprinting) vary with the protection mode. Keep defaults, document deviations and verify teardown externally.
* [Apple Private Relay](https://developer.apple.com/icloud/prepare-your-network-for-icloud-private-relay/) can share a relay address across users. [BrowserStack Live IP location](https://www.browserstack.com/docs/live/device-settings/change-location) restarts the device and simulates location. [Live SIM devices](https://www.browserstack.com/docs/live/device-settings/sim) lack mobile-data access. A simulated switch cannot verify continuous Wi-Fi to cellular movement. Report witnessed transport and edge-address relation separately, including unexpected differences.
* [Cloudflare D1 recovery](https://developers.cloudflare.com/d1/reference/time-travel/) documents seven days on Free and thirty on Paid. Verify the applicable deployment before any future consent. Removing active rows alone cannot prove physical erasure of historical copies. Keep privacy reviews and the restore procedure separate from a successful SQL deletion.
* [W3C fingerprinting guidance](https://www.w3.org/TR/fingerprinting-guidance/) supports limiting exposure. [NIST SP 800-63B-4 `2](https://pages.nist.gov/800-63-4/sp800-63b.html) distinguishes a fraud signal from an authentication factor. The study should add no new identifying signals, attempt no protection bypass and make no account decisions.

## Statistical feasibility and uncertainty

The estimand is the chance of returning the correct prior browser for each of N-S, N-C, P-S and P-C. N and P denote normal and private starts. S and C denote unchanged and changed edge addresses under the corresponding witnessed transport. U is a separately verified first visit with no enrollment anywhere in the study. All queries search the full fixed pool. The harm on U is any link. A wrong return is a separate harm. An unknown return is a miss. Deliberate rejection on U is desirable. Missing execution cannot establish safe rejection.

For a prespecified, independent sample with a common rate, use one-sided Clopper–Pearson limits, by inversion of the [exact binomial tail](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm). For an overall 95% simultaneous statement using `m` prespecified bounds, allocate `a = 0.05 / m` by [Bonferroni](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm). This protects the family even if the conditions overlap. It does not make dependent trials within a condition independent.

Count return errors as wrong plus unknown. With zero errors in `n` independent trials the upper error limit is `1 − a^(1/n)` and the lower success limit is `a^(1/n)`. With errors, invert the lower tail at the observed count. Compare without rounding. No observations means no estimate. A 90% estimate or a 0.1% error estimate exactly at the boundary fails the strict point target.

| Example of scope fixed before evaluation | Bounds | Perfect returns needed per applicable cell | Zero-link unseen queries needed per applicable cell | Correct needed out of 500 per return cell |
| --- | ---: | ---: | ---: | ---: |
| One endpoint only | 1 | 29 | 2,995 | 462 |
| Original pooled four return endpoints and U | 5 | 44 | 4,603 | 466 |
| Those five plus a wrong-return bound per return condition | 9 | 50 | 5,191 | 467 |
| Five endpoints across four times at one size | 20 | 57 | 5,989 | 469 |
| Five endpoints separately in five browser groups | 25 | 59 | 6,212 | 469 |
| Original 4 sizes × 4 times × 5 endpoints | 80 | 71 | 7,375 | 471 |
| The same grid separately in 5 browser groups | 400 | 86 | 8,983 | 474 |

The table shows best-case floors for the original two targets only. It excludes balancing, attrition, multiple candidate methods and the sample needed for a separate wrong-return limit. A decision about that limit changes both the number of bounds and required return sample. A simultaneous claim covering pooled and subgroup outcomes needs to include both sets. Independent replication is a separate requirement. Confidence limits alone cannot verify the provenance of a label.

**Sanity checks.** I recalculated the cutoffs with the binomial sum from zero through the observed error count and checked the adjacent failing integer. At the five-bound level one unseen link needs at least 6,636 eligible queries, two need 8,403. With 15,000 eligible unseen queries, six links clear the numerical bound and seven fail it. With perfect outcomes, a 4-query cell has a single-endpoint lower correct bound of 47.29% or upper false-link bound of 52.71%. For 20 queries those are 86.09% and 13.91%. At the original five-bound level these become 31.62% and 68.38% for four queries, 79.43% and 20.57% for twenty. These are design illustrations. No observed confidence claim is justified for the deliberately matched trios.

**Power matters.** At a hypothetical 0.02% unseen-link rate, 4,605 balanced independent unseen queries have only a 39.81% chance of yielding the zero links needed at this level. At 15,000, the chance of at most six is 96.65%. For a return cell of 500, the chance of obtaining at least 466 correct is 18.33%, 80.39% or 96.97% at hypothetical true recognition of 92%, 94% or 95% respectively. These are per-endpoint planning scenarios. No joint power assumption follows. A pooled 100-browser gallery with balanced arms supplies at most 50 independent enrolled units per case. Repeating those phones cannot manufacture a sample of 500.

**Fixed quotas and heterogeneity.** Independent trials with unequal risks follow a Poisson-binomial law. The original [design](../superpowers/specs/2026-12-27-browser-recognition-design.md) adds the conservative lower-tail condition in [Tang and Tang, theorem 2.1](https://arxiv.org/pdf/1908.10024#page=2). At a boundary error rate `p0`, use the binomial comparison only if `errors ≤ n × p0 − 1`. For a confidence upper limit on mean error with heterogeneous independent risks, a conservative envelope is the larger of the usual binomial upper limit and `(errors + 1) / n`, capped at one. Any true mean above that envelope is in the theorem's lower-tail region. Label the method. Never apply these guarantees to arbitrary clustering. Keep one independent device or household per cell, conditional on the chosen gallery, or provide descriptive counts only. Disclose coverage by OS, recruitment source and dependence across times, networks and nested galleries.

**Recommendation.** Authorize offline reliability work after design review. A later, separate collection decision should depend on verified consent, erasure, physical continuity and the ability to witness the intended network conditions. The challenge can rule out the frozen rule on a specific panel. The pilot can check procedures and expose platform failures. Neither can support an operational identity decision. Any broad claim would need disjoint, independently verified confirmation samples, a prespecified harm threshold and a practical budget. If those cannot be obtained, the scientifically sound outcome is to keep recognition off.
