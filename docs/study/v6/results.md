# Fieldbook V6 · Android results and replication

1 January 2027 UTC · BrowserStack Live · Chrome · [Visit counts](android-coverage.csv) · [Exact searches](android-searches.csv) · [Fixed schedule](android.csv) · [Decision rules](README.md#what-counts-as-progress)

**The replication is inconclusive. Keep recognition offline.** Adding the reported Android major resolved seven ties correctly in the first study and four in the replication. Neither study lost a correct match. The replication missed one private return, leaving 47 of the required 48 visits. The available results cannot satisfy the original rule.

The strongest caution comes from removing the genuine start. In the first study the enhanced rule still linked **2 of 15** returns to the wrong start. In the replication it made no such link in 14 eligible searches. Those outcomes come from separate runs on selected configurations. Neither estimates the error rate for previously unseen browsers.

## Four separate runs

| Run | Bookings cleared | Eligible visits / planned | Complete start, reload and return sequences | Decision |
| --- | ---: | ---: | ---: | --- |
| Opening checkpoint | 2/2 | 2/6 | 0/2 | Failed, stopped before booking three |
| Procedure diagnostic | 2/2 | 6/6 | 2/2 | Passed the procedure check only |
| First study | 18/18 | 48/48 | 15/15 | `replicate_feature` |
| Replication | 18/18 | 47/48 | 14/15 | `inconclusive` due to `incomplete_panel` |

The [checkpoint](README.md#first-two-android-bookings) required at least one complete sequence and review of both bookings. Only the two starts were attempted. The two reload choices did not arrive in time and fresh server audits confirmed both private windows had closed. No missing choice counted as a refusal. The best possible coverage at that point was 44/48. The separate diagnostic verified all six deliveries on their first attempts. Both returns fell in the 300–600 second band. Neither preliminary run scored matches or contributed records to a later run.

**How the assisted runs differed from the manual protocol.** Software operated the visible phone controls and checked the displayed receipts. The opening checkpoint used individual choices. The diagnostic and both longer runs used a standing tester choice on each new form, including the optional Android major. This changes the manual operation and fresh human decision requirements. These are supervised observations under the assisted procedure. They cannot qualify the original manual procedure. Neither Safari panel ran.

Each longer run used 15 reference bookings and three private-only probes. Within a reference booking, a normal start preceded a reload of the same tab and a standalone Incognito return. Both runs cleared their own opening six visits, sealed all 15 starts and 45 reference dispositions before the probes, and kept matching blind until closure. No visit was replaced, repeated or borrowed from another run.

**Why one return is missing.** An interruption during private navigation and delayed screen updates left too little time to finish the remaining checks. The cause of the interruption is unknown. A fresh server audit confirmed the 600-second window had closed. The return was never issued, attempted or submitted. Its start and reload remained valid. With 32 of the first 33 positions eligible, the operator recorded the decision to finish the fixed schedule for diagnostics. The missing return remains excluded from scoring and included in the planned count.

## Matching results

C4 requires exact agreement on four pairs of readings. They cover platform and vendor, sorted resolution and depth, touch and processor count, and ordered languages and time zone. C4M also requires the browser-reported Android major on the query and every C4 match before narrowing the candidates by major. Both rules choose only a unique match. An abstention here means a tie or no match. When the genuine start is absent, any choice is wrong.

| Outcome on eligible searches | First study, C4 → C4M | Replication, C4 → C4M |
| --- | ---: | ---: |
| Correct against all 15 starts | 4/15 → 11/15 (26.7% → 73.3%) | 8/14 → 12/14 (57.1% → 85.7%) |
| Wrong against all 15 starts | 0/15 → 0/15 | 0/14 → 0/14 |
| Ties against all 15 starts | 9 → 2 | 4 → 0 |
| No match against all 15 starts | 2 → 2 | 2 → 2 |
| Wrong after removing the genuine start | 9/15 → 2/15 | 4/14 → 0/14 |
| Wrong on private-only probes with no enrollment | 0/3 → 0/3 | 0/3 → 0/3 |
| Correct using only earlier starts | 9/15 → 12/15 | 10/14 → 12/14 |
| Wrong when searching each start against its 14 rivals | 10/15 → 2/15 | 6/15 → 0/15 |

On the same eligible queries, C4M kept every correct choice and introduced **zero new wrong links** in every exact search. Removing each return's own start exposed seven errors that C4M avoided in the first study and four that it avoided in the replication. The two remaining first-study errors selected the same rivals under both rules. Each member of one tied pair selected the other after its genuine start was removed. The start-only control retained those same two directions. Counting both controls together would count the conflict twice.

The [search counts](android-searches.csv) give the full, genuine-removed, withheld, chronological and start-only results separately. Every eligible query had all intended references available and readable. No comparison used a reduced pool, so reduced-pool accuracy is undefined. The chronological pool grew from 1 to 15 starts. The first run had 120/120 readable query–reference comparisons per method. The replication had 109/120 because the missing return had no acceptance time to resolve its intended pool of 11. Different searches reuse the same bookings.

## Which ties did the major resolve?

| Enrollment measure | First study, C4 → C4M | Replication, C4 → C4M |
| --- | ---: | ---: |
| Distinct keys among 15 complete starts | 10 → 14 | 12 → 15 |
| Starts in a tie | 10 → 2 | 6 → 0 |
| Equal unordered pairs | 5/105 → 1/105 | 3/105 → 0/105 |
| Largest class | 2 → 2 | 2 → 1 |
| Correct ceiling with perfect repetition | 5/15 → 13/15 | 9/15 → 15/15 |

The control already separated more starts in the replication. Unique enrollment describes a ceiling under perfect repetition. The real returns also had to retain the same readings.

| Classification of the [ten historical pairs](../android-models-30/results.md#which-phones-tied) | First study | Replication |
| --- | ---: | ---: |
| Incomplete baseline or unavailable major | 0 | 0 |
| Already separated by C4 | 5 | 7 |
| Still tied with the major | 1 | 0 |
| Split with an unverified return | 0 | 1 |
| Split with an unstable return | 1 | 1 |
| Split with both keys repeated | 3 | 1 |

The first study reproduced five historical ties, all assessable. In three of those five pairs, adding the major separated the starts and both returns selected their own starts uniquely against the entire pool. The replication reproduced three ties. Two were assessable and one of those two met that same condition. Both studies met the useful split criterion. No new C4 pair collided. The three former singleton returns were correct under both rules in each study.

## Stability and timing

Every reading repeated on all 15 reloads in each study. On private return, the ordered language list changed twice in each study. This was the only component to change. The region group and both complete keys repeated on 13/15 first-study returns and 12/14 comparable replication returns (12/15 planned). Each of the other eight readings, including Android major, repeated on 15/15 and 14/14 respectively (14/15 planned in the replication).

| Run | Seconds from start to private acceptance | Eligible | C4 correct / wrong / abstained | C4M correct / wrong / abstained | Missing |
| --- | --- | ---: | ---: | ---: | ---: |
| First study | 30–299 | 4 | 2 / 0 / 2 | 3 / 0 / 1 | 0 |
| First study | 300–600 | 11 | 2 / 0 / 9 | 8 / 0 / 3 | 0 |
| First study | Unbanded | 0 | — | — | 0 |
| Replication | 30–299 | 4 | 3 / 0 / 1 | 3 / 0 / 1 | 0 |
| Replication | 300–600 | 10 | 5 / 0 / 5 | 9 / 0 / 1 | 0 |
| Replication | Unbanded | 0 | — | — | 1 |

All completed sequences had strictly increasing server acceptance seconds. Return intervals ranged from 254 to 434 seconds in the first study and 290 to 441 in the replication. Timing was observational. Neither the timing analysis nor the repeated language-list changes establish a cause.

## Exploratory five-start searches

Each fold had five test starts, their returns and one withheld probe. FS4 weighted agreement on the four original groups using the other ten start/return pairs for training. Each cell below counts correct / wrong / abstained on scored returns. Training sets overlap.

| Run | Fold | Training pairs | Eligible returns | C4 | C4M | FS4 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| First study | A | 10/10 | 5/5 | 1 / 0 / 4 | 4 / 0 / 1 | 0 / 0 / 5 |
| First study | B | 10/10 | 5/5 | 2 / 0 / 3 | 4 / 0 / 1 | 2 / 0 / 3 |
| First study | C | 10/10 | 5/5 | 1 / 0 / 4 | 3 / 0 / 2 | 1 / 0 / 4 |
| Replication | A | 9/10 | 5/5 | 3 / 0 / 2 | 4 / 0 / 1 | Unavailable |
| Replication | B | 9/10 | 5/5 | 4 / 0 / 1 | 4 / 0 / 1 | Unavailable |
| Replication | C | 10/10 | 4/5 | 1 / 0 / 3 | 4 / 0 / 0 | 1 / 0 / 3 |

The exact rules abstained on every withheld probe. In the first study FS4 scored all 18 searches and tied on all three probes. In the replication the missing return left two folds short of the required training pairs. FS4 scored only 5/18 searches, including one probe that tied. Twelve searches could not be scored because training was incomplete, and one return was excluded. No threshold changed.

## Verification and limits

The two longer panels used the [same Android manifest](../../../configs/v6/android.json) and [frozen analysis](README.md#fixed-protocol-before-any-new-collection). The unit was one uninterrupted booking. The operator checked Chrome, the scheduled model and Android version, No SIM, cookie persistence off, native Incognito and teardown. The study used one device at a time. Each issued visit had a distinct displayed receipt matched to its signed intake record. The first study recorded 432/432 planned readings and the replication 423/432. All nine readings were available on every accepted visit. No attempted visit was repeated, unconfirmed or limited to a storage diagnostic.

The first study had three launch problems before measurement. In one booking the service released the phone after delivery verification and marker removal. Release and catalog return established closure. Final tab closure could not be witnessed individually there. In the replication, six preflight incidents across five bookings were resolved before issue. One reload left the video stalled after submission. A fresh audit and the recovered display confirmed the same delivery without a retry.

**Independent recount.** After closure, a separate implementation checked the exact searches, paired changes, timing, enrollment, historical pairs and decision. A second calculation checked the weighted searches. Per exact method, 81/81 planned comparisons across 11 searches were complete in the first study and 77/81 in the replication. The four exclusions reflect the same missing return reused across four searches. The recount agreed with the evaluation. No independent observer attested to the physical handsets.

**Software evidence.** Local simulations tested altered counts and changed rivals, including swaps that preserve totals. The release suite passed 134 Python, 53 Vitest and 62 browser tests. The full suite passed 576 Python, 192 Vitest, 129 Chromium and 54 WebKit tests. These overlapping checks used local inputs. They contributed no field visits.

### Tested release

The opening checkpoint used source `5a51a29`. The three later runs used `47ac489`, which added a regression for the failed checkpoint and a testing note. The build and policy stayed fixed. Hosted checks covered the four public files and 15 expected GET responses. The original protocols were recorded before collection.

| Item | Digest |
| --- | --- |
| Participant build | `87987de68b4b83cf0279a7b452aa2902633619f1d4fcfa5c3025c270a9bf4e6b` |
| Worker module, 29,728 bytes, SHA-256 | `534260ca2713e7e1f429611134a377bb83ac02f448ffca456cd35f5bec088248` |
| Android schedule, SHA-256 | `44988cd879835d4310cc76f16a47d6d6d64354f879e58b162683cb32676724f0` |
| Android manifest, SHA-256 | `f63135c62b55abe5ec41ca562362932be7e1234c8077dd8b4328fcf6771b2b89` |
| Analysis policy | `f69d153324643171b926902b42495562f816a95bf2e4b3e3864577b0a4305494` |
| First study protocol, SHA-256 | `7f862ad259f9b1bdb7d9a6f18f3a1eff79211dfa169e88c3cf3cff96c7add031` |
| Replication protocol, SHA-256 | `493a68f6b22596bd84d6c23d1c38767c558a02ab6c49285258d46acc37955589` |

## Retirement

All four runs were retired. The opening checkpoint and diagnostic confirmed removal of two and four markers respectively. In the first study, 288 storage checks found 273 empty categories and 15 expected reload markers. The replication had 267 empty and 15 expected among 282 checks. The operator observed removal of all 33 markers in the first study and all 32 in the replication.

After each booking, scoped deletion changed the original installation’s deletion cycle. Tickets, redemptions, evidence, quality and consent rows all counted zero. Retirement checks confirmed an empty active intake. The operator retired the local records, removed active study secrets, disabled the dedicated URL and verified HTTP 404. Preview access was off.

During the replication two refreshed settings views showed no secrets while the previous version was still active. With the route off, the operator promoted the final removal revision, verified that it had the entire deployment allocation, and rechecked the settings, public response and database counts. Provider logs, prior versions and recovery copies may persist.

## Decision

The first study met the rule for another experiment. Its replication remains inconclusive. A positive replication would require a fresh, separately authorized panel with all 48 strict positions, an assessable historical tie, at least one repeated split with both returns uniquely correct, more correct returns overall, no lost correct choice and no new wrong links in the full, removal or withheld searches. The retired panel cannot be completed retroactively.

The studies took place on the same day and could share hardware. Keep their denominators separate. Short returns on selected configurations cannot establish physical identity, same-model discrimination, persistence, controlled network changes or population false-link rates. The four original recognition goals remain unmeasured. Qualification stays blocked and serving stays disabled.
