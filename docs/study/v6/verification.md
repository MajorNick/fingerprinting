# Fieldbook V6 · Local verification and decision record

> **Historical record for [225e805](https://github.com/MajorNick/fingerprinting/commit/225e8058da76ed3f703a2c7104e377a3db81c281).** The [local readiness review](readiness.md) records the subsequent corrections, new build identifiers and required checks before supervised use. See the [assisted Android results](results.md) for the later field studies.

31 December 2026 UTC · [Offline report](../../../output/v6.html) · [Protocol, schedules and recovery](README.md) · [Reproduction commands](#reproduce)

**Decision · Keep recognition offline.** The Android feature has no supervised V6 evidence. A useful split must survive short private returns against all rivals without introducing new wrong selections. The historical replay and simulations show why an enrollment gain alone cannot settle this question. No replication recommendation has been issued.

| Evidence | Status | What it supports |
| --- | --- | --- |
| Existing Android and Safari records | Recounted from published CSVs | Whole-key collisions and two-start comparisons within the original studies |
| Invented inputs, SQLite, Miniflare, Chromium and WebKit | Local software checks | Whether the code and operating procedure implement the fixed rules |
| Android Chrome | `not_run` · 0/18 bookings, 0/48 visits | No observed feature availability, return, removal or withheld result |
| Normal-start Safari | `not_run` · 0/6 bookings, 0/18 visits | No new normal-to-private comparison |
| Private-start Safari | `not_run` · 0/6 bookings, 0/18 visits | No new private-to-private comparison |
| Independent field evidence | None | All four original conditions, physical-device accuracy, same-model discrimination, controlled address change, persistence and population false links remain unmeasured |

The original offline implementation used no remote deployment, purchase, booking, collection or remote deletion. For the later supervised setup, see the [checkpoint review](#checkpoint-review). Local checks do not establish the current state of a deployment, BrowserStack inventory, provider backups or a physical device. Qualification remains `blocked` and serving remains `false`.

## Historical recount

**Expectation.** A perfect catalog version split should remove nine of ten old collisions. A change from abstention to a wrong choice on even one query would make the net improvement misleading. The counterfactual is confined to historical analysis.

| Android pool | Classes | Equal / planned pairs | Perfect-repeat ceiling | Wrong if removed | Tied | No match |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All 30 · recorded equality | 23 | 10/435 | 18/30 | 8 | 4 | 18 |
| All 30 · ideal catalog split | 29 | 1/435 | 28/30 | 2 | 0 | 28 |
| Selected 15 · recorded equality | 8 | 10/105 | 3/15 | 8 | 4 | 3 |
| Selected 15 · ideal catalog split | 14 | 1/105 | 13/15 | 2 | 0 | 13 |

I counted each [released rival list](../android-models-30/visits.csv) directly in a separate CSV-only calculation, with no application imports. I intersected each list with the planned pool, then restricted it to the same catalog major for the counterfactual. Empty lists, one rival and multiple rivals give the three removal outcomes. I halved the sum of list lengths to count unordered pairs. These counts agreed with the class calculation and the frozen `ExactIndex` adapter. B01/B05 tie together. Removing B01 selects B05.

**Eight wrong links avoided and two new wrong links.** The original classes contain 18 singletons, four pairs and one group of four. Removing any member of the latter leaves three rivals and causes abstention. With ideal catalog majors, removing B26 uniquely selects B29 and the reverse also holds. Both are new errors. They survive even on the selected 15. These are enrollment-only searches. No Android return accuracy can be estimated. Keep the original rule on hold.

| Safari scope | Queries | Own agrees | Correct | Wrong | Tie | No match | Rival alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal · retrospective | 16 | 8 | 5 | 0 | 3 | 8 | 3 |
| Normal · both earlier | 8 | 5 | 3 | 0 | 2 | 3 | 2 |
| Normal · both earlier, prior-marker pair removed | 7 | 4 | 2 | 0 | 2 | 3 | 2 |
| Private · retrospective | 6 | 6 | 2 | 0 | 4 | 0 | 4 |
| Private · both earlier | 3 | 3 | 1 | 0 | 2 | 0 | 2 |

I also read the [normal](../safari-lookalikes/comparisons.csv) and [private](../safari-lookalikes/private-starts/comparisons.csv) comparisons directly, retaining the original visit names. I compared each return against both starts using four equal flags, then required both earlier columns to be starts for the chronological subset. The totals agree with V5. The candidates had identical four-flag patterns on 7/16 and 4/6 retrospective queries. On all 22, the address matched only the genuine start. Using address would reveal the setup. A complete repeat still allows a tie.

## Synthetic checks

Each example has its own fabricated readings. No catalog value supplies the challenger. The public [input list](../../../ops/v6/report.py) is fixed, and the release validates the complete canonical data, each set of cases and each paired transition before embedding.

| Scenario | Observed behavior of the software | Interpretation of this example only |
| --- | --- | --- |
| Android stable split | C4 selects 3/15 correctly, C4M 15/15. All ten split pairs have both returns uniquely correct. | Exercises the replication branch. Actual recommendation stays `simulation_only`. |
| Android hidden harm | Correct returns rise from 3 to 13. Two private removals newly select a rival. | `do_not_advance` despite a net gain of ten |
| Missing rival | Baseline complete, only 47/48 enhanced positions comparable. B01-P abstains with missing rival evidence. | Inconclusive |
| Interruption | 5/48 positions eligible. One private return remains eligible. Every missing position stays in the output. | Inconclusive |
| Unstable split | 15/15 enhanced singletons, 0/15 correct private returns, all three former correct controls lost | `do_not_advance` |
| Android all tied | Neither rule selects a unique return. | `do_not_advance` |
| Safari normal display drift | Resolution changes on 6/6 private returns with depth stable. Dropping display produces ties, and a sole paired rival can be selected wrongly. | Exploratory only |
| Safari private all tied | All six return searches tie. | Exploratory only |

The stable example has one correct and four unknown for C4 and FS4 separately in **each** five-reference fold. C4M selects five in each. The three training sets overlap. This supplies no evidence for a real fit. The [seeded regression](../../../tests/test_v6_matchers.py) checks 500 small panels with seed `20261231` against direct enumeration of completeness, class sizes, chronology, exact decisions and transition counts. The tests include missing components, duplicated readings, shuffled queries and positive-evidence and margin boundaries. The [coordinator tests](../../../tests/test_v6_evaluation.py) check fold membership, blinded inputs, metadata invariance, seven pair classes and a third rival defeating an apparent split.

In a separate software check I varied artificial display and major classes, shuffled the input and used seed `61231` for 160 complete Android panels. I counted equal candidates directly for each of the 15 private returns, 15 removals and three withheld queries. The two selections agreed with the evaluator on every one of the 5,280 paired searches. An independent application of the decision table agreed in all 160 cases, including 103 negative, 44 inconclusive and 13 favorable illustrations. These counts depend on how the examples were generated. They do not estimate rates in the lab.

For FS4 I also generated 500 artificial training sets of ten pairs, using seed `1322026` and missingness levels of 0%, 7%, 18% and 35%. I applied weights of 1 and 1/9 directly to the enumerated comparisons before smoothing. All fitted fractions matched. An independent ranking calculation agreed on the winner or abstention reason in 3,000 five-reference searches, covering insufficient evidence, ties, threshold, margin and unique selections. This is a software check only.

## Feedback that changed the implementation

| Reproduced problem or failure case | Change and check |
| --- | --- |
| Removing one or all 4,605 unseen inputs or predictions can leave a favorable-looking legacy denominator. | Require exact input, request and prediction ID sets in each replay. Explicitly submitted abstentions remain distinct. V6 never calls legacy qualification. |
| A V5 network prerequisite could be absent until later evidence. | Mark controlled network endpoints unmeasured at preflight. A V6 visit has no address field. |
| A net improvement can conceal new wrong selections. Missing major evidence can hide an equal rival. | Keep all C4 hits, abstain for missing rival evidence, compare the same query IDs and flag each new wrong link. Filter already sealed decisions for both time bands. |
| FS4 counted complete C4 keys even when a partial rival was scorable or the fit was unavailable. Changing from an Android fold to Safari could silently switch to the full gallery. | Count rivals using the same three fitted-group rule as scoring. A field-by-field comparison of the public data changed only five readable counts in the interrupted example from two to zero. Predictions stayed identical. Keep an incompatible replay visibly empty until the reader chooses another. |
| Two readings could trade places while preserving receipts and totals. | A record signature binds the evidence, time, quality, consent, ticket and receipt. Swapped rows fail import. A separate public-release check rejects swaps with unchanged totals. |
| A late limited-visibility confirmation could allow storage that appeared during the prompt. A restored screen could retain cleanup state. | Inspect again after confirmation, preserve any unavailable check, and reset choices, proof and ownership on restoration. [Collector tests](../../../test/v6-collector.test.ts) and [browser tests](../../../test/v6-visit.spec.ts) cover cancellation during import and POST. |
| A pause could strand an outstanding receipt. A missing local-to-D1 transfer could prevent a safe abort. | Permit reconciliation and cleanup under pause. An unverified initial issue can be recorded directly as revoked. A previously verified ticket missing from the export still blocks. [Operator tests](../../../tests/test_v6_operator.py) also cover stale records, withdrawal, manual entry and restore. |
| Withdrawing B01 during a lost B05 confirmation initially allowed deletion before B05 was reconciled. | Erase B01's local evidence immediately and stop new tickets. Keep B05's receipt and import checks in place. Rehearsals cover every handoff from launch through cleanup and a withdrawal of the active booking itself. |
| A terminal could truncate an audit cell at its normal line limit. | A pseudo-terminal test transfers 15,000 bytes without echo, checks exact length and verifies terminal restoration. A separate test checks masked ticket display. |
| An early dry run picked up unrelated build assets alongside the module. | Keep the deployable module in a separate folder. Compare the dry-run module to both independent builds. Apply the real migration to an isolated local D1 database. |

## Checkpoint review

**31 December 2026 UTC, before the first booking.** The follow-up covers staging a separate V6 intake and checking the B01/B05 procedure. These two bookings contain six of the 48 planned Android positions. No replacements, repeated attempts or early comparisons are permitted. The order, optional choices, timing, exclusions, search pools and feature decision are unchanged. Stop before B02 for a review of the actual procedures and the authorization to continue.

| Failing example | Revised check |
| --- | --- |
| An independent operator rehearsal obtained five zero counts from a different empty database. The original still had three rows in each of the five tables. | Pin a fresh, empty intake before issuing. Bind ticket checks to its installation. After a verified issue, require the deletion cycle to change on that installation as well as all five counts to reach zero. |
| Replaying an old issue could restore a deleted ticket. Starting revocation could leave an earlier proof and code usable. | Guard statements with the installation and cycle. Hide the code and replace the proof before handing over a revocation. Reconcile any redemption that won the race. |
| A mistyped displayed receipt could be reclassified as lost. Two entirely missing bookings could be attested as a tested procedure. | A mismatch survives restart and requires the correct confirmation. Require at least one complete cleared S/R/P sequence plus manual review for continuation. The optional Android major has no bearing on this check. |
| Device Info can be recorded as a major alone on Android. A valid simulated `15` was rejected at launch and excluded at analysis. | Use one validation rule at both stages and preserve the exact version supplied. iOS still requires a minor. Overlong, malformed and wrong-major versions fail. |
| The dashboard inserted indentation into the module, changing its length from 28,822 to 54,286 characters. A release tag alone missed an added byte in a test stylesheet. | Deliver a single-line module, compare its full digest before publication and run the [public verifier](../../../ops/verify-v6.mjs) after staging. Tests also reject unexpected cookies, a wrong script type and an exposed legacy route. |
| The local example build overwrote two stand-in release files. A concurrent policy edit stopped a synthetic booking at the next issue. | Build examples with `--stdout-only` and check the staged files before and after. Freeze the operator sources too. The lifecycle test passed when rerun without changes. |

The [HTTP rehearsal](../../../test/v6-lifecycle.test.ts) runs B01 and B05 with six invented visits and two lost reload confirmations. It checks that a second empty database cannot clear the original, checks all five counts after each deletion, blocks B02 before review and closes incomplete. The [operator tests](../../../tests/test_v6_operator.py) cover interrupted transfers, mismatches and old statements. The separate walkthrough exits after import and recovers from durable storage. These are local software checks. A restored copy can preserve the same identifiers. The operator must still check the actual database and cannot verify provider recovery copies with this procedure.

A separate local rehearsal used an encrypted temporary volume. With invented inputs, the manual handoff rejected a different slot and a malformed receipt, allowed a stop before confirmation and reconciled three matching receipts. After import and removal, the volume was unmounted and reopened. The private ledger resumed at B05-S with zero outstanding tickets. The disposable volume was then removed. This exercise did not use the Live controls or prove human entry on a phone.

**Hosted setup.** The dedicated D1 database initially contained none of the V6 objects. All six table definitions and the deletion trigger matched the local migration on readback. Foreign key enforcement was on. The installation row was present and the five study counts were zero. These are setup counts. There has been no deletion of study records. The operator console returned a test-only 16,457-character JSON value intact.

The new Worker uses the 1 December 2026 compatibility date and the dedicated D1 binding. Production logs, traces and preview URLs were off. Two builds, the Wrangler dry run and the full 28,949-byte dashboard selection agreed. After publication, all four public files matched the stamped release exactly. Nine excluded requests returned 404 and both POST-only endpoints returned 405 to GET. Header checks passed. The hosted release is separate from the example below.

| Hosted artifact | SHA-256 |
| --- | --- |
| Transferred Worker module | `7e6743ff6c70de6bafc7548416af9e6646303bff9f765443d7cd0ca6e2c616f4` |
| Embedded build ID | `fb4e0f4d9f12647b0fb09d5da39cd9314d4bd41e9cecb4125255d6f6e1827928` |

**Checkpoint disposition.** Both scheduled models were listed at preflight. The supervised run is `not_run`. No tickets, subject choices or study observations entered the intake. Availability in a catalog does not prove successful allocation or private mode. Require the operator to supervise native controls, transfer each code and receipt privately and confirm a fresh choice at each visit. The five empty counts above cannot attest to cleanup of a real booking.

## Source and release integrity

The implementation started on `study-labels` at `0abc32ae81d50604a328d3ed42e351a298a2e84f`. The working tree already had changes to `.gitignore` and `README.md` plus untracked `AGENTS.md`, `check` and `docs/feedback.md`. The local feedback instructions, check script, browser links and earlier edits were preserved. V1–V5 source, expected release hashes and the prior deployment are unchanged.

The early `./check` baseline passed type checking, 39 Python tests and 26 Vitest tests plus all four byte comparisons. The old lab module digest was reproduced before and after implementation. The [13 control pins](../../../ops/v5/protocol.py), [V5 policy](../../../ops/v5/wave.py) and [public release gate](../../../ops/v5/report.py) remain in place.

| Reproduced control | SHA-256 |
| --- | --- |
| V4 lab Worker | `7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f` |
| V5 local pilot asset manifest | `46a606ccfaf33b157593e2c6a50dce836c4b94affeae4084579fb5b0bafb7a4b` |
| V4 offline HTML | `a26e2d413cf43de13bd97192a8da0655bcc82e22c2ba85d84f3f01cb7dcdf779` |
| V5 offline HTML | `9dd30fda3eeb11f393ee455837007d19ca518f234db10d31f45de5c69620da25` |
| V5 challenge sheet | `34ca954eae9a0f771c224e57771c92f860145bff6d93ddd3e42a59506012e551` |
| V5 pilot sheet | `9b5aa4fe7d8c3315e1b7684d57905b2c3c8ba71d275979ea9b5d5f4a55e529b6` |

The V6 build ID covers the unstamped module and the migration hash. The module digest covers the finished stamped bytes, including the example host. A separately authorized host requires its own build, pin and verification. The local-only dry run used `fieldbook-v6.example.workers.dev` as an embedded string. The final module matched both bundler runs and the Wrangler output exactly. The revised migration created six strict tables. Five hold short-lived study rows. The single metadata row in the sixth identifies this installation and its deletion cycle.

| V6 artifact | SHA-256 |
| --- | --- |
| Example Worker module | `1c6c639231102a58e91acdb041cbad30fa7ce6dfa797d3830fd718b216b915a5` |
| Embedded build ID | `fb03709d10152e90bb79d67aa5c7fe6168beb4c603cb62a0461fc84bdb55abf9` |
| Migration | `f662d96c51ad6edd26430b9710e3c6a4e0d542081fa4afa51e0deb7372c14911` |
| Canonical historical replay | `e46999eb76bc18e3633b17518aa835f55e6a1dc333077ff8fdbb78207ebcab2d` |
| Canonical public input | `46e1fa10b250ea44ad07f5abc1e953191c68f58348b31e9252c35217197bf94e` |
| Standalone HTML | `7848697a607a3926e3e186d7a04c81628fe08fb4be8c1739fbc2f0f191ca2f5b` |
| Android manifest | `f63135c62b55abe5ec41ca562362932be7e1234c8077dd8b4328fcf6771b2b89` |
| Safari normal manifest | `d0859fa4e33ae649452d114adec365fcda464a902f64678e54fea1215f1c4381` |
| Safari private manifest | `36ee9d8723b5227a464f5f15a78dba435b2e5aa838c199c880a96054cf499e82` |
| Android analysis and operator policy | `ec64d9e11ab1198f911f5b926306b342adf5a5c0f3c41f99616f9fbae21e8399` |
| Safari normal analysis and operator policy | `39643e9d6d1682161985cd0baa3cd0c50e965530cd933b623c4e1c5fcb17a92a` |
| Safari private analysis and operator policy | `1cf1112b61289468b2067dbbc8e39c3c323fdc97dff8d81cefd3a19ee997f299` |

## Changed files

The following groups list the V6 additions. Each filename is relative to the directory in the first column.

| Directory | Files |
| --- | --- |
| Repository root | `playwright.v6.config.ts`, `wrangler.v6.jsonc` |
| `configs/v6/` | `schedule.json`, `android.json`, `safari-normal.json`, `safari-private.json` |
| `fixtures/v6/` | `scenarios.json` |
| `study/v6/` | `__init__.py`, `types.py`, `history.py`, `exact.py`, `weighted.py`, `folds.py`, `metrics.py`, `decision.py`, `evaluate.py` |
| `ops/` | `build-v6.mjs`, `bundle-v6.mjs`, `verify-v6.mjs`, `print-v6.mjs`, `check-v6` |
| `ops/v6/` | `__init__.py`, `__main__.py`, `protocol.py`, `rehearsal.py`, `adjudicate.py`, `ledger.py`, `intake.py`, `storage.py`, `cleanup.py`, `console.py`, `demo.py`, `packet.py`, `packet.css`, `report.py`, `report.html`, `report.css`, `report.js` |
| `web/v6/` | `index.html`, `visit.css`, `main.ts`, `types.ts`, `preflight.ts`, `collect.ts`, `measure.ts` |
| `worker/v6/` | `index.ts`, `store.ts`, `validate.ts`, `migrations/0001.sql` |
| `tests/` | `test_v6_history.py`, `test_v6_matchers.py`, `test_v6_evaluation.py`, `test_v6_operator.py`, `test_v6_report.py` |
| `test/` | `v6-collector.test.ts`, `v6-worker.test.ts`, `v6-lifecycle.test.ts`, `v6-visit.spec.ts`, `v6-report.spec.ts` |
| `docs/study/v6/` | `README.md`, `verification.md`, `android.csv`, `android.html`, `safari-normal.csv`, `safari-normal.html`, `safari-private.csv`, `safari-private.html` |
| `output/` | `v6.html`, `pdf/v6-android.pdf`, `pdf/v6-safari-normal.pdf`, `pdf/v6-safari-private.pdf` |

The inventory covers 71 new V6 files. I also added V6 ignore entries in `.gitignore`, a navigation entry in `README.md` and lessons on paired changes, cleanup and deployment in `docs/feedback.md`. Ignored builds are reproducible. Keep real operator directories and private exports outside the tree.

## Reproduce

I used the installed lockfile dependencies on Linux with Python 3.14.10 and a second focused run on Python 3.12.14, Node 24.22.3, npm 11.6.2, Git 2.56.0, TypeScript 5.9.3, Vite 8.4.6, Vitest 4.1.12, Playwright 1.66.1, Chromium 159.0.8154.112 and the local WebKit revision 2413. Wrangler 4.177.0 and Miniflare 5.20261217.1 ran against local test data only. I used an isolated npm CLI after the runtime restart. No dependency update was needed.

From the repository root, install with `npm ci` only if dependencies are missing. Use installed Playwright engines, the two documented executable overrides, or the local `.check-browsers` symlinks with the check scripts. The following are overlapping runs. Keep lifecycle and browser runs sequential.

```bash
set -euo pipefail
export WRANGLER_SEND_METRICS=false WRANGLER_SEND_ERROR_REPORTS=false
export CLOUDFLARE_CF_FETCH_ENABLED=false PYTHONDONTWRITEBYTECODE=1
./check
./check --full
./ops/check-v6
```

The focused check validates the fixed public files, frozen lab and pilot digests, local dry run, migration and both browser engines. It builds the example in a temporary directory and checks that a staged V6 module and release record retain their digests. For individual commands use the [public CLI examples](README.md#run-locally) and these checks. The explicit browser commands below use local overrides when set.

```bash
if [[ -x .check-browsers/chromium ]]; then
  export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="$(realpath .check-browsers/chromium)"
fi
if [[ -x .check-browsers/webkit ]]; then
  export PLAYWRIGHT_WEBKIT_EXECUTABLE_PATH="$(realpath .check-browsers/webkit)"
fi
node_modules/.bin/tsc --noEmit
npm test
python3 -m unittest discover -s tests
node ops/build-lab.mjs
node ops/bundle-lab.mjs fieldbook-q7.nika-tchighladze.workers.dev | sha256sum
(cd dist && export LC_ALL=C && sha256sum assets/* index.html | sha256sum)
python3 -m ops.v4 --html | cmp output/v4.html -
python3 -m ops.v5 report | cmp output/v5.html -
python3 -m ops.v5 packet --study challenge | cmp docs/study/v5/challenge.html -
python3 -m ops.v5 packet --study pilot | cmp docs/study/v5/pilot.html -
(
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  node ops/bundle-v6.mjs fieldbook-v6.example.workers.dev --stdout-only > "$tmp/worker.mjs"
  sha256sum "$tmp/worker.mjs"
  node_modules/.bin/wrangler deploy "$tmp/worker.mjs" --config wrangler.v6.jsonc --dry-run --outdir "$tmp/out"
  cmp "$tmp/worker.mjs" "$tmp/out/worker.mjs"
)
python3 -m ops.v6 replay
python3 -m ops.v6 report | cmp output/v6.html -
python3 - <<'PY'
from ops.v6.protocol import PANELS, policy
for panel in PANELS:
    print(panel, policy(panel))
PY
for panel in android safari-normal safari-private; do
  python3 -m ops.v6 schedule --panel "$panel" | cmp "docs/study/v6/$panel.csv" -
  python3 -m ops.v6 packet --panel "$panel" | cmp "docs/study/v6/$panel.html" -
  python3 -m ops.v6 manifest --panel "$panel" | cmp "configs/v6/$panel.json" -
done
node_modules/.bin/playwright test --workers=2
node_modules/.bin/playwright test -c playwright.v3.config.ts
node_modules/.bin/playwright test -c playwright.v5.config.ts
node_modules/.bin/playwright test -c playwright.v6.config.ts
git diff --check
git status --short
```

To regenerate the three A4 copies, run `node ops/print-v6.mjs`. It prints the fixed HTML without network access or page scripting. Chromium can vary PDF metadata on regeneration. Byte comparisons apply to the manifests, CSVs, HTML and bundled JavaScript. I rendered the sheets and checked the extracted text against each manifest. Android has six pages and 48 distinct positions. SN and SP have two pages and 18 positions each. All IDs appear exactly once, with the closing instructions on every page.

I also verified the private console's release reader against a separately staged, local-only bundle with a different placeholder hostname. It checked the module, release stamp and schema without issuing tickets or contacting a remote host.

## Verification results

The following runs overlap. Each row reports its own test count. TypeScript checking passed for the web, Worker, test and Playwright configuration files.

| Local suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| `./check` · Python | 39 | 0 | 0 |
| `./check` · Vitest | 26 | 0 | 0 |
| `./check --full` · Python 3.14 discovery | 512 | 0 | 0 |
| `./check --full` · Vitest, 13 files | 178 | 0 | 0 |
| `./check --full` · Chromium | 111 | 0 | 0 |
| `./check --full` · V3 WebKit | 45 | 0 | 0 |
| `./check --full` · V5 WebKit | 9 | 0 | 0 |
| `npm test` · Vitest, 13 files | 178 | 0 | 0 |
| V3 Playwright configuration · 45 Chromium, 45 WebKit | 90 | 0 | 0 |
| V5 Playwright configuration · 9 Chromium, 9 WebKit | 18 | 0 | 0 |
| V6 Python 3.12 discovery | 70 | 0 | 0 |
| `./ops/check-v6` · Python 3.14 | 70 | 0 | 0 |
| `./ops/check-v6` · Vitest, 3 files | 39 | 0 | 0 |
| `./ops/check-v6` · 13 Chromium, 13 WebKit | 26 | 0 | 0 |

All local suites completed. Node reported a console color setting warning during Playwright. It did not affect the tests. I checked keyboard controls and layout at 320, 390, 768 and 1360 pixels, inspected the corrected fold and empty replay, and verified the report works offline. All 84 visits occur in manifest order in the A4 copies. I found no PDF attachments or annotations and no operator bindings or schedule labels in the participant assets. The generation checks, local D1 migration, dry run, link and whitespace checks passed.

## Decision and next check

**Keep matching offline.** The existing Android enrollment evidence cannot establish return stability. The catalog counterfactual fails the no-new-wrong condition in its own removal example. The synthetic examples demonstrate that the software can distinguish this case from a useful split. None settles the Android feature question on a real booking.

The supervised panels remain `not_run`. The follow-up is limited to the Android operational checkpoint. Verify the hosted release, supervised manual access and the tester’s choice independently for each visit. Follow the [operator procedure](README.md#private-console) and stop at the B01/B05 operational checkpoint before any further booking. The first accepted readings remain in the panel.

I would recommend replication only if a complete, informative 48-position Android panel shows a repeated split with both returns uniquely correct against all 15 anchors, a net gain in correct selections, no lost correct selections and zero new wrong links across the three primary searches. Preserve every residual error even then. The four original field conditions and new-browser rate require separate evidence. Production qualification stays blocked and serving stays disabled.
