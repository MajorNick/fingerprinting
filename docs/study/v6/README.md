# Fieldbook V6 · One booking at a time

[Assisted Android results and replication](results.md) · [Offline Android diagnostics](android-diagnostics.md) · [Offline replay and simulations](../../../output/v6.html) · [Local readiness review](readiness.md) · [Previous verification](verification.md) · [Private console](#private-console) · [Recovery and rollback](#recovery-and-rollback)

**1 January 2027 UTC · Assisted Android studies retired.** The first checkpoint failed. A separate diagnostic passed. The first full study met the criterion for replication with 48/48 eligible visits. The replication was inconclusive at 47/48. The [field results](results.md) explain the assisted procedure and its limits. Neither Safari panel has run.

The offline report uses historical data and synthetic examples. Its `not_run` entries describe the original manual panels. Assisted results stay separate. Before any separately authorized run, verify the source, staged module and hosted assets together. Start with a fresh policy and never switch policy during a study. Every result keeps `qualification="blocked"` and `serving_enabled=false`.

## Run locally

Use the [project setup](../../../README.md#start-here) with Python 3.12+, Node 24, the locked dependencies and local Playwright engines. Run commands from the project root. Only Python is needed for the public outputs and the disposable walkthrough.

```bash
python3 -m ops.v6 --help
python3 -m ops.v6 replay
python3 -m ops.v6 schedule --panel android
python3 -m ops.v6 schedule --panel safari-normal
python3 -m ops.v6 schedule --panel safari-private
python3 -m ops.v6 rehearse --panel android --scenario complete
python3 -m ops.v6 rehearse --panel android --scenario hidden-harm
python3 -m ops.v6 rehearse --panel android --scenario three-symbol
python3 -m ops.v6 rehearse --panel android --scenario reduced-gallery
python3 -m ops.v6 rehearse --panel android --scenario retained-errors
python3 -m ops.v6 diagnose --scenario hidden-harm
python3 -m ops.v6 rehearse --panel android --scenario missing-rival
python3 -m ops.v6 rehearse --panel android --scenario interrupted
python3 -m ops.v6 rehearse --panel android --scenario unstable
python3 -m ops.v6 rehearse --panel android --scenario all-tied
python3 -m ops.v6 rehearse --panel safari-normal --scenario display-drift
python3 -m ops.v6 rehearse --panel safari-private --scenario all-tied
python3 -m ops.v6 walkthrough
python3 -m ops.v6 report | cmp output/v6.html -
./ops/check-v6
```

Open [the HTML file](../../../output/v6.html) directly in a browser. It contains all its data and makes no network requests. The walkthrough creates an isolated SQLite intake and a temporary operator ledger, imports three invented receipts, deliberately exits the child process, reopens the booking and verifies five zero counts. It retires that temporary ledger. The public commands do not search for a real operator directory.

The historical HTML keeps the manual panels at `not_run`. Read the [separate assisted results](results.md) for field evidence. The `diagnose` command prints a separate report from invented observations. See the [fixed searches and interpretation rules](android-diagnostics.md#frozen-diagnostic-searches) before considering any new panel.

## Fixed protocol before any new collection

**Question.** When two selected starts agree on the four control groups, can the reported Android major separate them and still allow each private return to select its own start uniquely? Which components change on reload or private return? Can partial agreement recover a choice without introducing wrong ones? Safari separately tests mode, display drift and ties among similar models.

**Unit.** One continuous, supervised BrowserStack Live booking of a listed configuration. The same operator observes continuity. A reload is a control within that booking. A search is one query against its assigned gallery. Rival pairs, folds and multiple searches of one query are dependent. Do not combine modes, keys, studies or releases. A fresh cookie, different configuration or missing reference cannot establish a new physical browser.

| Panel | Bookings | Fixed positions | Schedule | Print | Manifest |
| --- | ---: | --- | --- | --- | --- |
| Android Chrome | 18 | 15 starts, 15 reloads, 15 private returns, 3 withheld probes | [CSV](android.csv) | [HTML](android.html) · [A4](../../../output/pdf/v6-android.pdf) | [Android](../../../configs/v6/android.json) |
| Safari normal start (SN) | 6 | 6 starts, 6 reloads, 6 private returns | [CSV](safari-normal.csv) | [HTML](safari-normal.html) · [A4](../../../output/pdf/v6-safari-normal.pdf) | [SN](../../../configs/v6/safari-normal.json) |
| Safari private start (SP) | 6 | 6 starts, 6 reloads, 6 private returns | [CSV](safari-private.csv) | [HTML](safari-private.html) · [A4](../../../output/pdf/v6-safari-private.pdf) | [SP](../../../configs/v6/safari-private.json) |

These are 30 planned bookings and 84 positions. Use [the fixed order](../../../configs/v6/schedule.json). Do not replace an unavailable model or repeat an attempted measurement. Record a corrected launch only before measurement, on the assigned configuration, preserving the original failure. Log declines, interrupted bookings, unsupported checks, technical failures, exclusions and all unattempted positions. Availability cannot change the denominator.

**Timing.** Use the intake server’s acceptance time in whole seconds. The strict rule is `S < R < P` and `30 ≤ P − S ≤ 600` seconds. Report 30–299 and 300–600 seconds separately. Unbanded returns remain visible. A missing reload permits a partial start/return diagnostic. A tied server clock cannot prove strict order. Interrupted sessions, new allocations, unverified mode, failed teardown and off-window returns cannot establish continuous private returns. A calibration, rehearsal or idle session never fills a field cell.

**Stopping.** Keep the first readings for B01 and B05. Review the operation before booking three. Stop issuing on uncertain delivery, inconsistent evidence, a common infrastructure failure, repeated private restrictions or unverified cleanup. Do not inspect comparisons until closure. Stop at the fixed last position or earlier if the panel cannot finish and be cleared by its deadline. End incomplete after reconciliation. Withdrawals stop collection, invalidate results and require scoped cleanup. The earliest applicable deletion deadline wins, with an absolute limit of 48 hours after `prepare`.

### First two Android bookings

The operational question is whether one operator can complete the full procedure on a scheduled phone, verify delivery and remove the active records before proceeding. Count B01 and B05 separately, with one normal start, one reload and one private return per booking. Keep all six positions in the denominator, including refusals, failures and unattempted visits. Verify the model **and** Android major before launching. Identical model names can occur on more than one release.

Require at least one cleared, continuous S/R/P sequence within the timing rule and an operator review of both bookings. Resolve all issued tickets, account for every exception and verify closure, catalog return and cleanup before continuing. A limited diagnostic can demonstrate the procedure without qualifying as a primary observation. Opting out of the Android hint is always permitted. Stop before B02. A successful operational check alone cannot support the feature decision.

The full feature comparison still needs 6/6 strict core readings **and** 6/6 strict enhanced readings in order here, followed by 42/42 more. A single missing or declined reading can make the comparison impossible. Respect the choice, keep the first disposition and never request another opt-in for that position. Do not inspect matches at this checkpoint.

### What counts as progress

* C4 requires exact equality on platform/vendor, sorted resolution/depth, touch/processor count and ordered lower-case languages/time zone. Each pair is one group. There is no drawing or network feature. Missing components do not agree. The frozen exact index and a separate enumeration must concur.
* C4M starts from **all** matching C4 candidates. Require a reported, opted-in Android major on the query and every C4 match. Abstain for missing rival evidence before counting survivors. Select only one equal candidate. A catalog release never fills in a missing reading. See [the optional API](https://developer.mozilla.org/en-US/docs/Web/API/NavigatorUAData/getHighEntropyValues).
* Compare S→R and S→P by component and group, with same, different and unavailable counts. Divide repeated readings by both planned and comparable comparisons. Flag each component changing alone. The enrollment ceiling assumes perfect repetition and tie rejection. It is undefined for an incomplete pool.
* Keep the full retrospective gallery (15 or 6), strictly earlier starts, private returns without their own start, and start-only removal separate. Record actual, intended and readable pool sizes. The first one-reference search says little about discrimination. Use all 15 earlier Android anchors for the three private-only probes. One selection with the genuine reference absent is one error per search.
* Score each fixed five-anchor Android fold and its one withheld probe separately. For FS4, fit only the other ten starts with their own private returns. A query contributes one same pair of weight 1 and nine different-model pairs of weight 1/9. Smooth each binary outcome with one added count. Ignore missing comparisons and groups with no support in either class. Use the product of the four group likelihood ratios. Require every intended rival, three jointly usable groups per rival, at least two scorable candidates, a unique maximum of at least 3, positive log evidence and a lead ratio of at least 2. These are ranking rules. Do not tune them or interpret them as probabilities.
* Safari uses C4 and a diagnostic C3 without display. Show each different or unavailable component, ties and new wrong links. Search both members of each fixed pair, the rival alone and the second return against both earlier starts. No Safari model fit or Android hint. Keep actual minor versions visible in the private review.

Each of the [ten old collisions](../../../configs/v6/android.json) receives the first applicable classification.

| Order | Classification | Condition |
| ---: | --- | --- |
| 1 | `baseline_incomplete` | Either start lacks a verified C4 key. |
| 2 | `already_separate` | C4 starts differ. The major earns no credit. |
| 3 | `major_unavailable` | Matching starts lack at least one major. |
| 4 | `still_tied` | Matching starts have the same major. |
| 5 | `split_return_unverified` | Starts split, but a private return lacks comparable, eligible C4M evidence. |
| 6 | `split_unstable` | Both enhanced returns are complete, but at least one fails to repeat its own start. |
| 7 | `split_and_repeated` | Both complete enhanced keys repeat after a split. |

Report the ten-pair denominator and the assessable subset (rows 4, 6 and 7). Check both members of every successful pair against the **entire** pool. A third rival can force a tie. Review the former singletons B02, B03 and B09, new collisions and all 15 private returns. Report changes on shared query IDs, including a different wrong rival, lost coverage, abstentions and every residual wrong link. Undefined rates stay null.

**Query coverage and full comparisons.** For every method and scope, keep the planned query IDs. Count comparable queries separately from those compared with every intended reference. A complete comparison needs a comparable query and a resolved, nonempty pool with every intended start present and readable by that method. Report choices against reduced pools separately, including every wrong link. A missing query timestamp leaves the chronological pool unresolved. Retain its planned size and never score an empty pool as complete. With no complete comparisons, full-pool accuracy is undefined.

**Decision order.** Integrity, receipt or cleanup conflicts block analysis. Incomplete primary evidence or no assessable collision is inconclusive. Replication requires all 48 strict C4 and major readings, at least one split-and-repeated pair with both correct in the full gallery, more correct full-pool selections, none lost, and zero new wrong selections in the full, removal and withheld searches. Any complete informative panel that misses a condition gets `do_not_advance`. The best possible result is `replicate_feature`. FS4 and Safari remain exploratory. Synthetic decisions are illustrations only.

For each search, report how many wrong choices each method made, how many arose or disappeared after switching methods and every wrong choice remaining under C4M. Zero **new** wrong choices can coexist with repeated false links. A replication decision calls for another experiment.

The original four goals exceed 90% correct separately for normal/private starts crossed with unchanged/changed public address. The genuinely new-browser goal is less than 0.1% linked. Those rates, physical-device accuracy, controlled network change, same-model handset discrimination and long-term persistence remain unmeasured. The [V5 field protocol](../v5.md) has separate controls and is unchanged.

## Private console

### Prerequisites for an authorized panel

Use only BrowserStack Live Desktop & Mobile with one operator and **one active booking**. No SIM, recording, visitor traffic, phone sign-in, location changes, parallel bookings or automated Live controls. Verify the actual catalog and idle policy in the dashboard before starting. [BrowserStack’s timeout table](https://www.browserstack.com/docs/live/set-idle-timeout) lists 5 and 10 minutes on Desktop & Mobile. [Multi-device access](https://www.browserstack.com/docs/live/multi-device-testing) requires Team Pro or above. Do not work around idle limits. [SIM access](https://www.browserstack.com/docs/live/device-settings/sim) does not provide a mobile data path. No subscription upgrade is required.

Obtain explicit authorization for hosting, the specified supervised panel and its scoped cleanup. Confirm the test notice, the ability to withdraw, a working deletion procedure, clock agreement and a deadline that leaves time for cleanup. Verify every test subject’s consent separately. Do not use this exercise for ordinary visitors. Do not extend V1 or point any V6 command at the existing lab.

1. Reserve a **dedicated** trusted HTTPS Worker hostname and empty D1 database for one panel. [Self-signed testing](https://www.browserstack.com/docs/live/self-signed-certificates) has exclusions including Vivo and Oppo. Keep the old deployment and its secrets untouched. The example hostname in [the verification record](verification.md) is a local build input only. The private console refuses it and the earlier lab host.
2. Stage the authorized Worker in a separate administrative configuration outside this tree. Copy [the V6 configuration](../../../wrangler.v6.jsonc) as a reference. Bind only `V6_DB` to the new database. Apply [0001.sql](../../../worker/v6/migrations/0001.sql) once there. Use the exact unbundled module and actual hostname, a compatible Worker date, no preview URLs, no public operator pages and no analytics or request logging. Confirm the actual [Worker logging settings](https://developers.cloudflare.com/workers/observability/logs/workers-logs/). The repository configuration is local-only with placeholder bindings. It supplies no remote target or credentials.
3. On an encrypted, unsynced operator volume outside the repository, select a **new** directory path. Keep the printed sheet blank until needed. Open a private local terminal without session recording, shell tracing, screen sharing or clipboard history. Disable clipboard sharing with the test device. Do not use screenshots. Keep the ledger, any annotated sheet, console results and private analysis out of source control. Use an independent directory and fresh key for each panel.

After authorization, build for the real reserved host. Enter its hostname without a scheme.

```bash
umask 077
read -r -p 'Dedicated V6 workers.dev hostname > ' V6_HOST
node ops/build-v6.mjs
node ops/bundle-v6.mjs "$V6_HOST" | sha256sum
sha256sum dist-v6/module/worker.mjs worker/v6/migrations/0001.sql
```

Use the authorized publishing process for the exact single-line `dist-v6/module/worker.mjs`. Compare the transferred module’s SHA-256 before publication. An editor can change whitespace inside embedded strings. With the new host serving the module, run the following read-only check. It rebuilds in memory, checks the staged files first, then makes 15 HTTPS GET requests to the dedicated host. It checks all four participant files byte for byte, their media types, policy headers, excluded routes and the two POST-only endpoints. It cannot verify secrets, database contents, provider retention or device eligibility.

```bash
node ops/verify-v6.mjs "$V6_HOST"
```

Resolve any failure before proceeding. Confirm the operator is ready for manual entry first. The following prompt requests an unused absolute directory. `prepare` asks separately for the HTTPS origin, including `https://` and without a trailing slash.

**Register the procedure before the first visit.** Enter `manual` and `fresh` for this protocol. Software-operated controls are `assisted`. An assisted run must record `fresh` or `standing` according to its own separately authorized procedure. These labels describe how the run is conducted. They grant no permission to operate a phone, substitute a choice or collect readings. Stop if the actual procedure differs from the declaration.

```bash
read -r -p 'New private folder on encrypted media > ' FIELDBOOK_V6_HOME
export FIELDBOOK_V6_HOME
mkdir -m 700 -- "$FIELDBOOK_V6_HOME"
python3 -m ops.v6 prepare
python3 -m ops.v6 status
python3 -m ops.v6 sql --kind audit
# Run the new operation.sql on the dedicated D1 database.
# Supply the single snapshot cell at the hidden prompt.
python3 -m ops.v6 verify-intake
python3 -m ops.v6 status
python3 -m ops.v6 bindings
```

Avoid rebuilding over a staged release. Use `--stdout-only` for a disposable comparison. The focused `./ops/check-v6` uses this option and checks that the staged release remains unchanged. Keep the exact operator source and release unchanged through retirement. Save the build, schema, schedule and policy digests in the authorized local record. `prepare` checks the module and schema, freezes the schedule and analysis policy, and generates a random panel alias, secret and public nonce. The 48-hour clock starts now. Supply an earlier Unix deadline if needed. The folder must be mode 0700. The program owns its reserved 0600 files and rejects additional files and links.

Check the generated run label, revision, procedure digest, operation and choice procedure in `status`. The [registration](../../../ops/v6/procedure.py) binds the planned positions and comparison definitions before intake. Keep the registration with both private reports and separate every run and procedure in any approved aggregate release. A missing or mismatched declaration blocks collection and scoring. Use the original operator release for any existing panel. Never retrofit a registration.

In `setup`, check the database name and its binding in the dashboard. Execute the current file from the private folder in the [D1 console](https://developers.cloudflare.com/d1/get-started/). The initial audit must find all five study tables empty. A sixth table, `v6_intake`, holds a single installation identifier and a random value that changes on ticket deletion. The console pins both at `verify-intake` and advances to `idle`. It cannot switch databases mid-panel. If you stop before verification, `retire` discards the local preparation without a remote deletion.

Install the two values shown by `bindings` via the [dedicated Worker's secret settings](https://developers.cloudflare.com/workers/configuration/secrets/), before issuing anything. Press Enter to hide them. Keep both unchanged throughout this panel. The nonce is public on the wire. A separate keyed check covers the panel key, build and database installation. Before launch, rerun the public checks, independently compare the full `release` meta value at `/v6` with `dist-v6/release.json` and confirm the database binding, logging and preview settings. Stop if any check fails.

### One booking

1. Run `python3 -m ops.v6 status` and use only its next fixed slot. Set No SIM, check the listed browser and major, verify cookie persistence and cross-device sharing are off, leave protections unchanged. [Browser State Maintenance](https://www.browserstack.com/docs/live/productivity/browser-state-maintenance) can preserve earlier cookies. Never clear provider storage for this experiment.
2. Verify the native private interface actually opens. Close every private tab before starting. A visible menu item does not establish access. [Earlier readiness checks](../v5/browserstack-2026-12-29/results.md) found restrictions on 6/6 selected iOS 26.6 bookings. V6 keeps iOS 26 outside these comparisons. No inference about unmanaged phones follows.
3. Use `python3 -m ops.v6 begin` for a verified launch. Enter the assigned slot, actual model as displayed in the schedule including manufacturer once, browser and the exact Device Info version. For Android, record a major alone if that is all the device displays. Never add an inferred minor. For iOS, verify and include the minor. Retain any corrected launch failure (`launch`, `navigation`, `allocation`). If access, version or model fails before beginning, end the booking, confirm catalog return and run `python3 -m ops.v6 unavailable` instead. Record the actual configuration if visible. Never record a credential, name, device serial or private identifier.
4. Open the verified `/v6` URL by hand, without parameters. For each position run the [one-visit sequence](#one-visit) below. No link, query string, log, annotation or command argument may include a code or receipt.

| Step | Native control | Required visible state |
| --- | --- | --- |
| S | Normal tab on Android or SN. On SP open a new native Private tab. | All six checks empty. Create the fixed marker once, confirm readback and keep it. |
| R | Reload the same tab. Obtain a fresh choice. | Only the original V6 cookie is present. Do not replace it. Keep the normal context separate from the private visit. |
| P | Verify all private tabs are closed, then open a standalone private tab with no opener. Stay in the same booking. | Require a fresh entry and verified private mode. Record continuity and teardown. |
| H | After `freeze-gallery`, make one standalone private visit only. | No S or R. Require a fresh entry. Do not enroll. |

Use [Chrome's full Incognito closure](https://support.google.com/chrome/answer/95464?co=GENIE.Platform%3DAndroid&hl=en) or [Safari’s Private tab controls](https://support.apple.com/guide/iphone/browse-the-web-privately-iphb01fc3c85/ios). On SP finish R, remove the known marker when its control is done, close **every** Private tab, verify the empty group and open a new one. Switching groups or locking a view alone is insufficient. On normal starts retain the normal tab until its controls are complete. Verify the private entry independently.

### One visit

Each private action prompts in an interactive terminal. Programmatic tests can supply a single closed JSON object on protected stdin. The prompts for a receipt and an audit cell are hidden. Use the on-screen form and answer truthfully. Never type evidence at a shell prompt. In the following steps, every `sql` command replaces only `$FIELDBOOK_V6_HOME/operation.sql`. Open that file privately on the operator computer and execute its exact statement in the **dedicated V6 D1 console** before going on. Do not execute it against another database. Never save console history or output as a shared artifact.

1. Read `status` before issuing. For P, [check the return window](#return-window) before inviting a visit. Issue just in time, for the position shown. Execute the generated issue statement. Then generate and execute a fresh audit statement.

```bash
python3 -m ops.v6 issue
python3 -m ops.v6 sql --kind issue
# Execute operation.sql in the dedicated D1 console.
python3 -m ops.v6 sql --kind audit
# Execute the new operation.sql. Keep the single snapshot cell private.
python3 -m ops.v6 verify-issue
python3 -m ops.v6 reveal
```

Paste only the one-line JSON **value** of `snapshot` at the hidden audit prompt, without a column name or surrounding result array. The operator machine may transfer that cell between its own D1 console and local terminal. Keep the phone isolated. A proof is tied to the saved ledger generation and must be no more than 300 seconds old. Generate a fresh audit after a transition or delay. A revealed code is shown on the controlling terminal only. Press Enter to hide it. It clears automatically after at most 45 seconds, sooner at ticket expiry or the end of the P window. Expiry is at most 900 seconds from issue and never beyond the panel deadline.

2. Ask for a new choice on **every** visit. Confirm the correct notice. A mismatched notice resets all choices before storage inspection. Declining basic consent ends the visit. Declining Android major leaves the basic flow available. Type the single-use code manually. Never prompt a tester to supply missing optional evidence.
3. Before any marker write the site checks script-visible cookies, local storage, session storage, the IndexedDB database list, Cache Storage and service worker registrations/controller. Unexpected state stops the visit. Missing checks block Android normal-mode measurements. In a verified private context or on Safari, unavailable non-cookie checks can support a separately confirmed limited diagnostic. Cookie failure always blocks. Never clear and remeasure. The checks cannot see HttpOnly cookies, HTTP caches or provider-side deletion.
4. The marker is a host-only session cookie with constant value `fieldbook_v6_control=1`, path `/`, Secure and SameSite Strict. The three-second measurement budget includes module import. Blocked, missing and timed-out components keep their statuses. The Worker rekeys available tags and verifies the issued profile. A receipt confirms delivery only. A requested reading can be unavailable even when collection finishes on time. Skipping the optional reading is a valid choice. Never repeat a delivered visit.
5. After delivery, execute another audit. Open the participant receipt only for the operator to read. Enter the confirmed receipt and the observed mode, continuity and teardown at the local prompts. Reconcile **before** issuing again.

```bash
python3 -m ops.v6 sql --kind audit
# Execute the statement and use its snapshot cell below.
python3 -m ops.v6 reconcile
python3 -m ops.v6 status
```

Use `accepted` and `confirmed` for a displayed receipt. A timeout, cancel during POST or lost page after submission requires [uncertain-delivery recovery](#recovery-and-rollback). Leave the marker until its control purpose ends. Remove only this booking's exact marker via the page’s confirmed cleanup control when accessible. Never clear unrelated state.

### Return window

Check the three clocks in the private console after S and R, then again before P. Allow time for manual audits. Never use a keepalive, change allocations or repeat a measurement to meet a deadline.

| Status field | Meaning |
| --- | --- |
| `return_window` | `verified_elapsed_seconds` comes from the latest verified audit since S. `estimated_wait_seconds` and `estimated_remaining_seconds` include local elapsed time and manual transfer delay. P must reach the server **30 through 600 seconds** after S. At second 600, zero seconds remain and the boundary is still inclusive. |
| `ticket_remaining_seconds` | Lifetime of an outstanding code. Its expiry is exclusive. A valid code can outlive the return window. |
| `retention_remaining_seconds` | Remaining time to finish and remove the study records. The panel deadline is at most 48 hours from preparation. |

During `early`, wait to reveal the P code. A reload and P need different server seconds. If R used second 600, no later second qualifies. The `closing_soon` warning begins at second 540. On `clock_conflict`, stop and verify clock agreement. On `check_required`, hold the invitation. A clock disagreement or an estimate alone cannot establish a missed return. Before issuing, refresh the clock using a fresh audit on the original intake.

```bash
python3 -m ops.v6 sql --kind audit
# Execute the current statement and supply its snapshot at the hidden prompt.
python3 -m ops.v6 check-window
python3 -m ops.v6 status
```

Once the server proves the window has closed, use `skip` with `missed_window` for an unissued P and finish cleanup. For an outstanding ticket, stop and reconcile delivery or revoke and audit non-use. Never bypass a pending receipt. A timely delivery remains valid if confirmation arrives later. Preserve an actual late acceptance for `off_window` adjudication. Intake acceptance seconds determine the result.

### Import and remove one booking

Reconcile every issued ticket, including unused ones. If needed, use `python3 -m ops.v6 skip` for the next position with no outstanding ticket. After an unused S or R expires and non-use is verified, this can still be the same position. Check `status` before each skip. Use the appropriate disposition, such as `continuity_lost`, `private_unavailable`, `interrupted` or `not_attempted`. No accepted measurement may be replaced. Close test contexts, end the Live session and verify return to the catalog. If the allocation has been released, do not claim to have inspected it.

**Record the stage of the visit.** Count one attempt per planned position when the consented storage checks or measurement begin. Issuing a ticket or checking a code alone does not count. A delivery or an observed storage rejection counts even if later excluded. Before submission, the cancellation screen says whether storage checks began. For cancellation, interruption, continuity loss or expiry after issue verification, answer `yes`, `no` or `unknown` when asked whether checks began. Count unknowns separately and leave rates per attempt undefined when that denominator is unresolved.

Unissued skips and verified unused expiries count as zero attempts. Keep the full ticket history, including an unused expiry before an allowed replacement. Count that position once. Keep withdrawn positions in the fixed schedule and outside analysis. Do not infer activity from withdrawn data.

If the screen reports expiry **after checks began**, stop and audit. If unredeemed, revoke the ticket and audit again. Once the server confirms expiry and non-delivery, reconcile as `expired` and answer `yes` for checks begun. Never classify it as `expired_unused` or offer a replacement. Use uncertain-delivery recovery if sending had begun.

```bash
python3 -m ops.v6 sql --kind audit
# Execute the current statement for this booking.
python3 -m ops.v6 import-booking
python3 -m ops.v6 status
```

Enter `removed` for observed marker removal, `closed` for confirmed context closure without observed removal or `unverified` when cleanup is unknown. Preserve the least certain status across contexts. Confirm actual closure and catalog return. The import verifies the exact ticket, receipt, evidence, quality and consent joins and the signed fields. It remasks tags using a private, persistent per-panel map and checks the durable write. Do not delete source rows until status shows `cleanup`. An absent row, incorrect count, stale proof, duplicate receipt or changed observation stops the import.

**Unverified marker cleanup ends the panel.** Finish scoped removal and retire. The import records a panel-wide stop without a subject identifier. Withdrawal erases the booking evidence immediately. The stop survives withdrawal, restart, recovery and five zero counts. Database deletion cannot establish browser cleanup. Do not run the checkpoint, close for analysis or score survivors.

**Scoped deletion sequence.** Use only after a verified import or an explicit terminal removal action. Generate each statement separately and run it before generating the next.

```bash
python3 -m ops.v6 sql --kind cleanup
# Check the panel and exact issued digests. Execute only this scoped deletion.
python3 -m ops.v6 sql --kind audit
# Execute the fresh audit. Paste the snapshot when prompted.
python3 -m ops.v6 verify-cleanup
python3 -m ops.v6 status
```

Require zero tickets, redemptions, evidence, quality and consents on the **original installation**. After a verified ticket, deletion must also have changed the stored cycle. The query exports only the expected digests but counts the entire dedicated intake. A foreign row blocks progress. Never expand a deletion to remove it. Expiry alone does not remove data. Destroy private annotations and clear transient operator transfers promptly. Record only approved aggregate deletion facts outside the private workspace.

Always generate the next statement from the current ledger. Never run an older statement from console history. The database guard can reject a stale issue after deletion, but a full copy or restore can preserve installation and cycle values. Verify the actual dashboard target on every transfer and isolate restored copies.

### Checkpoint, gallery and close

**Stop before B02.** After B01 and B05, run `python3 -m ops.v6 status` privately. Review consent, initial storage, native controls, receipt totals, import, deletion and catalog return. Preserve the first readings and every exception. Wait for reconciliation and verified cleanup. Pending counts are unknown. Do not interpret them as zeros.

Read these counts only when `availability` is `ready`. A `stopped` or `policy_changed` status rules out further collection. Follow the recovery instructions. The checkpoint reports aggregate availability only. It never opens a comparison or lists individual choices.

| Private status | How to use it at the checkpoint |
| --- | --- |
| `checkpoint_bookings` | Require at least one cleared continuous S/R/P sequence out of two. An eligible limited diagnostic counts. This check does not require the optional major. |
| `finalized_positions` | Account for all six fixed positions, including skipped or unavailable ones. |
| `strict_core_comparable` | Count strict visits with all four core groups. |
| `strict_enhanced_comparable` | Count strict visits with all four groups and the optional reading. |
| `max_possible_enhanced` | Add the remaining unfinalized positions to the strict enhanced count. Six usable cores with zero usable majors leave a ceiling of 42/48. |
| `primary_still_possible` | A true value means enough positions remain and order has held so far. It says nothing about recognition. |

Only after a successful operational review **and separate authorization to continue**, run `python3 -m ops.v6 checkpoint`. If the full comparison has become impossible, continuing also requires an explicit diagnostics-only decision. The console asks for that decision at the first cleared boundary where it applies, even if a later booking caused the loss. The denominator remains 48. If stopping, close incomplete when safe or retire. A panel-wide cleanup stop requires retirement.

* After booking 15, run `python3 -m ops.v6 freeze-gallery`. This seals the 15 start dispositions and digests plus all pre-probe input. No withheld booking, including an unavailable one, may advance before that seal. Keep any missing start visible and never promote B10, B13 or B04.
* Safari uses neither Android step. Finish the six bookings per panel and retire each panel separately. Do not infer cross-booking continuity.
* When every attempted booking is reconciled and cleared, close once. Answer `yes` to incomplete if stopping short. The remaining positions become `not_attempted`. The console seals the inputs before exposing comparisons.

```bash
python3 -m ops.v6 close
python3 -m ops.v6 evaluate
```

Review `analysis.json` only in the private operator folder. It includes all denominators, dispositions, context exceptions, elapsed seconds, component counts, paired changes, restricted-pool diagnostics and the decision. Compare every planned ID against the schedule and independently recount the main decision from the sealed start and return relationships.

For Android, `evaluate` also writes [`diagnostics.json`](android-diagnostics.md#frozen-diagnostic-searches) from the same sealed inputs. Verify that the registrations agree across status and both reports. The diagnostic findings have no vote in the primary decision. Neither file is a publication artifact. The public `report` command reads neither file. Keep only approved, non-identifying aggregates and suppress any revealing cell. Delete all private material promptly after review and within the original deadline.

## Recovery and rollback

Always start with `python3 -m ops.v6 status` in the same operator folder. Follow the reported phase and recovery actions. Do not edit state files or restore them over active data.

A panel deadline observed by the console stays in force even if a command failed and the clock was later corrected. If the local clock moves backward, stop invitations. Withdrawal and retirement can proceed immediately. Generate the removal statement for the new state and use a fresh audit. An earlier proof cannot verify this deletion.

| Situation | Safe recovery |
| --- | --- |
| Crash after `issue`, before verified delivery to the operator | If still `issued` and continuing the same uninterrupted booking, regenerate the same `sql --kind issue`, execute it, then a fresh audit and `verify-issue`. Reusing the identical insert is idempotent. To abort instead, run `sql --kind revoke`. Before first verification only, that statement can record the never-revealed issue directly as revoked even if the insert never ran. After verification a missing row is a conflict. |
| Wrong format, rejected code, decline before sending, stopped storage, cancellation or expired code | Stop. Check a fresh audit. If unredeemed, run `python3 -m ops.v6 sql --kind revoke` and execute it. Audit again and reconcile with the true disposition, such as `declined`, `storage_rejected`, `cancelled`, `expired` or `collection_failed`. A code can be replaced **only** as `expired_unused` after expiry, proven revocation, verified non-redemption and confirmation that no attempt began. The old issue stays recorded. An expired unused P ticket ends that position as `expired`. Its return window has passed. |
| POST timeout, page loss, request conflict, unavailable intake or missing receipt | Immediately run `python3 -m ops.v6 uncertain`. Do not retry. Generate and execute `sql --kind audit`. Reconcile a verified committed row as `accepted` with delivery `lost` if its confirmation never arrived, or `confirmed` with its displayed receipt. If unused, revoke and re-audit before recording non-use. Generating the revoke statement hides the code and invalidates earlier proofs immediately. Execute it and audit again. Revocation is conditional on no redemption. An omitted export cannot prove non-use. A receipt mismatch remains blocked even after restart. Reconcile with a fresh audit and the correct displayed receipt. Never relabel a mismatch as lost. |
| Lost context, idle timeout, clock problem, common failure or repeated private restriction | Run `python3 -m ops.v6 pause`, resolve outstanding delivery, dispose of remaining positions with `skip`, and end, import and clear the booking. Use `resume` only after resolving the cause at an idle boundary. Continue with the next fixed booking. A restart on another allocation never continues a booking. If unresolved, close incomplete when safe or retire. |
| Restart before or after import | If `booking` with no remaining positions, audit and import the reconciled booking. If `cleanup`, the durable import exists. Complete the [scoped deletion sequence](#import-and-remove-one-booking). After an interrupted delete, audit the original installation again and require the cycle check for verified tickets. Never measure again. |
| Receipt, scope, release, generation, ownership or database conflict | Stop. Check the dedicated host and database, the current ledger and fresh audit. Keep secrets and old state private. Do not edit proof fields, fabricate missing observations, reuse a stale ledger or broaden deletion. Escalate unresolved source discrepancies to the authorized custodian. |
| Withdrawal | Run `python3 -m ops.v6 withdraw` and enter the assigned slot. This stops collection, removes affected local readings, drops both reports and invalidates the seal. Follow the withdrawal steps below. Incomplete review of reconciled survivors requires verified cleanup and no panel-wide stop. Remove affected external transfers and prior private copies too. |
| Provider backup restored | Quarantine the V6 intake. With an intact unretired local ledger and an idle, imported or closed panel, run `python3 -m ops.v6 recover`. This invalidates results, stops collection and reopens all known issued digests for cleanup. Verify five zeros again. If restored during an unresolved visit, reconcile first if possible, otherwise retire. Never resume collection from a backup. |
| Expiry, unverifiable marker cleanup or permanent abort | Stop. Use `retire` and verify scoped deletion. No score can be released. If the release or database is unavailable, record unresolved deletion and keep the route disabled until the custodian verifies removal. |

**Withdrawal during an active booking.** Check `status` immediately. In phase `withdrawing`, use the [scoped deletion sequence](#import-and-remove-one-booking) to remove the withdrawn booking, including any pending delivery for that booking. If a previously cleared booking withdraws while a different booking is open, the console removes the earlier local evidence and pauses the active booking. Resolve any outstanding receipt for the active booking, revoke and reconcile unused tickets, skip remaining positions with no outstanding ticket and import that booking before deleting its rows. If it is already in `cleanup`, finish the scoped deletion. In either case verify five zeros. Never resume collection after a withdrawal.

**Browser cleanup after withdrawal.** When `withdrawal_cleanup` is `pending`, run `python3 -m ops.v6 browser-cleanup` once, before or after the scoped deletion. Record only the marker disposition, closure of the test contexts and return to the catalog. Use `removed` for observed marker removal or `closed` for confirmed context closure alone. Both require confirmed closure and catalog return. If any required check cannot be verified, record `unverified` and retire without analysis. Never reopen a withdrawn booking to obtain proof.

The pending requirement survives restart, recovery and five zero counts. A deletion audit returns counts and proof details only, even when rows remain. When both checks are settled, an incomplete review may include reconciled survivors. A withdrawal before issue or after a confirmed non-attempt needs no new marker confirmation if there was no earlier possible exposure. An imported `unverified` finding remains final.

For a rejected preflight, record only the displayed category of failure and the affected checks (`cookies`, `local`, `session`, `indexedDB`, `cache` or `serviceWorker`). For a failed marker control select `marker` and include `cookies` plus every other affected check. For example, a missing reload marker and unavailable IndexedDB require both `cookies` and `indexedDB`. If the screen is lost use `unverified` with a blank list. Never enter a cookie name, storage content, count, screenshot or exception text.

**Retirement and rollback.** Stop new tickets. For a rollback disable only the V6 route. Reconcile outstanding receipts and perform per-booking cleanup when possible. If a deadline or incident prevents that, retire without analysis and report unresolved delivery separately. Run `python3 -m ops.v6 retire`, then the scoped deletion sequence even for a previously empty intake. Retirement invalidates local keys, readings, maps and reports, retaining the scope needed for deletion until a successful fresh audit. A retired guard prevents a restored ledger alone from reopening the study. Remove the dedicated Worker secrets and disable or remove only the authorized V6 deployment. Keep V3/V4, their bindings and all prior data untouched.

A locked directory and generation guard protect against concurrent writers, stale individual files and a torn local write. They cannot authenticate a manual console paste or detect restoration of the entire directory together. Do not back it up or sync it. A retired guard cannot reconstruct deleted digests. If a provider copy reappears after retirement, keep it isolated and involve the authorized custodian for separately approved recovery. Never claim verified deletion of inaccessible copies.

The [D1 batch](https://developers.cloudflare.com/d1/worker-api/d1-database/) commits the winning receipt and dependent rows together. Five zeros verify active rows at that audit only. Hosting and lab providers process ordinary connections. Provider logs, device state and [D1 point-in-time recovery](https://developers.cloudflare.com/d1/platform/limits/) can outlast active-row deletion. The documented D1 recovery windows are 7 days on Free and 30 days on Workers Paid. Confirm actual limits before any future run. Local removal cannot erase provider backups, terminal recordings, unmanaged copies or storage remnants.
