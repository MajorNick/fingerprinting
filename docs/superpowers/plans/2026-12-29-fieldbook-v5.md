# Fieldbook V5 Implementation Plan

**Completed locally on 29 December 2026.** [Verification record](../../study/v5-verification.md) · [Offline dashboard](../../../output/v5.html)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a local, verifiable study workflow and interactive evidence report while preserving the V4 exact control.

**Architecture:** The operator package reconciles two private records and a dedicated snapshot before a blind evaluator receives a frozen batch. Only fixed aggregates reach a separate offline report. All study outcomes remain unqualified.

**Tech Stack:** Python 3.12+ standard library, SQLite, offline HTML/CSS/JavaScript, existing TypeScript, Vitest and Playwright tools.

**Spec:** [Approved V5 design](../specs/2026-12-28-fieldbook-v5-design.md) and [audit cases A1–A5](../../research/2026-12-28-fieldbook-v5-audit.md). Approval covers local implementation. The owner left the population wrong-return ceiling undecided.

## Global Constraints

- Preserve all existing work and V4, its four groups, decision rule, evidence and baseline reports. No embedded private data, online decisions, network collection, device access, deployment or tracking changes.
- Support only the fixed 12/28 and 60/140 schedules and the 300–1,800 second checkpoint. Keep all other cells unmeasured. Use no names, codes or raw network addresses.
- Enforce strictly above 90% per return case and below 0.1% unseen links. One observed wrong link, one unseen link or any incomplete primary measurement blocks advancement. The unset population wrong-return ceiling blocks qualification.
- Separate custody on encrypted storage outside the project with 0700 directories and 0600 regular files. Enforce 48 hours for lab material and intake, day 37 freeze, day 42 review and day 45 erasure at the latest for independently authorized field waves.
- Each task follows red, green, review and a path-limited commit. No changes to other people's files.

## Review Focus

1. Two packets with equal histograms but different assignments or time origins must not join.
2. A redeemer cannot disappear behind an unused code, a witnessed failure or an expired record.
3. Corrupt or restored data must never impede withdrawal or allow stale output.
4. Missing predictions, all-failed unseen visits and a single badly performing subgroup must never earn qualification.
5. A dashboard filter or calculator must not silently redefine evidence, denominator or verdict.

---

### Task 1 · Frozen control and two public plans

**Files:** `ops/v5/__init__.py`, `ops/v5/protocol.py`, `tests/test_v5_protocol.py`.

**Interfaces:** `schedule(study: str) -> list[dict]` expands `challenge` or `pilot` into public positions. `baseline() -> str` checks the comparison files against the reviewed hashes. `template(study: str, action: str) -> dict` supplies empty forms.

- [x] Write `test_fixed_gallery_and_orders` and `test_frozen_baseline` with `assertEqual((slots, starts, visits), (12, 8, 28))` and `(60, 40, 140)`. Verify the actual orders, Firefox balance, unknown study refusal, altered source refusal and V4 example byte equality.
- [x] Run `python3 -m unittest tests.test_v5_protocol` and observe the missing interface.
- [x] Expand the two existing schedules, pin the baseline artifacts, and create blank forms with no default permission.
- [x] Rerun the same command and require all cases to pass.
- [x] Commit just these paths with `git commit -m "Pin the V4 control and define V5 study packets"`.

### Task 2 · Blind comparison, uncertainty and decisions

**Files:** `study/v5.py`, `study/v5_stats.py`, `tests/test_v5_metrics.py`.

**Interfaces:** `enrollment(rows: list[dict]) -> dict`, `evaluate(rows: list[dict]) -> dict` for adjudicated positions, `bounds(n: int, events: int, family: int) -> dict` and `assess(cases: dict, complete: bool) -> dict` for fixed aggregate decisions. Expose no handles or network evidence to the rule.

- [x] Write `test_ties_across_arms`, `test_unknown_wrong_and_unseen`, `test_missing_prediction_is_fatal`, `test_unscored_unseen_and_unset_limit_block`, `test_strict_limits`. Exercise 4/8 singletons, 2/28 equal pairs, 1 wrong P-C, 1/4 linked U, 0/4,605 missing predictions, 34/500 wrong, a 66/100 subgroup, all abstention reasons, ordering and failed enrollment. Require `upper(4602,0,5) >= .001 > upper(4603,0,5)`.
- [x] Run `python3 -m unittest tests.test_v5_metrics` and confirm the missing module or contract.
- [x] Implement frozen full-pool exact scoring with opaque randomized handles, immutable predictions, exhaustive independent comparison, distinct denominators, conservative losses, platform and OS slices. Add exact binomial intervals and fixed-quota safeguards. Block all qualification.
- [x] Rerun metrics tests. Compare the synthetic case totals directly with V4.
- [x] Commit the evaluator and tests as `Separate recognition outcomes and gate incomplete evidence`.

### Task 3 · Scoped intake and adjudication

**Files:** `ops/v5/intake.py`, `ops/v5/adjudicate.py`, `tests/v5_support.py`, `tests/test_v5_intake.py`.

