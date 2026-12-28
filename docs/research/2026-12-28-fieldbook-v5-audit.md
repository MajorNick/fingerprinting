# Fieldbook technical audit · V1 through V4

28 December 2026 · Local review of `study-labels` at `cfed072d1cf196dab2d8aa2f77f8905a1de451e7` plus the starting worktree. [Evidence and sources](2026-12-28-fieldbook-v5-evidence.md) · [Proposed V5 design](../superpowers/specs/2026-12-28-fieldbook-v5-design.md)

**Keep recognition offline. No version has demonstrated either population target.** The evidence supports testing whether labels, visit handling and scoring are reliable. It does not support linking an account, identifying a visitor, or lowering a verification requirement. The generic numerical screen can clear the unseen-browser target even when every prediction in that cell is absent.

## What was audited

I made a separate source copy of the 237 non-ignored files and reused installed dependencies. SHA-256 checks covered the original files. The starting tree contained two modified files and 19 untracked files. I included all of them in the test copy.

| Area | Path and review result |
| --- | --- |
| Existing work | `README.md` and [V3 network addendum](../study/v3-network.md) link the local Safari network instructions and model pairs. Untracked work includes the separation note and 32-row table, both panels' protocols, schedules, visit and comparison logs, the pair reducer, HTML template, built reports, printable IP sheet and two test files. The network sheet is a proposed exercise. Its toggles are hypothetical. |
| Single visit | [Visit flow](../../web/visit.ts), [collection](../../web/groups.ts), [page](../../web/lab/v4/index.html), [readings](../../web/readings.ts), [measurement](../../web/measure.ts). The lab checks a code after consent, measures on the client and posts to the same origin. The session marker has one constant value. Its absence cannot establish physical continuity, prior teardown or newness. V2 preserves partial results under a common deadline. V3's optional split belongs to that diagnostic context. V4 omits both optional measurements. |
| Worker and queue | [Lab routes](../../worker/lab.ts), [validation](../../worker/index.ts), [storage](../../worker/store.ts), [network quality](../../worker/edge.ts), [migration](../../worker/migrations/0001.sql), [transfer](../../worker/transfer.mjs). The Worker checks consent, redeems a one-use ticket transactionally and stores evidence, quality and consent under a receipt. An address tag can compare two observations within a key scope. It does not identify a connection or phone. The migration contains no device, profile, schedule, page-version or preflight authority. |
| V1 field workflow | [Coordinator](../../ops/coordinator.py), [record joins](../../ops/records.py), [field lifecycle](../../ops/field.py), [transfer](../../ops/transfer.py), [pilot CLI](../../study/cli.py). The 60-slot path already has a retained roster, a separate withdrawal guard, export readback, randomized records, role-separated files, timing checks and retirement. It seals completed data. The fixed 60-slot workflow cannot be applied verbatim to the 12-phone challenge. Rehearsal uses temporary local intake. A field transfer still needs independent verification. |
| Evaluation | [Manifest](../../study/manifest.py), [exact](../../study/exact.py), [weights](../../study/weighted.py), [selection](../../study/select.py), [comparison](../../study/comparison.py), [V3](../../study/v3.py), [metrics](../../study/metrics.py), [qualification](../../study/qualification.py). The exact rule abstains on missing evidence, no candidate and ties. Weighted comparisons, sensitivity analyses and tuning examples are exploratory. They have no independent fitted model applicable to these phones. The legacy qualification helper takes human attestations and counts as inputs. |
| V4 challenge | [CLI](../../ops/v4.py), [protocol](../../ops/v4_protocol.py), [read-only intake](../../ops/v4_lab.py), [audit](../../study/v4.py), [renderer](../../ops/v4_report.py). V4 enforces consistency inside one submitted packet, uses one mixed pool, excludes labels and network evidence from the score, and already reports wrong and unknown separately. Preflight and final review are independent invocations. The [operating instructions](../study/v4.md) explicitly rely on manual comparison. Every V4 verdict is unqualified. |
| Existing reports | I checked the pilot and version reports against source flags, the blank study grid, the synthetic examples, and the formulas in the [qualification workbook](../../outputs/browser-study-20261227/qualification.xlsx) by inspecting its XML. The workbook calculates from entered counts and review flags. It cannot validate an independent roster, receipt chain or predictions. I did not recalculate it in a spreadsheet application. |

