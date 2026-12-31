# Safari agreement on similar iPhones

28 December 2026 · [Interactive results](../../../output/safari-lookalikes.html) · [Original plan](protocol.md) · [Schedule](schedule.csv) · [Visit flags](visits.csv) · [Comparison flags](comparisons.csv)

**The three most stable groups repeated on all 16 private returns and uniquely selected the correct phone six times.** The remaining ten visits agreed with both candidates. All six unique results came from pairs with different region readings. Region combines browser languages and time zone. The stored flags cannot tell which part differed.

## Normal start to private return

Eight pairs, 16 uninterrupted real-iPhone allocations in BrowserStack Live through Orca and 32 accepted visits. Each allocation contributed one normal start and one fresh private return after 38–78 seconds. The comparison for each return included **two** candidates, its own normal start and the other model’s normal start. The two directions within each pair share both candidates. We ran this analysis offline. No live identification decision was made.

| Exact agreement required | Own only | Both | Other only | Neither | Incomplete | Own agreement in isolation | Other phone alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All five groups | 2 | 2 | 0 | 10 | 2 | 4/15 | 2/15 |
| Four without drawing | 5 | 3 | 0 | 8 | 0 | 8/16 | 3/16 |
| Environment, hardware, region | 6 | 10 | 0 | 0 | 0 | 16/16 | 10/16 |

Only **own only** is a unique correct result. Both, neither and incomplete would require an unknown answer. The two rightmost columns count each comparison separately using its available readings. The last column removes the correct phone and checks whether an unfamiliar query would agree with the only phone left. A rule that accepted that agreement would falsely link the two. These selected comparisons cannot estimate a population false-link rate. Zero wrong-only outcomes with both candidates present does not establish safety on unseen phones.

### Why changing weights cannot solve this panel

For a given private visit, write down which groups agree with candidate A and which agree with candidate B. If the lists are identical, any score based only on those agreement flags assigns the same score to both. This includes visits that differ from **both** starts in the same way. We checked this after inspecting the data.

Of the 14 returns with both five-group comparisons complete, **7 had identical patterns**. In four more, only region separated the candidates. In the remaining three, only display separated them. Environment and hardware agreed on every same-phone and cross-model comparison. Drawing agreed with the original phone in 4 of 15 available checks and with the other phone in 4 of 15. It never distinguished the correct candidate on the 14 fully observed queries.

Without drawing, all 16 returned complete comparisons. Seven still had identical patterns. A rule using only these four agreement flags that abstains on equal scores could uniquely choose correctly **at most 9/16** times here, even if it got every separable case right. Restricting to shared regions leaves at most **3/10**. These are ceilings for this particular panel and representation. They cannot be projected to the launch population.

| Example | Within the pair | Consequence |
| --- | --- | --- |
| L03 · iPhone 13 and 14 · iOS 16.3 and 16.4 | All five groups agreed across all four visits. | Even perfect stability left both candidates tied. |
| L06 · iPhone 15 Plus and 15 Pro Max · both iOS 17.1 | The two normal starts agreed on all five. Each private return differed on display and drawing against **both** starts. | Dropping drawing and display turned two misses into two ties. |
| L08 · iPhone 14 Plus and 14 Pro Max · both iOS 16.0 | Only display differed between the models. It repeated within both phones. | Dropping display lost two unique correct comparisons. |

### Coverage and sensitivity

* **Same region** applied to five pairs. The three-group rule tied on all 10 returns. Four groups selected only the correct phone on 3/10. The other three pairs had different regions, accounting for all six three-group successes.
* **Same reported iOS version** applied to L04, L06 and L08. Of these six queries, five groups uniquely selected the correct phone twice, four groups three times and three groups never. BrowserStack’s catalog groups phones by major version. The [actual versions](visits.csv) sometimes differ within that listing.
* **Incomplete drawing** affected the first normal visit of L01. Its four other readings were available. Both five-group candidate comparisons involving that start remain incomplete. We did not repeat the visit to replace it.
* **Marker exception** affected the normal start on the L04 iPhone 16e. The prior marker was present. All 16 private returns were fresh. Excluding the whole L04 pair leaves 14 queries with 2, 4 and 6 unique correct results using five, four and three groups respectively. Restricting further to shared regions leaves eight queries, with 2, 2 and 0 unique correct results.
* **Networks** stayed the same within each phone. Every cross-model comparison had a different observed address. Including IP would leak the setup into the answer. All scoring excluded IP, operator, marker, timing, tickets, model and mode. No controlled change on the same phone was measured.

## Private start to fresh private return

[Follow-up procedure](private-starts/protocol.md) · [Private schedule](private-starts/schedule.csv) · [Private visits](private-starts/visits.csv) · [Private comparisons](private-starts/comparisons.csv)

