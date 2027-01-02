# Lessons for the next task

Read the relevant row before making a change. Keep the evidence in the linked
test or study. Update this page only when the next decision changes.

| When working on | What we learned | What to do next |
| --- | --- | --- |
| Intake or scoring | [V5 review](study/v5-verification.md#independent-code-review-and-fixes) found that swapping two readings turned two correct answers into wrong ones without changing visit totals or receipts. | Include a swap that preserves totals. Verify that the [wave tests](../tests/test_v5_wave.py) reject the altered export. |
| Enrollment comparisons | [Android benchmark](study/android-models-30/results.md) found 18 unique enrollments out of 30. Even perfect repeats could resolve at most 18 under the fixed rule. No returns were tested. | Keep that rule on hold for this panel. Check the [full pool and subsets](../tests/test_android_models_30.py) before interpreting any filtered result. Report ceilings separately from observed accuracy. |
| Changing a rule | The [V6 historical replay](study/v6/verification.md#historical-recount) cuts hypothetical removal errors from eight to two, yet both remaining errors are new. | Compare the same query IDs. Check [new wrong links, changed rivals and lost correct choices](../tests/test_v6_evaluation.py) even when the total improves. |
| Proving removal | A [V6 rehearsal](study/v6/verification.md#checkpoint-review) returned five zeros from a different database. Even five correct zeros let a survivor be scored after [withdrawal before import](study/v6/android-diagnostics.md#withdrawal-and-recovery) without browser confirmation. | Bind the intake and require a changed deletion cycle after verified issue. [Test withdrawal on both sides of import](../tests/test_v6_operator.py). Keep possible marker exposure pending across restart until closure and catalog return are verified or the panel is retired. |
| Testing absent originals | Every [assisted Android removal and withheld search](study/v6/android-opportunities.csv) had at most one C4 candidate. A tie becoming a new wrong choice was never possible there. | Report zero, one and multiple hits, unresolved searches and assessable ties separately. Use [fixed challenges](study/v6/android-diagnostics.md#frozen-diagnostic-searches) and record “no opportunities” when the denominator is zero. |
| Reviewing a checkpoint | [Two cleared sequences](study/v6/readiness.md#reproductions-and-corrections) can have six usable core readings and no usable enhanced readings. | Check strict availability and order separately from procedure completion. Keep scoring blind and require a deliberate decision before continuing for diagnostics. |
| Waiting for a visit choice | [Two simulated starts with missed returns](../tests/test_v6_operator.py#L292) leave zero complete sequences. Each booking’s [return clock](study/v6/README.md#return-window) starts when the server accepts its first visit. | Before starting, confirm the tester can respond during the booking. Leave unanswered visits unissued. Allow time to remove the marker before the session times out. Record a missed window only after a fresh server audit confirms it. |
| Counting searches | [All 15 queries can be comparable](study/v6/readiness.md#recount-from-fabricated-inputs) while none faced all 15 readable starts. A skipped position can carry the same reason as an interrupted attempt. | Count attempts from recorded activity. Check [complete and reduced pools](../tests/test_v6_evaluation.py) separately, including a missing query time and missing genuine or rival reference. |
| Publishing V6 | The dashboard inserted whitespace into the module. A [one-byte stylesheet edit](../test/v6-worker.test.ts) left the page’s release tag intact. | Compare the full transfer digest, then [verify all served files](../ops/verify-v6.mjs) on the authorized host before preparing a booking. |
| Retiring V6 | During the [Android replication](study/v6/results.md#retirement), two settings views showed no secrets while the previous version was still active. | Keep the route off. Match the active deployment to the final removal version and check its full allocation, the empty settings, the public response and the original intake separately. |
| Browser storage | [Five clean transitions](study/cookie-isolation/after-clear/results.md#decision) followed an [earlier exception](study/cookie-isolation/direct/results.md). Empty storage cannot establish a new device. | Check storage before writing. Record nonempty or unavailable starts separately. Require independent assignment evidence before calling a device unseen. |

## Local checks

Use the [repository setup](../README.md#start-here) and run commands from the
project root. Start with the smallest test that could disprove your expectation.

| Scope | Command |
| --- | --- |
| One Python study | `python3 -m unittest tests.test_android_models_30` |
| One TypeScript suite | `npm test -- test/visit.test.ts` |
| One browser report | `npm run test:browser -- test/android-models-30.spec.ts` |
| Quick baseline | `./check` runs TypeScript, visit, metrics and report tests, then compares V4 and V5 HTML and both V5 packets byte for byte. |
| Full local run | `./check --full` rebuilds `dist/` and `dist-lab/`, runs Python discovery and Vitest, compares the same artifacts and runs Chromium plus the configured WebKit cases. |

The browser suites use Playwright's installed engines or the paths in
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` and `PLAYWRIGHT_WEBKIT_EXECUTABLE_PATH`.
For `./check --full`, you can also symlink local executables as
`.check-browsers/chromium` and `.check-browsers/webkit`. These links stay
on your machine. Explicit environment variables take precedence.
Run one full check at a time. The first failing step stops the run. Reproduce
it directly, fix the cause and rerun the original command. Review any changed
report against its source before replacing an expected artifact.

## Handing off a finding

Use this short form in a task summary or study results. Promote only reusable
lessons into the table above. Replace a superseded row when the evidence changes.

- **Expected** — Which behavior or threshold mattered?
- **Observed** — Which test or count supports the finding? Include the denominator.
- **Decision** — What changes now, and what is still unknown?
- **Next check** — What specific result would change that decision?
