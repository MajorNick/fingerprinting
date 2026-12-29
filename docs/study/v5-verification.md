# Fieldbook V5 · Local verification record

29 December 2026 UTC · Tested implementation `3221659cbdeaa50c5dcc531a18df5717dc2d6fbc` on `study-labels`. [Dashboard](../../output/v5.html) · [Run guide](v5.md) · [Technical audit](../research/2026-12-28-fieldbook-v5-audit.md) · [Research and statistics](../research/2026-12-28-fieldbook-v5-evidence.md) · [Design](../superpowers/specs/2026-12-28-fieldbook-v5-design.md) · [Implementation plan](../superpowers/plans/2026-12-29-fieldbook-v5.md)

**No-go for recognition.** This verifies local software and arithmetic only. No study was deployed. No new human, cloud-device or participant observations were made. No dashboard filter, fabricated result or local assertion changes the field coverage of **0/80**. The population wrong-return limit is intentionally unset.

## What changed

The implementation adds a separate operator namespace, two fixed schedules, blinded offline comparisons, a public report built from reviewed aggregates and a hypothetical sample planner. It leaves the existing Worker, browser collection, V4 rule, V4 CLI and earlier outputs unchanged. Private waves cannot be uploaded into the dashboard.

The original worktree had two modified and 19 untracked entries. Verification used isolated copies with those entries included. All 237 original file hashes were unchanged. The SHA-256 of the original checksum list was `27743511f0e8aa527a7ada481230a4a738d8b0dd3d3ba080ecec9d8d3fd37c1f`. The three subsequent V5 research and design documents also matched throughout testing. After testing, `eb895af` corrected two citation labels in the new evidence review. The findings and links stayed the same. All V5 commits used explicit paths. The separate working materials for the Safari pairs remained outside the commits. Their released counts come from the reviewed evidence table.

## Independent code review and fixes

A separate read-only reviewer examined the full implementation from `26df832` through `5d32560`. All 43 focused Python tests then passed. The reviewer still found the following defects and advised against merging that revision. I reproduced each with local fixtures, added failing regressions, applied the fixes together in `40b060d` and reran verification. A later layout check found clipped long selections. Commit `3221659` addresses this and tests all available labels at 320, 390, 600, 760 and 1,360 pixels. No second independent review or human field certification is implied.

| Reproduced failure | Change and regression |
| --- | --- |
| Two return readings could trade places without changing the signed-off visit facts. The four correct N-S results became two correct and two wrong. A query-only shift of 15 seconds also passed. | The independent envelope now binds the exact closed SQLite bytes before interpretation. The canonical record preserves original times and assignments. `test_witness_binds_export_even_if_aggregate_and_receipts_are_unchanged` |
| An export with no redemption taken at second 800 failed, then passed at 910 after expiry at 900. | The witness must give the source cutoff and file digest together. The cutoff must cover every included receipt and the expiry of each claimed unused or failed issue. `test_waiting_cannot_turn_an_old_export_into_proof_of_absence` and `test_export_cutoff_precedes_any_receipt_or_follows_the_clock` |
| A restored intake could retain withdrawn data and permit verification. | Repeat withdrawal erases managed copies again. Unexpected intake blocks confirmation, resumption and scoring. `test_restored_intake_blocks_confirmation_and_repeat_withdrawal_erases_it` |
| One unsafe file could suppress removal or prevent the independent stop marker. | A separate durable pending marker precedes cleanup. Each safe copy is attempted independently. An unsafe path keeps the wave blocked and its target untouched. `test_unsafe_entry_cannot_prevent_other_removals_or_revive_a_wave` |
| The pilot rehearsal could appear witnessed and recommend another stage. | Rehearsal provenance stays synthetic regardless of completed forms. `test_provisioned_rehearsal_is_never_witnessed_evidence` |
| Changing versions silently removed an OS and browser filter. | Incompatible booking filters now show an empty result. Switching synthetic exercises explicitly discloses a group reset and the new denominator. Chromium and WebKit cover both transitions. |
| A report could claim six equal pairs from exactly two duplicate pairs, complete matches with no usable display, or impossible route and warning totals. | Validate feasible partitions of complete equal starts, strict rate types, observation availability, warnings and verified routes across the whole report. `test_impossible_collisions_and_misleading_measurements_never_reconcile` and `test_partial_readings_and_irregular_duplicate_classes_reconcile` |
| Eight absent starts displayed zero incomplete references. | Count all planned positions without complete readings. Withhold the ceiling when any start lacks verification. `test_unverified_starts_use_the_planned_denominator` |
| At 100,000 trials with five bounds, adjacent return limits both displayed 90.00% while producing opposite decisions. | Additional precision shows 90.000398% at 9,779 misses and 89.999388% at 9,780 misses. The cross-engine test checks both directions against the unrounded decision. |