We selected three model pairs after seeing L01–L06. We kept their results separate because that selection deliberately included difficult cases. Six new allocations produced 12 private visits. Each return followed confirmed private-tab teardown in the same allocation after 45–53 seconds. All markers were fresh. All three pairs shared region settings, and each pair had different reported iOS minor versions. The observed public address and operator stayed the same within each allocation. Addresses differed across models.

| Exact agreement required | Own only | Both | Other only | Neither | Incomplete | Own agreement in isolation | Other phone alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All five groups | 0 | 2 | 0 | 4 | 0 | 2/6 | 2/6 |
| Four without drawing | 2 | 4 | 0 | 0 | 0 | 6/6 | 4/6 |
| Environment, hardware, region | 0 | 6 | 0 | 0 | 0 | 6/6 | 6/6 |

* **P01** paired an iPhone 13 on 16.3 with a 14 on 16.5. All five groups agreed across all four visits. Every rule tied.
* **P02** paired a 15 Plus on 17.1 with a 15 Pro Max on 17.3. Drawing differed on all six comparisons. Dropping it changed two misses into two ties.
* **P03** paired a 16 on 18.6 with a 16e on 18.5. Drawing again differed on all six comparisons. Display repeated within each allocation and differed between the two phones. Keeping display and dropping drawing gave the only two unique correct results.

All six returns repeated the four non-drawing groups. Four also agreed with the other model. Any rule relying only on these four agreement flags and abstaining on ties is limited to **2/6** unique correct results here. Even the five-group comparison showed the same agreement pattern for both candidates on four returns. A different weighting cannot separate those four.

## Would using display only to break ties help?

We tried this after inspecting the results. Both rules exclude drawing and require environment, hardware and region to agree. The baseline also requires display to agree. The alternative accepts a sole qualifying start and consults display only when two starts qualify. If it still cannot choose, it returns unknown. We repeated the comparison with the correct start removed, so any selection in that check would be a false link.

| Test | Correct with display required | Correct with display as tie-breaker | Wrong with only the other start and display required | Wrong with only the other start and display as tie-breaker |
| --- | ---: | ---: | ---: | ---: |
| Normal → private | 5/16 | 9/16 | 3/16 | 10/16 |
| Normal → private, shared region only | 3/10 | 3/10 | 3/10 | 10/10 |
| Normal → private, all markers fresh | 4/14 | 8/14 | 3/14 | 8/14 |
| Private → fresh private | 2/6 | 2/6 | 4/6 | 6/6 |

**Keep this alternative offline.** All four gains came from L05 and L07, where region separated the two phones and display changed on both. There was no gain within a shared region or on the private-start panel. A query with just one qualifying phone never needs a tie-breaker. That explains the jump in false links when we removed the correct start. The one-reference challenge deliberately selects similar models. Its counts cannot estimate a population rate.

## What to change in the next evaluation

1. Keep the exact baselines for comparison. In the [earlier V3 checks](../v3-safari/results.md), reported dimensions changed from normal to private on the iPhone 15 and 16. Color depth repeated. The split readings were scoped to one booking, so these model pairs cannot show whether either part helps distinguish phones. Check both repeatability and separation in an independent study. Keep drawing optional and outside the main decision until it adds separation in held-out data.
2. Return **unknown** when the leading candidates have the same evidence. Test independent, never-enrolled phones against the entire pool. An unfamiliar phone can agree even with a single candidate. A unique candidate alone cannot justify a fraud action. For consequential decisions, use explicit verification and report it separately from pre-login recognition.
3. Recruit consenting, physically distinct phones with identical model, iOS, language and time zone. Include iOS 26 on unmanaged phones. Use independently held labels and the [field protocol](../../research/field-protocol.md). Test both starting modes and [controlled Wi-Fi/cellular changes](../../../output/safari-ip-check.html). Keep browser safeguards enabled.
4. Keep recognition off until a blinded evaluation clears both gates at the requested pool sizes and time gaps. Count unknowns as misses for returning phones. Count any link on a never-enrolled query as a false link. Short comparisons on deliberately selected models cannot qualify a 90% correct or 0.1% false-link claim.

## Run record

The two schedules account for 44 accepted visits across 22 real-device allocations, 66 pairwise comparisons and 219 of 220 possible group readings. One drawing was skipped. The freshness check passed on 43 visits and found a prior marker on one normal start. New allocations can reuse physical hardware. The count of distinct physical units across allocations is unknown.

All 22 Live sessions ended. We removed all 44 study tickets in batches scoped to their pairs. The final check found zero active tickets, redemptions, evidence, quality, consents, address tags and operator tags. Active deletion leaves the provider’s recovery history subject to its retention settings. The deployed V3 app was unchanged.

[Reproduce the analysis](data.md) from the saved comparison flags without an account or network connection.
