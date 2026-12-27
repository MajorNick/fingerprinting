# Private Browser Recognition Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Determine which, if any, offline method correctly selects the prior browser on more than 90% of returns in each private-session condition while linking fewer than 0.1% of unseen browsers.

**Architecture:** A consented test page submits one observation to a Cloudflare Worker. A local evaluator replays the same blinded queries against frozen enrollment pools. A separate coordinator controls physical truth, quality labels, enrollment and deletion. Serving is conditional on a passing study and a separate release decision.

**Tech Stack:** Python 3.12+ standard library, SQLite for local audit, TypeScript, Node.js 24, npm, Vitest, Cloudflare Workers with static assets, D1 and Wrangler. Python 3.14 is needed only for the independent public-data reproduction.

**Spec:** [Approved study design](../specs/2026-12-27-browser-recognition-design.md) · [Field protocol](../../research/field-protocol.md) · [Evidence and calculations](../../research/2026-12-27-evidence.md)

## Global Constraints

- One first-party origin, test volunteers or controlled devices, explicit consent per visit. One mixed pool. One immutable reference per browser installation. Unknown is a normal decision.
- Balance iOS Safari, Android Chrome, Windows Chrome, macOS Safari and desktop Firefox at 20% each within both enrollment arms and the unseen panel. Keep deliberately selected lookalikes in a separate pool.
- Report N-S, N-C, P-S, P-C and U at 100, 1,000, 10,000 and 100,000 real enrollments and at 5–30 minutes, 24 ± 4 hours, 7 ± 1 days and 30 ± 3 days. Mark absent experiments unmeasured. No promises between points.
- No network, time, account, label, ticket, cookie, mode or history input to the matcher. No hosted Pro service, hidden identifiers, attempts to bypass privacy settings, public lookups, automatic account actions or self-enrollment of predictions.
- A valid return without a decision is a miss. Test new-browser false links per query against the **whole** pool. A poor result, a tie or a lack of evidence cannot be fixed by dropping an observation.
- Delete intake rows after verified export within 48 hours. Complete the wave by day 42. Purge row-level data, mappings and keys by day 45 or earlier on withdrawal. Document provider backup windows.
- This workspace began empty and is not a Git checkout. All paths below are proposed relative to the project root. Commit steps apply in a versioned checkout. When working here without Git, save a milestone record instead. Never commit real study material or secrets.

## Review Focus

1. Two similar phones share every observed value. Each method must abstain on a tie, independent of ordering.
2. A private context is still open, the marker is restored or the network change is unverified. Record a deviation without scoring it as a successful fresh return.
3. The collector is blocked or an individual field is unavailable in both sessions. No evidence arises from matching errors. Valid attempts stay in the denominator.
4. A ticket or participant label reaches the scoring path, a household spans splits or a query silently becomes an enrollment. Reject the run.
5. Sample size, platform mix or repeated devices invalidate an apparently passing result. Withhold qualification and give a concrete reason.

---

## Delivery order

| Milestone | Tasks | Decision |
|---|---|---|
| Local evaluation on artificial fixtures | 1–4 | Can a wrong ID, tie, unsupported browser or missing query be miscounted as success? |
| Controlled collection and deletion | 5–6 | Can the experiment verify the conditions while keeping answers out of the scorer? |
| Device pilot and discovery | 7–8 | Does any method justify paying for a large independent panel? |
| Blind confirmation and conditional serving | 9–10 | Which exact population, pool and time are supported? |

**Planning estimate.** Allow roughly 7–12 engineering days for an evaluator, intake path and rehearsed pilot, assuming one engineer and access to the test accounts. Device recruitment and the actual return intervals are additional. Treat the 10,000 and 100,000 pools as research milestones contingent on real enrollments. A day-30 result needs a real month. There is no estimate here for panel costs or guaranteed accuracy.

## Proposed file map