The baseline dates refer to the repository's own record. I made no requests to the study site, Cloudflare account, BrowserStack or any commercial identification service. I used publicly available literature and the specified public Firefox archive prefix.

## Reproduced findings

The following experiments used disposable fixtures. They show what an input boundary permits. **They do not establish that a historical operator made any of these errors.** Each finding has a corresponding proposed regression test. Keep legacy behavior available for comparison and make the stricter checks mandatory on every V5 entry path.

### A1 · The final packet can disagree with preflight

**Highest priority.** I used `tests.test_v4_cli.intake` to create an owner-only, synthetic SQLite file outside the test tree. It supplies eight distinguishable starts, four correct results per return cell and one unseen link. I made the first-eight-only input with `enrollment_only`, ran the existing preflight and inspected the aggregate. I then varied one property at a time in independent final invocations.

| Change from the control | V4 observed behavior | V5 regression requirement |
| --- | --- | --- |
| Run the final audit without the first step | Accepted | Require a current, independently held preflight record for that wave |
| Interchange the first two device aliases, then separately the profile aliases | Both accepted with unchanged results | Bind each alias to its slot before the first visit. Compare the full roster, including unseen slots |
| Exchange the T1A and T1B start bindings | Both normal cases changed from 4 correct to 2 correct and 2 wrong. Pool still had 8 unique starts | Reject before scoring, even if every count and the pool histogram agree |
| Exchange the first Wi-Fi returns of T1A and T3A | N-S changed from 4 correct to 2 correct and 2 wrong | Check the pre-use assignment of each individual visit |
| Exchange two unseen bindings | Accepted with the same aggregate | Check unseen slots with the same rigor |
| Leave assignments intact, transpose the two enrollment observations in the final copy | Four wrong returns again | Bind the canonical enrollment evidence, quality, consent, receipt, ticket validity and absolute time as well as the form |
| Preflight with all 28 receipts already in the supplied fixture and a form naming just 8 | Only the selected anchors were seen | Prove the wave's issuance order independently. Refuse any early query in the authorized wave. Do not enumerate unrelated studies |

A digest of the final form alone does not answer what existed earlier. A digest of aggregate totals cannot detect the swaps. A one-time operator confirmation cannot establish who held a device. The independent device checks and the comparison of records serve different purposes.

### A2 · An accepted unseen link can vanish from the denominator

In the same fixture I cleared the one linked unseen visit's binding and supplied a blank `no_show` record. The CLI accepted it and changed **1/4 linked to 0/3 linked**. Submitting a witnessed `collection_failed` instead changed the result to **0/4 linked**, including one unknown due to failure. The original accepted record was still in the test snapshot. The scoped reader only retrieves the digests named in the supplied form. This is appropriate for protecting unrelated records but insufficient to verify completeness.

Require a positive list of issues fixed before use. Reconcile each issue against the authorized wave, including unused, expired and withdrawn issues. Never treat an omitted result as proof of absence. A legitimately withdrawn record is deleted and its outputs invalidated. An unresolved delivery blocks final scoring until reconciled. A verified technical failure remains a failed attempt.

### A3 · A numerical pass can describe an unevaluated unseen cell

I used the synthetic `panel()` in [test_metrics.py](../../tests/test_metrics.py), including its stand-in field attestations. The control has 500 returns per condition, 4,605 unseen queries and a 1,000-reference gallery. I supplied explicit abstentions for the 34 remaining returns per cell before varying one factor. All rows below returned `numerical_pass` with an empty reason list at family size 5.

