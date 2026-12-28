# Fieldbook V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Delivery** — [V2 guide](../../study/v2.md) · [Local two-visit instructions](../../study/v2-diagnostics.md) · [Pilot explorer](../../../output/v2-agreement.html)

**Goal** — Determine whether better data quality and independently measured differences justify a larger supervised study.

**Architecture** — Preserve the five-group contract and existing study protocol. Separate short-lived component checks on loopback from offline, blinded model evaluation. Retain V1 as an explicit control and compare alternatives on the same inputs.

**Tech stack** — TypeScript, Node 24, Vitest, Playwright and standard-library Python 3.12+.

**Spec** — [V2 recommendation](../../research/2026-12-28-upgrade-priorities.md) and [baseline design](../specs/2026-12-27-browser-recognition-design.md).

## Global Constraints

- This implementation covers supervised first-party experiments. Deployment, live recognition, cross-site identifiers and changes to browser protections are outside this release. No vendor trial data or participant records.
- Continue to require consent before browser measurements and a separate choice for the optional drawing. Keep private values, pixels, addresses, codes, receipts and individual decisions out of reports. Exclude platform labels, mode, quality and timing from scoring.
- Preserve V1 wire version, field order, SHA-256 vectors, one-use tickets, opt-out and withdrawal. A new collection purpose requires a separate, explicit local action.
- Keep original references, failed visits, ties and fresh never-enrolled trials in the correct denominators. Keep stress cases separate. Mark synthetic examples and descriptive pilot results unqualified.
- Use tests first, no new project dependencies. Work on the existing study branch, commit by explicit paths, never include another worker's edits. The implementation tracks have disjoint file ownership and share only documented interfaces. No push or hosted operation.

## Review Focus

- A stalled or late drawing cannot erase basic observations completed before the common three-second deadline.
- Cancelled visits, expired codes and late imports cannot start new reads or trigger repeat attempts.
- Two-state fitting must preserve three-state policies and handle values unseen during fitting.
- Identical enrolled phones must contribute ties, and a never-enrolled lookalike can create a false link even with one candidate.
- A refusal, withdrawal, incomplete pair or empty platform cell cannot be presented as a successful trial.

---

### Task 1: Preserve completed browser readings

**Files** — Modify `web/groups.ts`, `web/measure.ts`, `test/visit.test.ts` and optionally a focused Vitest file. Create `web/readings.ts`. No other source files.

**Interfaces** — Keep `collect(consent: Consent, signal: AbortSignal): Promise<ClientObservation>`. Add `collectDetailed(consent: Consent, signal: AbortSignal)` returning `{observation: ClientObservation, phase: "complete" | "module_timeout" | "module_error" | "reading_timeout"}` for local diagnosis only. Export `readings` in `web/readings.ts`, a record of zero-argument readers named `platform, vendor, resolution, depth, touch, processors, languages, timezone`. Reuse the exact existing normalized values. Resolution is an ascending two-number array. V1 still serializes it as two separate fields. Keep the existing lazy import of measure after consent. No new browser attributes.

- [x] Replace the existing all-timeout expectation with a failing check that a hung first digest gives timeout, available, available, available, skipped. Add scenarios for stalled optional digest, abort, late completion, synchronous overrun preventing later reads and slow import. Confirm failures with `node node_modules/vitest/vitest.mjs run test/visit.test.ts`.
- [x] Snapshot groups completed before the shared 3000 ms limit. Settle promptly on abort and discard late work. Preserve independent statuses and avoid starting optional synchronous work until basics can settle. No retries, extra submissions, timing values or diagnostic fields in the V1 payload. Distinguish module timeout from reading timeout even when all attempted groups fail.
- [x] Repeat the tests with deterministic timing and the original digest vectors. Run `node node_modules/typescript/bin/tsc --noEmit`, the web build and all Vitest tests. Commit just the owned files.

### Task 2: Add a two-state alternative for small fitting sets