| Path | Responsibility |
|---|---|
| `study/types.py`, `study/manifest.py` | Strict observation contract, independent truth, cohort splitting and schedules |
| `study/metrics.py`, `study/qualification.py` | Count every query, compute error bounds and gate decisions |
| `study/exact.py`, `study/weighted.py` | Stateless exact comparison and interpretable scoring |
| `study/replay.py`, `study/select.py`, `study/cli.py` | Frozen pools, tuning, one-shot predictions and aggregate reports |
| `web/index.html`, `web/visit.ts`, `web/groups.ts` | Consent, freshness control, minimum allowed evidence |
| `worker/index.ts`, `worker/store.ts`, `worker/migrations/0001.sql` | One-use intake, evidence and quality separation, expiry |
| `ops/roster.py`, `ops/transfer.py`, `ops/erase.py` | Operator-only tickets, verified export, revocation and deletion |
| `tests/`, `test/`, `fixtures/`, `configs/` | Python tests, browser and Worker tests, artificial fixtures, frozen non-secret protocols |
| `docs/study/` | Aggregate-only reports and audit decisions |

These filenames describe future deliverables. The current package contains research, templates and a plan. In each task run the targeted test before implementation, confirm the intended failure, implement, rerun and save only the named changes.

### Task 1 — Define the boundary between observation and answer

**Create** `study/__init__.py`, `study/types.py`, `study/manifest.py`, `fixtures/twins.json`, `tests/__init__.py`, `tests/test_manifest.py` and `.gitignore`.

**Interface.** `parse_observation(obj: dict) -> Observation` accepts a schema version and five ordered groups (environment, display, hardware, region, canvas). Each group is either an available opaque equality token or an explicit missing status. `validate_roster(rows: list[Slot]) -> Manifest` runs only on the coordinator side. A `Reference` carries a random reference ID and an observation. A `Decision` has `ref_id: str | None`, `reason: str`, `score: float | None` and `gap: float | None`.

- [ ] **Test** `test_answer_fields_rejected` must reject extra fields such as `slot`, `userId`, `ticket`, `ip` and `mode`. `test_partition_integrity` rejects a household in both fit and blind data, U already enrolled, duplicate visits and two anchors for one unit. Distinct units may have identical observations.
- [ ] **Run** `python3 -m unittest tests.test_manifest -v`. Expect missing definitions on the first run.
- [ ] **Implement** immutable types, validation and explicit separation of scoring records from operator-only labels. Use synthetic fixtures of two identical references and a third distinct one. Ignore credentials, local D1 state, raw exports, rosters and model artifacts.
- [ ] **Verify** the same command passes. Save the contracts and fixtures as one change.

### Task 2 — Score an experiment without a model

**Create** `study/metrics.py`, `study/qualification.py` and `tests/test_metrics.py`.

**Interface.** `summarize(truth: list[Trial], decisions: dict[str, Decision]) -> Counts` left-joins from the frozen trial list. Each `Counts` record retains the condition, per-platform denominators and dispositions, pool capacity and independence checks. `qualify(counts: dict[str, Counts], family: int) -> Verdict` returns status, exact bounds, reasons and the conservative missing-data result. The independent evaluator runs these functions on blind labels only after the coordinator releases them.

- [ ] **Test** `test_counts_every_valid_attempt` uses one correct return, one wrong return, one absent decision, one U link and one U abstention. Expect correct rate 1/3, wrong-return rate 1/3, U error 1/2 and accepted precision 1/3. Empty denominators are undefined. A missing enrollment cannot remove a scheduled query.
- [ ] **Test** `test_strict_boundaries` expects 465/500 to fall short and 466/500 to pass the five-bound return check. The raw U bound fails at 0/4,602 and passes at 0/4,603. The balanced design uses 0/4,605. At 15,000, six errors pass and seven fail. A missing platform, broken quota, unresolved U that could reverse the outcome, or 500 repeats of one device must prevent a pass.
- [ ] **Run** `python3 -m unittest tests.test_metrics -v`. Confirm the tests fail without the implementation.
- [ ] **Implement** the [exact-tail checks](../../research/reproduction.md), quota checks, observed and worst-case attrition tables, separate wrong-return totals, and precision at 1%, 10% and 50% return shares. For return share r, correct rate c, wrong-return rate w and U error f, use `r*c / (r*(c+w) + (1-r)*f)`. Keep error and unknown counts disjoint.
- [ ] **Verify** the test command passes and strict bounds use unrounded numbers. Save the evaluation module.

### Task 3 — Build the exact control and exhaustive replay

**Create** `study/exact.py`, `study/replay.py`, `tests/test_exact.py`.