| Synthetic variation | Observed result | What must change |
| --- | --- | --- |
| Remove all unseen predictions, keep the valid labels | 0/4,605 scoreable. All counted as unknown | Reconcile exactly one explicit prediction per valid scorable input. Missing output blocks a conclusion |
| Relabel every unseen query as a verified technical failure, omit its prediction | 0/4,605 scoreable and no linked queries | Keep failures in the primary counts, report evaluable-only and adverse sensitivity separately. No safety claim without evidence |
| Turn all 34 return abstentions per cell into links to a different valid reference | 466 correct, 34 wrong, 0 unknown per cell. Same numerical result as 34 abstentions | Separate harm from non-recognition. Require a prospectively agreed wrong-return budget for confirmation |
| Concentrate 34 N-S misses in the first group of 100 | 466/500 pooled and 66/100 in that group | Scope every verdict to its population. A balanced average cannot verify each supported browser |

The first case follows the legacy convention of counting missing predictions as abstentions. That convention can remain descriptive. Excluding such runs from confirmation is essential. The last two cases expose limits of the chosen endpoints, even with correct arithmetic. The helper does not authorize serving and does not run on V4's hosted visit page.

### A4 · Protocol declarations need separate checks

* **Optional evidence.** In the same synthetic database I changed canvas consent to true and supplied a drawing in group five. V4 accepted the record and preserved the four-group control result. The intake joins check consent before projecting four groups. The scorer then sees a newly synthesized skipped group. This confirms a protocol mismatch can be invisible after projection. Require the declared no-drawing and no-display-parts schema at intake. The existing parser already rejects unknown observation fields. A conforming record alone cannot prove which page was used. Verify version and consent independently.
* **Time and freshness.** V4 accepted the fixture's historical timestamps around Unix second 100,000. It checks ticket validity and the relative span. Export age at review time is unchecked. This is useful for an offline replay. An operational reviewer also needs a trusted as-of time, separate intake and local retention deadlines, and the original time base for any witnessed failures. Never infer a prior teardown from one fresh marker.
* **Availability.** `ops.v4_lab.extract` turns each unavailable group into `None` and `ops.v4._observations` converts it to `absent`. This preserves the baseline decision but loses the difference between a timeout, failure and absent API. Aggregate the original availability reasons before projection. The synthetic V4 example's per-case `scoreable` means submitted to the rule, including partial observations that must abstain.
* **Report consistency.** I changed the synthetic N-S summary to 4 correct and 0 unknown, emptied its reasons and set conservative errors to 0. `ops.v4_report.validate` accepted it although only one of four normal starts was unique. The current renderer checks local sums. It does not bind those sums to the input or check all implications across panels. This was a direct aggregate-validation test. It did not arise from the regular V4 evaluation. Reject impossible combinations and regenerate V5 results from the verified input.
* **Trust boundaries.** The 60-device coordinator's release check orders visits within one slot. The transfer stage separately detects queries before or simultaneous with the last eligible enrollment. The V4 procedure orders the pool by acceptance times but cannot establish when the packet was first reviewed. Put the full-pool prerequisite before handing off any query code. Recheck it at evaluation.
* **Retention.** The lab's 15-minute ticket validity, the field pilot's 48-hour provisioned tickets, the 48-hour intake limit and the local day-45 ceiling have different meanings. The lab's single-visit consent describes active removal within 48 hours. The private pilot workflow needs its own disclosure and permission. Reading a copy in immutable mode cannot purge the source, backups, copies held by others or old exported reports. No audit should claim those actions happened without independent evidence.

### A5 · The historical evidence has limits even where the code is correct

The [independent recount](2026-12-28-fieldbook-v5-evidence.md) confirmed the published principal counts. The absent evidence cannot be reconstructed by changing weights or thresholds.