I also found that the V4 lab retention promise could be inadvertently extended by choosing the larger roster. The lab module now imposes 900-second ticket validity and a 48-hour active-material ceiling on either roster. `test_lab_consent_cannot_be_extended_by_a_larger_roster` covers the boundary. The distinct local rehearsal exercises separately disclosed field deadlines with fabricated evidence only.

## Recount and sensitivity checks

* V4 and V5 agreed on all classifications in the shared synthetic example. Its eight starts include two duplicate pairs. The real V5 intake would stop before approving any queries in that panel. Only the synthetic regression replays the remaining 20 decisions.
* I used a separate deterministic arithmetic check with Python `Random(20261229)` for 500 invented challenges and 500 invented pilots, totaling **60,000 query positions**. Inputs included partial readings, verified collection failures, unverified attempts, deviations, absences and repeated signatures. For each complete query I counted the equal complete start tuples by direct enumeration. I compared the independently derived correct, wrong, unknown, unseen links, repeats, ambiguity, eligible and planned counts against V5. I separately counted singleton members and unordered equal pairs and checked the 500 challenge schedules against the unchanged V4 audit. All comparisons agreed. Repeating this check on the clean Python 3.12 archive gave the same result.
* For reproduction, generate in schedule order. Pick a failure with probability 0.1, using collection failure for starts and a uniform choice of collection failure, unverified, deviation, no-show, declined and expired elsewhere. Generate the four values from 1, uniform integer 1–8, a choice of [1,1,2] and a choice of [1,1,1,missing]. On each genuine return draw a fresh uniform variate and copy the original tuple if below 0.45 and its start was complete. Treat a missing fourth value as a timeout. Exclude noneligible dispositions, retain failures as unknown, and shuffle before invoking V5. Use the same random stream throughout, challenge first. The scorer uses independent fresh handles and must be invariant to their order.
* The dashboard was regenerated and compared byte-for-byte. Ten binomial tail fixtures cover zero, one, two and several errors, at the strict boundaries and at 100,000 trials. Chromium and WebKit agreed with the separate high-precision Python implementation to eleven decimal places in probability. No statistical interval was applied to overlapping bookings, selected pairs or fabricated observations as field evidence.
* I inspected wide and phone-sized layouts locally. Chromium produced six A4 pages for the challenge and nine for the pilot. Text extraction found each of the 28 and 140 planned visit positions exactly once. Printing all six dashboard views preserved the warning about the unset ceiling. Offline tests also check that no further requests, navigation or cookies accompany the file.
* I separately enumerated the possible partitions of up to 40 complete duplicate members by starting with the empty multiset and adding classes of size 2 through 40 in ascending order. Each class of size b adds b members and b(b−1)/2 equal pairs. Across all 171,101 candidate combinations of member count, duplicate-class count and equal-pair count, the validator agreed on exactly 13,674 feasible combinations, including the empty partition.

## Final test results

All suites finished successfully on 29 December 2026 UTC after the review fixes and the last layout correction. The browser configurations overlap. The default Chromium suite already includes the Chromium cases shown in the last two rows, so the counts must not be added together.

| Check | Observed result |
| --- | --- |
| TypeScript, web build, lab build and local packaging | Type check and both builds passed. The frozen module and asset manifest matched their recorded hashes. |
| Python discovery | 434 of 434 passed, including 53 V5 tests |
| Vitest, including the Worker | 139 of 139 passed in 10 files |
| Full browser suite | 96 of 96 passed in Chromium |
| Display, diagnostics, V3 and V4 reports | 90 of 90 passed, 45 in Chromium and 45 in WebKit |
| V5 dashboard | 18 of 18 passed, 9 in Chromium and 9 in WebKit |

No skipped or flaky tests were reported. Regenerating the V4 and V5 dashboards and both V5 study packets produced identical bytes. The tests ran locally with synthetic fixtures, existing artifacts and loopback servers. No test identified a person or verified the physical device or network behind a booking.

## Reproduction environment

The full-tree test copy contained all tracked and untracked non-ignored sources, linked to the installed Node dependencies. I ran the suites sequentially to avoid the legacy lifecycle test's temporary-directory race. The source copy was checked against its manifest before and after the runs. A separate `git archive` of the tested commit contained no uncommitted files and reproduced the V5 report and all 53 V5 Python tests under Python 3.12.14.

The primary environment used Python 3.14.10, Node 24.22.3, TypeScript 5.9.3, Vite 8.4.6, Vitest 4.1.12, Playwright 1.66.1, system Chromium 159.0.8154.112 and Playwright WebKit 27.2 revision 2413. The original audit recorded a missing WebKit executable. I restored the pinned Playwright browser to an isolated cache and supplied its compatible Ubuntu runtime libraries there. No project browser dependencies or system libraries were changed. These headless engines do not supply iPhone or shipping Safari evidence.

Use the installed dependencies in a disposable source copy with the matching Playwright engines. The configs accept `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` and `PLAYWRIGHT_WEBKIT_EXECUTABLE_PATH` for local binaries. The final argument to the local bundler is an embedded build constant. That command makes no deployment or request to the host.

