# V6 readiness review · 1 January 2027

[Operator guide](README.md) · [Historical staging record](verification.md#checkpoint-review) · [Offline report](../../../output/v6.html#synthetic) · [Subsequent assisted Android results](results.md)

**Local corrections only.** The previous [staging record](verification.md) belongs to [225e805](https://github.com/MajorNick/fingerprinting/commit/225e8058da76ed3f703a2c7104e377a3db81c281). This review used released CSVs, invented observations, disposable local databases and local browsers. No hosted check, provider change, booking, live ticket or supervised observation occurred during the review. At that point the supervised record was 0/48 Android, 0/18 Safari normal and 0/18 Safari private. Qualification stays blocked and serving stays disabled.

## Decision

Keep matching offline and blind until closure. A supervised check still needs authorization, a new verified release, an empty dedicated intake, a fresh policy and a separate tester decision on every visit. If authorized, use **BrowserStack Live Desktop & Mobile only**. Run B01, Samsung Galaxy S25 on Android 15, then B05, Samsung Galaxy S23 on Android 13, both in Chrome. Use one uninterrupted booking per configuration for a normal start, a same-tab reload and a fresh native Incognito visit. Clear each booking before the next. **Stop before B02.**

The procedure needs at least one cleared continuous sequence and review of both bookings. Even two good sequences cannot establish return accuracy. A complete feature comparison needs all six strict readings here, all 42 later and verified order. Respect every refusal and missing reading. Keep failed and skipped positions in the denominator. No replacement visits. Later diagnostics require a separate justification and authorization.

## Reproductions and corrections

| Reproduced on 225e805 | Result after correction |
| --- | --- |
| Withdrawal erased B05’s unverified marker stop after five zero counts. B01 could then be scored. | The import commits a panel flag covered by the closure seal. After withdrawal, restart, recovery and fresh deletion proofs there is no checkpoint, closure, evaluation or analysis file. Retirement succeeds. Verified removal and confirmed closure still allow incomplete review of reconciled survivors. |
| Two cleared sequences and six blocked optional readings allowed an ordinary checkpoint. | Private status reports 2/2 operational, 6/6 strict core, 0/6 enhanced and at most 42/48. A single missing hint caps the result at 47/48. Continuation requires an explicit diagnostics-only decision. Changing all available values leaves status unchanged. |
| A new P ticket was issued at S+615 and accepted at S+660. | The console holds issue at +615. Only a verified server audit permits an unissued `missed_window`. A timely issue followed by a +660 receipt stays attempted and `off_window`. Independent boundary checks accepted +30, +299, +300 and +600 and excluded +29 and +601. |
| Three unissued skips counted as attempts. | A disposable closure keeps three continuity losses and 45 untouched positions. All 48 are accounted for, with zero issued and zero attempted. Cancellation before checks counts zero and cancellation during checks counts one. An unresolved start leaves any rate per attempt undefined. |
| B05’s unreadable enrollment color depth left C4 at 15/15 comparable and turned a tie into a wrong link. A missing B05-P timestamp looked like a complete 0/0 pool. | All 15 queries face only 14 readable starts. The full-set count is 0/15 and its accuracy is undefined. The reduced pool keeps the wrong B05-P → B01 link. The untimed query has 0 present of 2 planned starts, an unresolved time and no complete comparison. |
| A timely receipt could hide a blocked reading. An unavailable storage API could hide a failed reload marker. | A receipt confirms delivery. A warning covers unavailable requested readings and leaves an intentional skip neutral. A missing reload cookie with inaccessible IndexedDB identifies the marker and both categories, with no observation submitted. |

Review also caught problems in recovery guidance and clock handling. A broken policy or schedule cannot strand a successful deletion. A reload accepted at second 600 leaves no later valid return second. The operator can still settle a winning delivery. After an unused S or R expires and non-use is confirmed, the operator can dispose of that same position or replace the unused ticket as permitted. Multiple issues never multiply the number of attempts.

The final review reproduced a one-second clock rollback after the console rejected a command at the panel deadline. It could reopen `begin`, `checkpoint`, `close` and `evaluate` when no status call had recorded expiry. The console now saves expiry before processing the command. All four stayed blocked on retry.

In a separate rehearsal, we pasted a server audit from S+599 at local S+615, then corrected the local clock. Both withdrawal and retirement removed the affected evidence immediately. A fresh audit verified five zero counts without extending retention or waiting for the clock to catch up. The console rejected old proofs and unchanged deletion cycles.

The [operator regressions](../../../tests/test_v6_operator.py), [timing boundaries](../../../tests/test_v6_timing.py) and [attempt cases](../../../tests/test_v6_attempts.py) exercise the console and disposable ledgers. The [HTTP rehearsal](../../../test/v6-lifecycle.test.ts) checks the intake handoff. The [comparison cases](../../../tests/test_v6_evaluation.py), [report views](../../../test/v6-report.spec.ts), [collector checks](../../../test/v6-collector.test.ts) and [participant checks](../../../test/v6-visit.spec.ts) cover the results below.

## Recount from fabricated inputs

The independent recount used the released schedules and invented field availability and equality directly. For the exact methods it enumerated all eligible starts and retained ties and missing rivals. For FS4 it recomputed agreement counts and smoothed ratios from each other ten-anchor training set. It checked query IDs, readable counts, choices and correct, wrong, unknown or excluded outcomes. All 1,440 method and query entries in the original eight examples and all 2,070 in the corrected eleven matched, including paired changes and time bands. The bands reuse full-gallery searches. They provide no additional independent evidence.

| Fabricated case | Original present, C4 → C4M correct | Original removed, C4 → C4M wrong | What constrains the interpretation |
| --- | --- | --- | --- |
| One independent stable extra symbol per booking | 3/15 → 15/15 | 8/15 → 0/15 | Positive control. A replication illustration remains simulation only. |
| Three symbols, five anchors each | 3/15 → 13/15 | 8/15 → 2/15 | All eight earlier errors disappear. Both remaining links are new, B26 to B29 and the reverse. The illustration is `do_not_advance`. |

The three groups reproduce the equality pattern of the historical catalog thought experiment using invented symbols. The [original CSV recount](verification.md#historical-recount) uses released rival lists and hypothetical agreement with the catalog. Neither calculation establishes what a browser reports. No post-hoc tie-size cutoff entered the decision.

The retained-errors control copies three invented observations to withheld visits. Both methods make three wrong links in three queries. None is new and none is avoided. The unchanged relative rule can still illustrate `replicate_feature`. Its synthetic recommendation stays `simulation_only`. This result demonstrates why the absolute counts belong beside the illustration.

The reduced-gallery control keeps all 15 diagnostic outcomes, with four correct choices, one wrong choice and ten abstentions under C4. With B05-S depth unsupported, two C4 ties turn into one correct and one wrong choice. Neither is evidence of a successful comparison with all 15 starts. The report keeps each scope separate, including removal, withheld queries, fixed folds, time bands and the two Safari panels. An absent original has no correct target. Its full-set card reports wrong links.

## Public input review

The first comparison isolated changes to recorded visit stages. For the existing eight examples, only the interruption changed earlier values. B05-P has an issued ticket and unknown activity. That leaves six issued positions, five known attempts and one unknown. Eleven method and band rates per attempt became undefined. The release pin rejected this change before any output was replaced.

The [field comparison](readiness-fields.csv) lists each of the 79 changed values, all in `android/interrupted`. They comprise 24 attempt flags or totals, 11 rates, the example description, 28 intended sizes, 13 unresolved counts and two gallery flags. The unresolved chronological cases retain their scheduled prefixes. No existing outcome, selected reference, paired change or decision changed.

The CSV groups 8,074 additions to the original eight examples under 44 field paths. An asterisk stands for a method, scope, band, query or position. Each list counts as one field. Three entirely new controls have 14,396 fields combined. Outside the examples, the canonical data is unchanged, including the released historical replay, all planned schedules, supervised status, qualification and serving flags. After checking these differences and independently recounting the searches, we changed only the V6 public input pin and regenerated the standalone report.

## Local checks

These runs are sequential and overlap. Each count belongs to one command. The environment used Python 3.14.10, Node 24.22.3, Chromium 159.0.8154.112 and Playwright WebKit 27.2 from the configured local browser paths.

| Check | Result |
| --- | --- |
| `./check` | TypeScript, 39 Python, 26 Vitest and four legacy byte comparisons passed. |
| `python3 -m unittest tests.test_v6_operator tests.test_v6_evaluation` | 82 passed. |
| `python3 -m ops.v6 walkthrough` | Three synthetic deliveries, recovery after a process exit, five zero counts and retirement. |
| `python3 -m ops.v6 replay` | The historical recount matched the reviewed input, with zero new measurements. |
| `python3 -m ops.v6 rehearse --panel android --scenario hidden-harm` | Eight avoided and two new removal errors. The illustration is `do_not_advance` and the recommendation stays `simulation_only`. |
| `./ops/check-v6` | 133 Python, 53 Vitest, 31 Chromium and 31 WebKit tests passed. |
| `./check --full` | 575 Python, 192 Vitest, 129 Chromium, 45 V3 WebKit and nine V5 WebKit tests passed. |
| `git diff --check` and `git diff --check 225e805` | Both passed. |

No requested local check failed, was blocked or was skipped. The focused check verified the temporary D1 migration and matched the example Worker byte for byte across two builds and the Wrangler dry run. It compared the regenerated report, schedules, packets and manifests and checked the legacy lab and pilot digests. The previous staged files retained their original bytes.

The complete rehearsal used disposable SQLite ledgers. It passed every fabricated position through the operator workflow and blocked scoring until panel closure. It cleared 18 Android, six Safari normal and six Safari private bookings. After each one the five active record counts were zero. Each panel ended in verified retirement. The three-symbol Android run independently reproduced the two new wrong links. These 84 simulated positions do not fill any supervised row.

The report passed all four Python checks and six Playwright checks per engine. An additional offline pass compared every rendered query with the underlying report across 158 views per engine at 320 pixels. It found no page overflow, extra requests, cookies or console errors. We also inspected the coverage and error views at mobile and desktop widths.

The controlled visit checks covered blocked, unsupported, omitted, available and deliberately skipped Android major readings. A missing reload marker remained visible alongside occupied local storage and unavailable IndexedDB, even across a limited-mode confirmation. The receipt and stop messages fit a 320-pixel screen in both engines.

Cancellation before storage checks and cancellation after they began produced distinct messages. Additional tests reproduced late reads of the Android version and the lengths of three pending storage lists after cancellation. The collector checks that the visit is still active before reading these results. The warning and stage stay local. They add no fields to the submitted observation.

A ticket expiring during limited-mode confirmation used to show the same message as a failed code check. The corrected screen says that storage checks began and the visit must not be repeated. The operator retains the attempt. Expiry before checks and uncertain delivery after sending stay separate.

The separate [native storage check](../../../test/v6-native-storage.spec.ts) used offline contexts without browser API substitutions or a measurement request. Chromium and WebKit each supported all six checks on a fresh page and a reload. Cookies, local and session storage, IndexedDB, Cache Storage and service worker registrations were readable. Both engines recognized the reload marker and confirmed removal. A separate capability check found `getHighEntropyValues` in local Chromium and absent in WebKit. It did not request a version.

## Release identifiers

The [frozen protocol](../../../ops/v6/protocol.py) binds each panel manifest to its operator and evaluator sources. Nine of the 27 current source inputs are new or changed. Independently hashing the tracked inputs and JSON manifests reproduced all three earlier policies and all three new ones. The fixed schedules, 48/18/18 positions, timing limits, three Android folds, exact and weighted matchers, decision criteria, manifests, blank sheets, migration and V1–V5 sources are unchanged.

Participant changes require a new Worker build. Do not reuse the previous staged module or mix policies in an active study. A future authorized release must [verify the reviewed source, transferred module and hosted assets](README.md#prerequisites-for-an-authorized-panel) together. The example below embeds `fieldbook-v6.example.workers.dev` in a 29,710-byte local module. A real hostname will produce different identifiers.

| Local artifact | SHA-256 |
| --- | --- |
| Example Worker module | `37518b064ba4b98d880807193e7076440118a4f1cb070b2757fff843717e079d` |
| Example build ID | `a8616923f35a30902442533667e03b61370fc72da61e062ddf6f95ba6c12c019` |
| Migration, unchanged | `f662d96c51ad6edd26430b9710e3c6a4e0d542081fa4afa51e0deb7372c14911` |
| Android analysis and operator policy | `f69d153324643171b926902b42495562f816a95bf2e4b3e3864577b0a4305494` |
| Safari normal analysis and operator policy | `3b0f905070f1630b9a91579cc83d727db81586d58781fd8bd9385f156866a2a9` |
| Safari private analysis and operator policy | `f133937ef2bc821ba7dd38042a71d151bf35e56a97e17c04328cff11866d1e53` |
| Historical replay, unchanged | `e46999eb76bc18e3633b17518aa835f55e6a1dc333077ff8fdbb78207ebcab2d` |
| Reviewed public input | `36f222ea811d009cde9d642b434cb58df1dac11fd5b08b9b9a2fbf720f84d1af` |
| Standalone HTML | `5125d53a938e7ac642f6553ff1c3f4a6ca0fb272eabaf488f7b1c1117c0125c8` |

## Limits

A local browser cannot establish Android disclosure or strict storage support on a booked phone. Only a supervised run can show whether the manual transfer, private transition and cleanup fit the time window. Elapsed time and Live inactivity are separate. This design cannot establish physical identity across bookings, same-model discrimination, persistence over days, controlled network changes or a population false-link rate. Five zero counts cover active scoped records at an audit. They cannot establish marker removal or erasure of provider logs and recovery copies.