**Interface.** `exact(query: Observation, pool: tuple[Reference, ...], canvas: bool) -> Decision`. `replay(queries: list[Observation], pool: tuple[Reference, ...], rule: Rule) -> list[Decision]` preserves query order for a separate receipt join. No query ID is passed into a rule.

- [ ] **Test** `test_exact_requires_unique_complete_hit` links one complete equal reference, rejects a partial match, rejects zero hits, and abstains on two equal units in either order. `test_replay_is_frozen` confirms two identical new queries do not enroll each other. A canvas status such as `skipped` never counts as equality.
- [ ] **Run** `python3 -m unittest tests.test_exact -v` and observe the failure.
- [ ] **Implement** four complete group equalities, or all five when the canvas variant is requested. Keep all references in a multimap, including duplicate keys. Preserve empty references in the pool count. Add a slow exhaustive reference implementation for parity tests.
- [ ] **Verify** indexed and exhaustive decisions are identical on fixtures and 100 seeded reference permutations. Save this baseline.

### Task 4 — Fit and freeze the interpretable challenger

**Create** `study/weighted.py`, `study/select.py`, `tests/test_weighted.py` and `tests/test_select.py`. **Extend** `study/types.py` for `FitPair`, `Weights`, `TuningRun` and `Policy`.

**Interface.** `fit(pairs: list[FitPair], references: tuple[Reference, ...]) -> Weights`. `weighted(query: Observation, pool: tuple[Reference, ...], policy: Policy) -> Decision`. `select(runs: list[TuningRun]) -> Policy | None`. Policy contains group set, fitted tag frequencies, weights, minimum, gap, wave and schema version.