**Files** — Modify `study/types.py`, `study/weighted.py` and `tests/test_weighted.py`, plus focused Python tests as needed. Keep existing entry points and defaults compatible.

**Interfaces** — Add explicit `fit_binary(pairs: list[FitPair], references: tuple[Reference, ...]) -> Weights` in `study.weighted`. The resulting model works with the existing `Policy`, `rule`, `contributions`, `weighted` and `screen`. Keep the default `fit` and the original three-state policy checksum unchanged. Include the two-state choice in the new policy checksum and validation. No automatic switch based on the evaluation pool.

- [x] Make tests fail for hand-computed two-state add-one ratios, unavailable groups, identical evidence across agreements with different frequencies, and a different lock from the legacy model. Verify a singleton in a fitting set of 100, missing data and a query value absent from fitting. Run `python3 -m unittest tests.test_weighted`.
- [x] Share the validated split, sampling, exact ratios and tie/margin rules. Use two genuine categories with smoothing denominator total plus two per class. Do not duplicate counts or infer rarity in this model. Preserve the existing three-parent-group minimum and exact decision arithmetic.
- [x] Exercise policy replay, deterministic locks, mixed-wave rejection and tuning. Run targeted tests then `python3 -m unittest discover -s tests`. Commit just the owned files.

### Task 3: Make paired quality checks usable locally

**Files** — Add `ops/diagnostics.mjs`, `ops/diagnostic-pair.mjs`, `web/diagnostics/`, `test/diagnostics.test.ts`, `test/diagnostic-collection.test.ts`, `test/diagnostics.spec.ts`, and launch instructions. Share the deadline helper in `web/deadline.ts` with the regular collector. Use Task 1's normalized readers.

**Interfaces** — `node ops/diagnostics.mjs` starts a loopback-only two-visit diagnostic. Operator supplies two independent one-use codes out of band. Both visits explicitly consent. The operator sees comparison flags and collection status only. No public endpoint, no state after withdrawal, completion or expiry.

- [x] Test decline, code checks, invalid evidence, one-use behavior, window expiry, duplicate requests, withdrawal and reset. Test that a resolution change can coexist with stable depth and blocked readings yield unpaired. Confirm failures before adding behavior.
- [x] Serve a separate opt-in page locally. Compare normalized components in memory using fresh pair-scoped tags. Show only aggregate agreement flags and missingness. Exclude drawing, user agent and device labels from component checks. Keep the study intake and its approved measurements independent.
- [x] Test desktop and narrow mobile flows with fresh browser contexts, mock inputs and a second pair. Check the real local service through Playwright, type check and commit.

### Task 4: Compare methods and explain results

**Files** — Add `study/comparison.py`, `study/comparison_example.py`, `tests/test_comparison.py`, focused usage notes in `docs/study/v2.md` and README. Put the separate cloud analysis in `ops/sensitivity.py` and `ops/sensitivity.html`, with checks in `tests/test_sensitivity.py` and `test/sensitivity.spec.ts`. Keep the CLI entry independent.

**Interfaces** — `python3 -m study.comparison` runs a fabricated study with disjoint fitting, evaluation and lookalike examples and emits aggregate results. Support reusable offline comparison over validated blinded inputs with sealed predictions and evaluator labels. Reuse Task 2 and the exact controls. Include the descriptive cloud comparisons as a distinct command or section.

- [x] Pin the counts for ties, unknown failures, genuine gains and losses, wrong links, incomplete anchors, mistaken new links, actual pool size and unmeasured strata. Fail if labels influence a decision, partitions overlap or any raw identifiers escape.
- [x] Compare exact, three-state and two-state policies with and without the optional drawing on identical inputs. Report per-platform, per-cell coverage, enrollment collisions and paired changes. Highlight sample-size limits. Expose no recognition service or automatic winner.
- [x] Verify all suites and sample outputs. Document the evidence boundaries, launch instructions and remaining field requirements. Commit the owned files and obtain an independent whole-change review.