**Interfaces:** `snapshot(path: Path, issues: dict, now: int) -> dict` reads the dedicated copy by assigned issue. `adjudicate(state: dict, packet: dict, records: dict, now: int) -> list[dict]` validates independent visit evidence and returns evaluator rows.

- [x] Write `test_full_scope_reconciliation`, `test_missing_u_cannot_be_absent_or_failed` and `test_clock_and_mode_boundaries` against the real migration. Expect refusal for surplus, changed, stale, future, optional, unsupported or unconsented records. Check 299, 300, 1,800 and 1,801 seconds, preflight cut, continuity, native closure, marker and independent transport versus edge.
- [x] Run `python3 -m unittest tests.test_v5_intake` and verify failures.
- [x] Check the exact schema, receipt joins, age, disposition, original group availability and absolute time. Never accept unrelated records or normalize away a change.
- [x] Rerun the tests and require all to pass.
- [x] Commit `Reconcile scoped intake and independent visit evidence`.

### Task 4 · Durable registration, preflight and cleanup

**Files:** `ops/v5/storage.py`, `ops/v5/wave.py`, `tests/test_v5_wave.py`.

**Interfaces:** `operate(action: str, packet: dict) -> dict` uses private paths in `FIELDBOOK_V5_HOME` and `FIELDBOOK_V5_WITNESS`, a separate witnessed request and generation guard. Input and output are typed objects. Return only aggregate information.

- [x] Write `test_reassignment_refused`, `test_independent_receipt_required`, `test_retire_and_withdraw_survive_restore` and `test_both_plans_end_to_end`. Expect no scoring without preflight, on stale guard, changed aliases, issue swaps, shifted epochs, replay, duplicate visits, clock reversal or competing writers. Verify deletion including after broken input and a partial write, no active participant digest after withdrawal and refusal after expiry.
- [x] Run `python3 -m unittest tests.test_v5_wave` to see the missing behavior.
- [x] Implement owner-only records, deterministic encoding, one writer, independent roster and issue checks, register, issue, preflight, close, verify, pause, resume, withdraw and retire. Persist a deletion barrier first. Fail closed on interrupted publication. Verify all anchor content before scoring once.
- [x] Rerun the wave tests and both real-migration synthetic workflows.
- [x] Commit `Lock witnessed assignments and invalidate withdrawn waves`.

### Task 5 · Operator commands and experiment packets

**Files:** `ops/v5/__main__.py`, `ops/v5/rehearsal.py`, `docs/study/v5.md`, `docs/study/v5/`, `tests/test_v5_cli.py`.

**Interfaces:** `python3 -m ops.v5 ACTION [--study challenge|pilot]` accepts private requests through stdin. `rehearse(study: str) -> dict` is explicitly synthetic. Public outputs include `schedule` and `template` plus the following report command.

- [x] Write `test_safe_cli_failure`, `test_printable_schedules` and `test_no_private_output`. Assert exact dimensions, no secrets in output, status 2 on malformed or duplicate input, and no promotion for either dry run.
- [x] Run `python3 -m unittest tests.test_v5_cli` and verify failure.
- [x] Implement the CLI, synthetic walk-through and printable packets with separate witness, consent, custody, stop, withdrawal and cleanup steps.
- [x] Rerun CLI checks with no credential or network dependency.
- [x] Commit `Prepare local study commands and supervised experiment packets`.

### Task 6 · Aggregate dashboard and verification

**Files:** `ops/v5/history.py`, `ops/v5/report.py`, `ops/v5/dashboard.html`, `output/v5.html`, `tests/test_v5_report.py`, `test/v5-report.spec.ts`, `playwright.v5.config.ts` and `docs/study/v5-verification.md`.

**Interfaces:** `evidence() -> dict` reads approved historical aggregates. `html() -> str` renders fixed data and the public planning view. `python3 -m ops.v5 report` writes a standalone document to standard output.

- [x] Test `test_dashboard_sources_reconcile` and `test_reject_unsafe_or_impossible_totals`, asserting 0/80 field cells, 29/40 V1 repeats, separate V3 and V4 additions, 2/6 unique private pairs, missing denominators, and refusal of free text or inconsistent ceilings. Test filtering, simulated intervals, reset, print, keyboard, offline operation and narrow screens in both engines.
- [x] Run `python3 -m unittest tests.test_v5_report` and the new browser checks, observe missing report behavior.
- [x] Build the offline report and generator. Check the public inputs, embed only safe aggregates and provide an isolated hypothetical calculator.
- [x] Run the new report tests, regenerate twice and compare bytes. Inspect desktop and mobile rendering.
- [x] Commit `Publish an offline evidence dashboard with uncertainty and gaps`.
- [x] Run a fresh independent code review. Reproduce and fix each confirmed issue test-first. Verify the full Python, TypeScript, Worker, Chromium and WebKit suites in a separate source copy and compare hashes of all original files.
- [x] Record verified results and outstanding limitations. Commit only verification and plan updates.