- [ ] **Test** `test_weight_smoothing` gives a group class counts (8, 1, 1) for same and (1, 1, 8) for different. The first weight is `log(9/2)`, the second zero and the third `log(2/9)`. `test_missing_and_margin` rejects two usable groups, ties at zero margin and a gap below the locked minimum. Missing evidence adds zero. Account, IP and time permutations have no effect.
- [ ] **Test** `test_selection_blindness` refuses a blind partition offered to tuning. A configuration with a 97.25% average and an 89% cell must not advance. Test an empty qualifying set and a deterministic tie break.
- [ ] **Run** `python3 -m unittest tests.test_weighted tests.test_select -v` and confirm missing behavior.
- [ ] **Implement** the [grouped rule](../specs/2026-12-27-browser-recognition-design.md#how-the-two-matchers-decide). Fit only on fitting devices, using one genuine comparison and up to 20 evenly weighted distractors per fitting return. Use a fixed recorded seed. For eligible candidates require at least three usable groups. Quantize score sums to 12 decimal places before ranking to make ties reproducible. Treat a sole eligible candidate as having no margin constraint.
- [ ] **Tune** thresholds on tuning queries only. Search score floors 0 to 30 and gap floors 0 to 10 in 0.5 increments, plus a reject-all diagnostic. Reuse exhaustive top-two results. Rank by the design's worst-cell rule. Resolve remaining ties by higher floor, then higher margin, then stable policy ID. Save a checksum of the complete policy before blind replay.
- [ ] **Verify** both suites pass, including no fit leakage and equal treatment of unavailable signals. Save the model and policy tests.

### Task 5 — Build an opt-in test page

**Create** `package.json`, `package-lock.json`, `tsconfig.json`, `web/index.html`, `web/visit.ts`, `web/groups.ts`, `test/visit.test.ts` and `test/visit.spec.ts`.

**Interface.** `collect(consent: Consent, signal: AbortSignal): Promise<ClientObservation>` returns only group digests and statuses. `visit(ticket: string, consent: Consent): Promise<Receipt>` posts one observation after an explicit opt-in. The receipt contains a random confirmation code only. Keep the cookie check in a separate quality field.

- [ ] **Test** `declineHasNoEffects` observes no measurement, storage or submission before acceptance or after decline. `freshnessIsIndependent` records a prior constant marker as a deviation. `onlyApprovedGroupsLeavePage` forbids raw values, client identifiers, URLs, full library payloads and third-party requests, including on failure. Test canvas off, skipped, unsupported and timeout.
- [ ] **Run** `npm test -- test/visit.test.ts` and `npx playwright test test/visit.spec.ts` on localhost. Configure npm test as Vitest run, exclude browser specs from the unit suite, and pin development dependencies in the lockfile. Confirm the new tests fail before adding collection behavior.
- [ ] **Implement** a consent page, one-use code form, separate canvas choice, cancellation and withdrawal route. Build ordinary allowlisted values exactly as specified, normalize and digest in memory, then discard values. Bound collection at 3 seconds. Distinguish partial missing groups from an overall timeout. Never retry blocked measurements. Use a constant session cookie only for the independent freshness control. Do not include tickets in links, analytics or errors.
- [ ] **Verify** both suites pass with network assertions. Automated browser contexts exercise the page and consent logic only. They cannot certify the native private-session workflow. Save the page and tests.

### Task 6 — Accept visits, separate truth and prove deletion

**Create** `worker/index.ts`, `worker/store.ts`, `worker/migrations/0001.sql`, `wrangler.jsonc`, `vitest.config.ts`, `test/intake.test.ts`, `ops/roster.py`, `ops/transfer.py`, `ops/erase.py` and `tests/test_lifecycle.py`.

**Interface.** `POST /v1/visits` accepts a one-use ticket, consent revision, optional canvas choice, client observation and freshness status. Return HTTP 201 with a receipt, 400 for an invalid payload, 403 for invalid consent or ticket, 409 for a consumed ticket, 413 above 8 KiB and 503 on failure. No public read endpoint. `python3 -m ops.transfer --wave NAME --verify` exports stored records over an authenticated operator channel. `python3 -m ops.erase --wave NAME --slot SLOT --verify` confirms withdrawal on controlled copies.

- [ ] **Test** `concurrentTicketIsSingleUse` expects one committed record and one replay rejection. `noPartialCommit` rolls back a failed write. `edgeVerification` handles missing IP, equivalent IPv6 notation, an overwritten pseudo-address and a changed operator. The exported scoring record must be invariant to changes in quality labels. Test that secrets and raw inputs are absent from error output.
- [ ] **Test** `test_withdrawal_cascades` removes the ticket, evidence, quality, join and affected model from service twice without harm. `test_expiry` checks intake expiry, failure alerts, local deletion and restoration safeguards. A failed export cannot be reported as successful. Purge on deadline and report lost evidence if recovery fails.
- [ ] **Run** `npm test -- test/intake.test.ts` and `python3 -m unittest tests.test_lifecycle -v`. Use local D1 with the [Workers test integration](https://developers.cloudflare.com/workers/testing/vitest-integration/write-your-first-test/). Confirm failure.
- [ ] **Implement** an offline roster generator issuing independent random 128-bit tickets per visit. Store only ticket digests and validity in the queue. Bind redemption, receipt, status and quality writes in one transaction with uniqueness checks. Separate evidence and quality tables, credentials and exports. Derive independent study tags with standard library keyed authentication and distinct domains. Keep keys outside source control. Include the redeemed ticket digest and receipt only in the restricted export used to join receipts to the encrypted roster offline. Assign fresh random IDs to the shuffled scoring records. Keep the ID mapping with the coordinator.
- [ ] **Implement** direct edge-address comparison tags in the quality channel, restrictive origin and content policies, no-store responses, no telemetry or raw invocation logs, expiry and verified deletion. Use a private intake configuration, never a client-side administrative secret. Each observation in the scoring export gets only the five approved groups. The envelope carries the new random ID for joining predictions, never passed to the rule for a query. Record consent revisions separately. Reject missing server bindings and unknown fields.
- [ ] **Verify** both test suites, `npx tsc --noEmit` and `npx wrangler deploy --dry-run` locally. Run a synthetic export and deletion rehearsal. Verify zero residual test rows or orphaned references and report D1 writes including indexes and cleanup. Save the intake and lifecycle changes.

### Task 7 — Rehearse a blinded run and conduct the pilot

**Create** `study/cli.py`, `configs/pilot.json`, `tests/test_pilot.py` and `docs/study/pilot.md`.

**Interface.** `python3 -m study.cli rehearse --config configs/pilot.json` uses fabricated observations only. `python3 -m study.cli pilot --config configs/pilot.json` loads the operator-supplied, private study directory, writes only aggregate results and never calls the Pro service. Fail closed if the real directory is absent.

- [ ] **Test** `test_pilot_totals` expects 60 slots, 40 anchors, 80 returns, 20 U and 140 visits. `test_no_manufactured_success` sends a restored cookie, a changed-IP request that reached the same address, a swapped device, a blocked visit, a planned no-show and a duplicate receipt. Expect a reason for each and no accidental correct link.
- [ ] **Run** `python3 -m unittest tests.test_pilot -v` and confirm failure. Implement the commands, run the test again, then execute the rehearsal. Expect the pilot totals and an exploratory verdict. No synthetic or cloud-only result may qualify.
- [ ] **Preflight** the actual BrowserStack plan, worker capacity and deletion configuration. When deployment of the study page is authorized, use a separate test Worker and D1 database. Confirm host settings, consent, correctly scoped secrets, logs off, intake access, withdrawal and export on dummy data first. Stop intake if any check fails.
- [ ] **Execute** the [field protocol](../../research/field-protocol.md) and [pilot roster](../../research/pilot-roster.csv) with consenting participants. Test BrowserStack compatibility separately. Score exact ties, missingness, mode and network validity first. Keep the weighted classifier on artificial fixtures until an independent fitting cohort exists.
- [ ] **Verify** every disposition reconciles, no answer fields enter the scorer, fresh context and actual address transitions are independently observable, and no unexpected requests leave the study origin. Fix equipment or labeling failures before expanding. Save only audited aggregate counts.

### Task 8 — Measure the size and time curves

**Create** `configs/discovery.json`, `tests/test_discovery.py`, `docs/study/discovery.md`. **Extend** `study/cli.py` and `study/replay.py`.

**Interface.** `python3 -m study.cli discover --config configs/discovery.json` returns separate fitted and tuning artifacts, checksums and aggregate tables in the [exploration grid](../../research/study-grid.csv) format. Real artifacts stay in controlled storage.

- [ ] **Test** `test_nested_rosters` expects 10 normal and 10 private anchors per platform at N=100. A 40-unit pool cannot populate a 100-unit row. `test_temporal_isolation` rejects any pool containing a reference created after the query. It excludes returns with no reference in that pool and prevents them from becoming U. `test_stress_isolation` prevents deliberate lookalike references appearing in the main pool.
- [ ] **Run** `python3 -m unittest tests.test_discovery -v`. Confirm failure, then implement nested selection, paired replay, a streaming scorer with bounded memory and the aggregate report. Never materialize a query-by-pool matrix for the large tiers. Compare optimized output with exhaustive replay on the small tier.
- [ ] **Start** with distinct fitting and tuning cohorts of 100 anchors each. Give tuning at least 100 independent U attempts per checkpoint for exploration. Balance both arms and counterbalance network order. Follow the coordinated timing in the field protocol, or specify a balanced return subset before enrollment. The small samples make this a diagnostic screen. A point estimate at zero errors in 100 U cannot certify a pass.
- [ ] **Compare** exact, weighted, and their canvas variants on identical attempts. Report full-coverage results and, separately, the consenting optional-canvas subset. Show ties, failed collection, wrong returns, U errors, precision, group contribution, and the worst condition by browser and checkpoint. Review paired disagreements by device. If the optional subset differs from the population, it cannot support the main claim alone.
- [ ] **Expand** the same protocol to the feasible real sizes, testing fresh time points and a distinct lookalike pool. Publish gaps. Recompute the distinguishable-value ceiling before scaling. If no method clears all five observed tuning criteria at a size and time, issue a no-go there. Save the aggregate comparison and a predeclared target for a new wave. Never transfer per-value keys across waves.
- [ ] **Verify** `python3 -m unittest discover -s tests -v` and the discovery command. Each output grid has 80 status rows. Exact and weighted counts must share the same eligible denominators.

### Task 9 — Run independent confirmation once

**Create** `configs/confirmation.json`, `tests/test_confirmation.py`, `docs/study/confirmation.md`. **Extend** `study/cli.py` and `study/qualification.py`.

**Interface.** `python3 -m study.cli lock --config configs/confirmation.json` writes a versioned analysis manifest. `python3 -m study.cli predict --lock LOCKFILE` outputs sealed predictions. The evaluator uses `python3 -m study.cli adjudicate --lock LOCKFILE` to join the truth and create a redacted report. Do not expose test outcomes to the model developer before lock.

- [ ] **Test** `test_lock_prevents_reselection` fails on changed weights, threshold, observation schema, cohort or sample size. `test_zero_gate` expects a balanced 1,000-enrollment, 500-per-case fixture with 466 correct in each case and 0/4,605 new errors to clear the numerical screen. A single unresolved U replacing one valid trial prevents certification. Prove each individual return failure blocks promotion.
- [ ] **Run** `python3 -m unittest tests.test_confirmation -v` and confirm failure. Implement the commands with read-only inputs, independent role permissions, policy checksum validation and an append-only analysis record. Re-run until the fixtures pass.
- [ ] **Register** the target, acceptance family and fixed sample before the new wave. Default to one size and one checkpoint after discovery. For the 1,000 example, choose either 4,605 U with zero errors allowed or 15,000 U with at most six. Do not extend the first after inspection. Document coverage, participant attrition and the planned controls. Account separately for fitting and tuning units. The blind pool must include 500 designated anchors per arm to yield the 500 observations in each example return condition.
- [ ] **Collect** fresh fit, tuning and blind cohorts concurrently under the wave key. Keep blind inputs sealed, refit the prespecified model and lock the final threshold on tuning only. Lock by day 37, score by day 42, erase by day 45. If there is no tuning winner, end this wave without opening test labels.
- [ ] **Verify** counts, individual bounds, attrition sensitivity, calibration, every browser slice and worst cell. For a single prespecified pool and time, cross-check the aggregate counts against the [qualification workbook](../../../outputs/browser-study-20261227/qualification.xlsx). Save aggregate results with the decision, date range, pool, exclusions, study method and code version. A measured rate missing its target fails. A good point estimate with inadequate precision is inconclusive. Neither outcome qualifies.

### Task 10 — Only a qualified winner may enter shadow evaluation

**Conditional files** `shadow/service.py`, `shadow/policy.py`, `tests/test_shadow.py`, `docs/study/shadow-runbook.md`. This is a later work package. No production deployment or automatic user action is authorized by the study.

**Interface.** `assess(observation: Observation, snapshot: Snapshot, policy: QualifiedPolicy) -> Decision` runs only behind a first-party server boundary on a separately consented study. It returns an internal scoped reference or unknown. It has no public browser-visible ID API.

- [ ] **Test** `test_scope_refusal` requires unknown on mismatched pool size, schema, population, expired policy, absent approval, service failure or disabled state. `test_index_parity` must preserve the runner-up, outcome and ambiguity on all eligible replay fixtures. No guessed identity may update an enrollment.
- [ ] **Run** `python3 -m unittest tests.test_shadow -v` only after qualification and a release review. Confirm failure. Use an immutable, independently enrolled reference snapshot. The caller establishes study scope without providing the scoring rule a true identity. If scope cannot be established, do not serve.
- [ ] **Implement** a shadow-only adapter using the same decision function. Refit and requalify within the authorized lifetime of any new collection key before scoring under it. Do not copy expired tags into a long-lived profile store. Start with exhaustive replay. Consider indexing only after end-to-end parity, including the second-best candidate and unknowns.
- [ ] **Verify** the full suite, timeout and shutdown behavior, data deletion and zero user-facing effects. Report latency, unknowns, missingness and labeled error rates by version. Disable the service on expiry, scope drift, a failing guardrail, privacy incident or missing monitoring. Require new evidence before resuming. Save the runbook and reviewed decision.

## Completion checklist

- [ ] Only synthetic, public aggregate or explicitly consented observations were used for their declared purpose.
- [ ] Four valid return counts and a distinct new-browser error count reconcile at every measured point. Empty cells say unmeasured.
- [ ] The published result says exactly which method, population, size and elapsed time were tested. Report all failures, unknowns, protocol losses and exposure to confounding factors.
- [ ] No result is described as meeting the target without applicable bounds and independent evidence. No platform promises are inferred from the balanced average.
- [ ] Verified exports, withdrawal rehearsal, intake expiry, key destruction and aggregate-only retention are recorded. Any shadow service remains disabled absent its separate review.
