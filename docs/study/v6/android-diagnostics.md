# Android V6 · Offline diagnostics and local review

2 January 2027 UTC · [Assisted results](results.md) · [Manual protocol](README.md) · [Historical replay](../../../output/v6.html) · [Local checks](#local-verification)

**Keep Android major in the controlled comparison. Keep recognition offline.** The first assisted study earned another test. Its replication remains inconclusive. The additional comparisons below are frozen for a possible future panel. They add zero visits, bookings, readings or network signals. This review used only published aggregates and disposable examples. It did not schedule or authorize a run.

## What the released counts establish

The [coverage](android-coverage.csv) and [search](android-searches.csv) files contain four runs and 20 exact-search rows. The opening checkpoint failed at 2/6 with no complete sequence. A separate diagnostic completed 6/6. Neither contributes a search to either study. The checkpoint used individual choices. The diagnostic and both studies used assisted controls and a standing choice. The original manual panels remain `not_run`.

| Same search, C4 → C4M | First assisted study | Assisted replication |
| --- | ---: | ---: |
| Strict visits | 48/48 | 47/48 |
| Correct with 15 starts | 4/15 → 11/15 | 8/14 → 12/14 |
| Correct with earlier starts | 9/15 → 12/15 | 10/14 → 12/14 |
| Wrong with the genuine start removed | 9/15 → 2/15 | 4/14 → 0/14 |
| Withheld probes with a C4 hit | 0/3 | 0/3 |
| C4M correct per planned return | 11/15 | 12/15 |
| Original decision | `replicate_feature` | `inconclusive` |

The [paired changes](android-transitions.csv) and [absent-original hit counts](android-opportunities.csv) summarize the [published comparisons](results.md#matching-results). The two remaining removal errors were opposite directions of one collision. Every removal, withheld and start-only removal scope had **zero C4 ties**. A unique C4 hit was already wrong there, and filtering an empty set cannot introduce a link. The tie-to-wrong rate therefore reads **no opportunities** in all six rows. A cutoff above two hits would change neither study. The largest C4 class was two.

The replication's missed return leaves at most 13/15 correct. Exceeding 90% would need at least 14/15. The two language-list changes in each run motivate a separate test. The aggregates cannot tell whether language order, truncation, a preference or something else changed. Even recovering both first-study misses without losing another choice would give 13/15. Removing an equality condition cannot split a tie. FS4 remains exploratory.

The [release-specific checks](../../../tests/test_v6_results.py) reconcile counts, missingness, paired totals, historical pair evidence and decisions. They use the transition facts already reported. Marginal counts alone cannot prove which queries changed. No private rows were reconstructed. The checks cannot verify individual readings, device assignments, remote deletion or provider retention.

## Withdrawal and recovery

On [453588a](https://github.com/MajorNick/fingerprinting/commit/453588a75ccdd9db4b15a394f4677ba9582ea849), a disposable B01 was cleared and B05 delivered all three visits. Withdrawal of B05 **before import** allowed B01 to be scored after a database cleanup. The local reproduction used no withdrawn reading in the score. There is no evidence this occurred in a field run.

| State at withdrawal | Result after scoped cleanup |
| --- | --- |
| Before issue, or a verified non-attempt with no prior possible exposure | Incomplete review of reconciled survivors is possible. |
| Verified ticket in use, uncertain delivery, possible attempt or accepted delivery before import | Both reports stay blocked pending the [browser check](README.md#recovery-and-rollback), including after restart or recovery. |
| Confirmed closure and catalog return, with `closed` or `removed` | Incomplete review is possible. Observed removal stays distinct from closure alone. |
| `unverified` before or after import | Retirement only. No upgrade, closure for analysis or report. |

Withdrawal stops new collection. The operator drops both reports, removes affected observations, receipts and booking details, invalidates gallery evidence and retains only the necessary ticket digests for scoped deletion. The remaining browser requirement has no subject identifier. A premature deletion audit used to return the withdrawn rows. It now returns counts and proof details only. Nonzero counts still fail. Five zeros on the original installation cannot settle the browser check.

## Procedure registration

The previous supervised setup accepted an unspecified operation and choice procedure. New supervised preparations must explicitly declare `manual/fresh`, `assisted/fresh` or `assisted/standing` under the corresponding authorization. Only the first is the original manual protocol. Rehearsals always use `synthetic/synthetic`. The declaration cannot attest to the operator's conduct or supply consent.

[Procedure revision `v6-procedure-1`](../../../ops/v6/procedure.py) covers a freshly generated run label, source, panel, operation, choice procedure, ordered positions, primary definitions and Android diagnostics where applicable. Its digest is SHA-256 of the canonical JSON declaration without its digest member, encoded in unpadded lowercase Base32. It is independent of the participant build, software policy and private wave. The ledger commits it before intake, checks it during operation and includes it in the closure seal. Mismatch blocks collection and analysis while preserving deletion and retirement.

After safe closure, Android `evaluate` writes private `analysis.json` and `diagnostics.json` from the same sealed records. Both carry the registration. Only the first holds the primary decision. No private report, tag, individual choice, receipt, timestamp, path or linkage table belongs in a release. Separate approved aggregates by run and procedure and suppress anything identifying. Retire private inputs and both reports by the original deadline. Historical runs retain their published labels without a retrospective registration.

## Frozen diagnostic searches

[`android-diagnostics-1`](../../../study/v6/diagnostics.py) uses the strict V6 adjudication and the [anonymous scorer](../../../study/v6/diagnostic_match.py). The coordinator shuffles requests and references, supplies only comparison readings and fresh random reference handles, and restores the report order. Scheduling metadata never supplies an unavailable reading. A missing observation keeps its planned position. A malformed or incomplete ledger fails validation.

### Ordered languages

**Question.** Can a return differing only in the language list be recovered without losing correct choices or linking a rival? Each unit is a paired search on the same query and same intended starts. These searches reuse bookings.

| Scope | Queries | Intended references |
| --- | ---: | --- |
| `full` | 15 private returns | All 15 starts |
| `chronological` | 15 private returns | Starts strictly earlier by verified server time |
| `remove_own` | 15 private returns | All 14 other starts |
| `withheld` | 3 private-only queries | All 15 starts, each strictly earlier |

Compare frozen C4M with `C4M_without_languages`. Require all nine fields on the query and every intended reference, including language and Android major. Compare the other eight independently, keeping time zone. Require one unique hit. A tied search stays unknown. Unresolved time, exclusion, a missing field or a reduced or empty pool makes the paired comparison unavailable. Keep actual, intended and readable counts and presence of the genuine start. An unresolved chronological pool leaves presence unknown.

For each scope compare the same query IDs. Record gains from no match, lost correct choices, new ties, new wrong links, avoided errors, changed wrong rivals and every residual wrong link. **Reject** further promotion on any new wrong link or lost correct choice in any scope, even with an overall gain. Otherwise incomplete evidence is inconclusive. An increase in full-gallery correct choices on a complete panel supports independent replication only. Report no gain separately. For each absent-original scope, count searches where the relaxed rule finds at least one rival. With none, that part remains inconclusive.

### Fixed lookalikes

**Question.** When the true start is deliberately excluded, can filtering a C4 tie by Android major create a new wrong choice? The four searches below share three queries. They reuse observed starts and returns, including B29 twice. They are separate from the three genuine withheld probes. The primary gallery keeps the true start.

| Private query | Only permitted earlier references | Expected C4 hits | Fabricated `hidden-harm` result, C4 → C4M |
| --- | --- | ---: | --- |
| B05-P | B01-S | 1 | Wrong → no match |
| B29-P | B26-S | 1 | Wrong → wrong |
| B29-P | B25-S, B26-S | 2 | Tie → wrong |
| B28-P | B25-S, B26-S | 2 | Tie → no match |

Require verified earlier starts and all C4 fields for the entire row. C4M also needs the reported major of the query and every C4 hit. Preserve a known C4 count when a required major is missing. Report the survivor count as unavailable. Keep all four rows, with each method's hit count and result. A collision that fails to appear is uninformative for that challenge. No substitutions. Without an assessable two-candidate collision, the field question remains inconclusive.

Record zero, one and multiple C4 hits and unavailable comparisons separately for removal, withheld and start-only removal. Count tie-to-wrong events over C4 ties with an assessable C4M result, with unavailable ties shown separately. A denominator of zero reads `no opportunities`. **Investigate even one new wrong lookalike link**, including when the primary rule recommends replication. Neither diagnostic can change the primary decision.

## Decision on a future panel

A separate decision would be needed for **one fresh 18-booking, 48-position Android panel**. Use the [original order](android.csv) and [stopping rules](README.md#fixed-protocol-before-any-new-collection). Arrange authorization, a tester and operator, and safe transfer before starting. Use one uninterrupted booking at a time. Begin with B01 then B05, require a cleared sequence and manual review before B02, and keep all six strict readings for 48/48 to remain possible. Respect every refusal. Never extend the 30–600 second return window, replace a booking or append a missed visit.

The [frozen rule](README.md#what-counts-as-progress) still requires 48 strict readings in order, an assessable historical collision, a repeated split with both returns uniquely correct among 15 starts, a full-gallery gain, no lost correct choices and no new wrong links in full, removal and withheld searches. Even success supports further study only. Same-model handset discrimination, persistence across days, changed networks, population false-link risk and Safari performance remain unmeasured. Qualification stays `blocked` and serving stays `false`.

## Local verification

Run from the repository root on disposable inputs.

```bash
python3 -B -m unittest tests.test_v6_results tests.test_v6_procedure tests.test_v6_diagnostics
python3 -B -m ops.v6 diagnose --scenario hidden-harm
python3 -B -m ops.v6 diagnose --scenario missing-rival
python3 -B -m ops.v6 report | cmp output/v6.html -
./ops/check-v6
./check --full
```

The [fabricated tests](../../../tests/test_v6_diagnostics.py) include a language-only recovery, a new tie that loses a correct answer, a withheld rival exposed by relaxation, missing time zone and major, shuffled inputs, and both outcomes of the two-symbol challenge. Independent enumeration agreed on 1,872 matcher outcomes, 432 planned language comparisons, 36 fixed searches and 27 absent-original summaries.

**Two additional SQLite rehearsals used invented data.** Each cleared 18 bookings and all 48 core positions, verified five zero counts after every booking and ended in retirement. In both, relaxing language recovered one correct return and created a wrong withheld link. The diagnostic rejected the change. With 48 enhanced readings the primary illustration was `replicate_feature` while two fixed ties became wrong choices. With one optional major skipped, 47/48 enhanced readings left the primary illustration inconclusive. One of the two ties could be assessed and it became a wrong choice. Both recommendations remained `simulation_only`. Neither rehearsal supplies field evidence.

| Sequential check | Python | Vitest | Chromium | WebKit |
| --- | ---: | ---: | ---: | ---: |
| `./check` baseline | 39 | 26 | — | — |
| `./ops/check-v6` | 167 | 53 | 31 | 31 |
| `./check --full` | 609 | 192 | 129 | 54 |

All passed. The suites overlap. The full WebKit total includes 45 V3 and nine V5 checks. The local environment used Python 3.14.10, Node 24.22.3, system Chromium 159.0.8154.112 in place of Playwright's Chromium 161, and WebKit 27.2 revision 2413. Desktop engines cannot establish behavior on a booked handset.

## Release impact

The [software policy](../../../ops/v6/protocol.py) covers shared Python sources for all panels. Comparing against `453588a` identified six edited operator modules (command entry point, cleanup, console, intake, ledger and storage) and three additions (procedure registration, diagnostic coordinator and anonymous matcher). Independent hashing with the unchanged manifests reproduced the [previous policies](readiness.md#release-identifiers) and the values below. These are local verification results. Use a fresh preparation for any future panel and keep the operator version fixed until retirement.

| Local policy | SHA-256 |
| --- | --- |
| Android | `1663f477113acca9144b03e359d01baa0ade31c005a62fb3ea4b73ba511cfc29` |
| Safari normal | `18019887cde822b5d68fe98706797ee0c18bd55538c13fb401d947d3b176ce04` |
| Safari private | `a53e1ce35a8dc72cf832a0a482c1500022282ac702d83d4ab3e8e979c9548d4b` |

The primary evaluator, thresholds, schedules, manifests, participant code, migration, public input pin and original assisted data stayed unchanged. The offline report rebuilt byte for byte. Two disposable example Worker builds and the local dry run matched the [previous example](readiness.md#release-identifiers). No release was deployed and no provider state was checked.