1. Sequential cloud allocations do not establish unique physical devices or a gallery of independently verified browsers. Standalone visits cannot be labeled unseen from their booking or cookie alone.
2. Within-booking agreement is necessary for a correct exact link but insufficient. Equal values may correspond to several enrollments. The exact rule can also uniquely select the wrong enrollment.
3. Retained pair flags cannot reconstruct a full multi-device reference pool or support calibration. Two mismatches against the same start do not establish agreement with each other. Both directions of a lookalike pair share observations, and one direction uses a later enrollment.
4. The historical panels differ in version, operating system, starting mode, order, devices, management, deadlines and available fields. A ranking by raw percentages would confound each of these differences. Planned and actual platform, network and completion must remain visible.
5. Timing is based on server acceptance. It includes transfer and processing. It cannot isolate measurement latency or user-controlled dwell time. The existing short visits do not measure long-term drift.
6. Five browser strata, four times, four pool sizes and multiple fitted policies multiply opportunities to select favorable results. Control selection outside the confirmation sample. Pair counts and dependent repeats cannot inflate the sample size.
7. The legacy statistical engine checks aggregate quotas. Approval of a balanced mix says nothing about passing a minimum in every subgroup. Existing confidence calculations are conditional on the locked gallery and sampling assumptions.

## What passed before changes

On the original full tree copy I ran Python 3.14.10, Node 24.22.3, TypeScript 5.9.3, Chromium 159.0.8154.112 and Playwright 1.66.1. The following are **pre-implementation** results.

| Check | Outcome |
| --- | --- |
| `tsc --noEmit`, Vite web build, lab build, local module bundle | Passed. The 50,964-byte module had SHA-256 `7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f`, matching the [release record](../study/v4-safari/release.md). The local rebuild makes no claim about what is deployed today. |
| `vitest run` | 139 passed in 10 files, including Worker and client tests |
| `python3 -m unittest discover -s tests` | 381 passed |
| `playwright test` with system Chromium | 87 passed |
| `playwright test -c playwright.v3.config.ts --project=chromium` | 45 passed. These overlap the main suite |
| Same configuration with `--project=webkit` | 45 discovered. The first launch failed because the pinned `webkit-2413/pw_run.sh` executable was missing. With fail-fast enabled the remaining 44 did not run. No WebKit assertions completed |
| Existing historical renderers | The V1 cloud page, V2 sensitivity page, V3 comparison and release pages, both Safari pair panels in one HTML, V4 rehearsal and release pages and the V4 schedule regenerated byte-for-byte. The mobile V2 JSON reducer and embedded-data tests passed |
| Independent V4 oracle | For 500 fabricated schedules I compared all 20 per-panel decisions by case totals and the enrollment partition with an exhaustive equality count. All summaries agreed. This is a code check only |
| Initial work preservation | All 237 source checksums matched after the runs. The 21 original worktree entries remained unstaged |

Use the locked local binaries in `node_modules/.bin` when the shell does not resolve npm. The standard test runner and the extra browser matrix use different configurations. [The lifecycle test](../../tests/test_lifecycle.py) discovers new temporary directories with a process-wide filesystem glob. An unrelated concurrent test can appear to be its child. Run lifecycle and browser suites sequentially. The isolated runs passed. Cross-process isolation deserves a separate test-harness regression if changing that harness.

For the oracle I used a fixed sequence (Python `Random(1228)`). Each synthetic visit had four ordinal groups, with a constant first group, a second group from 1 through 13, a third drawn from 1, 1, 1, 2 and a fourth drawn from 1, 1, 1, missing. Each genuine query had a one-half chance to copy its own start. I counted the number of equal complete starts directly, classified the sole matching start by schedule, and compared with the existing report. This exercises duplicates, missing groups, no-match and wrong-link cases without making observations about people.

**Release gate.** No baseline pass repairs A1–A4. V5 requires separate failing-then-passing regressions, an independent review of the new design and a complete run of both browser engines before a software-readiness claim. Even that would leave the field targets unmeasured.