```sh
export WRANGLER_SEND_METRICS=false WRANGLER_SEND_ERROR_REPORTS=false
export CLOUDFLARE_CF_FETCH_ENABLED=false PYTHONDONTWRITEBYTECODE=1
node_modules/.bin/tsc --noEmit
node_modules/.bin/vite build web --outDir ../dist --emptyOutDir
node ops/build-lab.mjs
node ops/bundle-lab.mjs fieldbook-q7.nika-tchighladze.workers.dev | sha256sum
python3 -m ops.v4 --html | cmp output/v4.html -
python3 -m ops.v5 report | cmp output/v5.html -
python3 -m ops.v5 packet --study challenge | cmp docs/study/v5/challenge.html -
python3 -m ops.v5 packet --study pilot | cmp docs/study/v5/pilot.html -
python3 -m unittest discover -s tests
node_modules/.bin/vitest run
node_modules/.bin/playwright test --workers 2
node_modules/.bin/playwright test -c playwright.v3.config.ts
node_modules/.bin/playwright test -c playwright.v5.config.ts
```

## Audit coverage and artifact integrity

| Audit case | V5 regression and retained limitation |
| --- | --- |
| A1 · Assignment drift | The [wave tests](../../tests/test_v5_wave.py) exercise both fixed rosters, stale generations, preflight omission, assignment and query swaps, time shifts and independent export verification. A matching roster cannot establish a person's identity. |
| A2 · Missing redemption | The [intake checks](../../tests/test_v5_intake.py) reconcile all channels and the full ticket list. An observed receipt cannot be recoded as an absence or failed attempt. Source completeness still needs a witness. |
| A3 · Unsafe numerical pass | The [scoring tests](../../tests/test_v5_metrics.py) cover missing predictions, all-failed U, a wrong-only failure, poor subgroup performance and strict boundaries. There is no population qualification path. |
| A4 · Protocol and reporting | Intake rejects optional evidence, consent drift, missing quality and unknown fields. Adjudication keeps out-of-window returns as deviations. The [report tests](../../tests/test_v5_report.py) reject contradictory or expanded data and compare the complete release with the reviewed public inputs. |
| A5 · Limited evidence | [Interactive checks](../../test/v5-report.spec.ts) verify empty field cells, fixed eligibility, source isolation, OS and browser slices, the narrow layout, privacy, print behavior and the separate calculator. No test result adds a field cell. |

| Locally reproduced artifact | SHA-256 |
| --- | --- |
| Original 50,964-byte lab bundle | `7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f` |
| Pilot rehearsal asset manifest | `46a606ccfaf33b157593e2c6a50dce836c4b94affeae4084579fb5b0bafb7a4b` |
| Original V4 offline HTML | `a26e2d413cf43de13bd97192a8da0655bcc82e22c2ba85d84f3f01cb7dcdf779` |
| V5 offline HTML | `9dd30fda3eeb11f393ee455837007d19ca518f234db10d31f45de5c69620da25` |
| 12-iPhone packet | `34ca954eae9a0f771c224e57771c92f860145bff6d93ddd3e42a59506012e551` |
| 60-unit packet | `9b5aa4fe7d8c3315e1b7684d57905b2c3c8ba71d275979ea9b5d5f4a55e529b6` |

The code and static outputs are local to the original working directory. The source used for the V4 bundle was rebuilt locally using its original host constant. Matching bytes establish regression parity with the recorded source release. They say nothing about the current state of a live deployment.

## What still needs independent evidence

1. The two-person check compares typed declarations and an exact copy to a custodian's retained reference. It cannot prove that the witness is independent, the device was eligible, a physical handoff was correct, the external inventory was complete or the reported capture time was truthful. Restoring both independent records together defeats a local generation comparison. A failed check stops use.
2. A withdrawal invalidates affected results and handles the reserved files. No command can erase unmanaged copies, provider backups, media remnants or previously distributed reports. The earliest deadline still needs an operator, source-level cleanup and independent confirmation. An unavailable or read-only volume requires intervention. No real erasure is claimed in this software exercise.
3. No basis exists for treating ordinary-to-private agreement as unique correct recognition. Six of six selected private-start Safari returns repeated, yet just two matched only their own reference. The other four were ties. Even perfect invented outcomes on 20 unseen trials would give a one-sided 95% upper limit of about 13.91% under independence.
4. At five simultaneous bounds, 4,603 genuinely independent unseen queries with zero links are required just to cross the original numerical limit. This floor does not cover unequal recruitment, other endpoints, a population wrong-link budget, attrition, power or replication. The [statistical report](../research/2026-12-28-fieldbook-v5-evidence.md#statistical-feasibility-and-uncertainty) gives additional scopes.
5. Keep recognition offline. Before any later collection, settle the harm budget, secure separate approval, validate the disclosure and removal process, and verify physical, private-session and network controls. The 12-unit exercise could reject the rule at preflight. The 60-unit pilot remains conditional. Neither is a confirmation study.
