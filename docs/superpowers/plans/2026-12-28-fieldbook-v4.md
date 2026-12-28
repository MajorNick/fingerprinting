# Fieldbook V4 implementation plan

> **For agentic workers** — Use superpowers:subagent-driven-development and test-driven-development. Steps use checkboxes for tracking.

**Goal** — Run a separate, supervised Safari challenge with eight enrollments and four unseen phones and reveal when matching is impossible or unsafe.

**Architecture** — Reuse V3's consented single-visit lab without changing the deployed collector. Locally audit the fixed roster, separate evidence from truth, score only a complete eight-phone pool, and publish aggregate results. Keep a self-contained rehearsal and a blank run sheet separate from operator inputs.

**Tech stack** — Python 3.12+ standard library, SQLite, HTML, Playwright. No new dependencies.

**Spec** — [Approved study](../specs/2026-12-27-browser-recognition-design.md) and [V4 operator guide and schedule](../../study/v4.md), following the 28 December Safari separation recommendation.

## Global constraints

- This is a 12-phone lookalike challenge, separate from the 60-unit pilot and all qualification work. Exploratory only. Never infer a real result from the rehearsal or old pairs. No live lookup, public endpoint, vendor SDK, new measurements, browser changes, accounts or deployment.
- Keep labels, timing, markers, mode and IP out of scoring. No raw settings, IP addresses, personal names, tokens, tickets, choices for individual queries or receipts in outputs. Private input stays in memory. The operator keeps a separate offline roster and supervises teardown and physical continuity. No drawing in any V4 decision. Existing V3 functionality stays intact.
- TDD on branch study-labels. Commit only your assigned files by path. No push. Use static refusals, no input echo, fail closed, no untrusted free text in reports.
- All components use a frozen schedule of four trios T1 to T4. T1/T2 are iOS 18, T3/T4 iOS 26. T1/T3 start normal and T2/T4 private. Each trio has slots A, B (enrolled) and C (unseen). A does same then changed, B changed then same. IDs like T1A-0, T1A-1, T1A-2, T1C-0. All eight enrollments before any of 20 queries. Four planned per N-S, N-C, P-S, P-C, U.

## Review focus

- Duplicate physical units, missing visits and cross-trio duplicate enrollments must stay visible.
- A return at the last enrollment second is too early. Later attempts cannot repair lost continuity.
- A switched connection alone is insufficient. No invented address relation on an unseen phone.
- Empty evidence never identifies anyone. A verified collection failure remains in the denominator. A deficient pool must never be evaluated as a smaller pool.
- Malformed input, synthetic data and simulated failures cannot disclose records or become a qualification claim.

---

### Task 1: Roster and independent adjudication

**Files** — Own `ops/v4_protocol.py`, `tests/test_v4_protocol.py`. No other project files.

**Interfaces** — Provide `schedule() -> list[dict]` returning 28 rows with exactly `visit, slot, trio, ios, start, step, case, mode, connection`. Use integer ios and step, start normal/private/unseen, case anchor/N-S/N-C/P-S/P-C/U, mode normal/private, connection wifi/cellular. Order anchors, first returns, second returns, then U. Provide `template() -> dict` with exactly inventory and visits for filling, `example() -> dict` a fully valid fabricated panel of the same shape. Provide `adjudicate(data:dict) -> list[dict]` in schedule order with the same public keys plus `status, reason` only. The integration passes only the two protocol keys. No observations or receipt values here.

Inventory is a list of 12 dicts with slot, device, profile, matched. Device and profile are independent unique opaque aliases (strict syntax and length). Matched is explicit operator confirmation of the scheduled model, OS, language, time zone and shared network within that trio. Visits is a list of 28 dicts with exactly visit, outcome, second, marker, edge, connection, consent, continuity, native, closed, newness. second is an integer offset from first acceptance within one 48-hour wave or null if unavailable. marker is fresh/present/unverified. edge is same/diff/unverified for returns and null otherwise. connection is wifi/cellular/unverified. Consent and checks are strict booleans or null for missing. Native confirms Safari and planned mode, closed confirms private teardown, continuity confirms the same physical unit and profile, newness is required only on U. Use null when inapplicable. Outcomes observed/collection_failed/unverified/deviation/no_show/declined/withdrawn. Match study.metrics.Trial statuses, replacing observed with valid on success. Reasons are fixed safe codes or None. Define and document precise null rules and failure handling in module docstrings. Invalid shape raises ValueError.

- [x] First exercise `python3 -m unittest tests.test_v4_protocol` with tests for 12 distinct phones, balanced orders, refusal of missing or duplicate slots and fields, case counts and a valid example.
- [x] Test 299, 300, 1800 and 1801 seconds, reversed or same-second returns and future references including U. Verify each assigned network against actual transport and edge independently. Keep invalid observations in scheduled positions, identify missing evidence and prior markers, include failed collection, propagate continuity loss, protect withdrawals. An independently witnessed but unverified marker must remain visible. No scoring in this task.
- [x] Implement, run focused tests, self-review and commit owned files.

### Task 2: Blinded collision and outcome audit

**Files** — Own `study/v4.py`, `tests/test_v4.py`. No other project files.

**Interfaces** — Provide `audit(rows: list[dict], observations: dict[str,dict]) -> dict`. Rows come from adjudicate with exactly visit, slot, trio, ios, start, step, case, mode, connection, status, reason. Use only visit, slot, start, case, status to derive truth. Rows may arrive in any order. Example T1A-0 is an anchor, T1A-1 and T1A-2 its returns. Cases anchor/N-S/N-C/P-S/P-C/U. Start normal/private/unseen. Status vocabulary matches study.metrics.Trial. The protocol validates roster and reasons first. Observation keys are visit strings for valid rows ONLY and values are study.types.parse_observation wire dicts with the fifth group skipped. No keys for collection_failed or other dispositions. Reject malformed observations and unexpected records.

Return an aggregate dict with `pool_complete` bool, `enrollment` keyed by all/normal/private. Each value has integer planned, verified (includes verified failure), ambiguous (all members of full-pool duplicates), incomplete (verified but unusable), unique and ceiling (unique/planned as float, or None on unverified pool). `cases` keyed by N-S/N-C/P-S/P-C/U with integer planned, attempted, valid (includes collection_failed), scoreable, correct, wrong, unknown, false_links, conservative_errors, conservative_total and `reasons` as safe count map for abstentions. Correct/wrong are zero for U. false_links is zero for returns. When pool_complete is false keep coverage counts, skip all decisions and use None for outcome and conservative counts. Use only fixed keys and aggregate primitives. No user strings or IDs in report.

- [x] Run `python3 -m unittest tests.test_v4` before implementing. Exercise shuffled orders, the eighth cross-trio candidate, same-arm and cross-arm duplicates, unavailable evidence, no canvas, failed references and queries, invalid enrollment suppression, lone-lookalike false link, wrong return and unresolved query treatment.
- [x] Reuse the existing offline four-group ExactIndex or seal_predictions with shuffled fresh opaque handles and no labels in scoring. Seal decisions before joining labels. No fitted model in V4 without separate same-wave locked training. Use study.metrics to count decisions, unknowns and conservative unresolved attempts. Keep every denominator and vote unknown for ties.
- [x] Verify the focused tests, self-review and commit owned files.

### Task 3: Lab handoff and local CLI

**Files** — `ops/v4.py`, `ops/v4_lab.py`, `tests/test_v4_cli.py`, `tests/test_v4_lab.py`, `start-study`.

- [x] Test the CLI on fabricated panels before implementing. Reject duplicate JSON fields and invalid records without printing any supplied data. Test 28 exact positions, the 8+20 split, withdrawal, failure and incomplete pool. Check JSON reproducibility.
- [x] Support `python3 -m ops.v4` with an explicit synthetic example, `--template`, `--schedule`, `--audit` from stdin, `--summary` and `--html`, plus a local shortcut. Provide a separate operator-only helper for supervised, preassigned lab records that exports only wave-local comparison classes and quality flags. Verify isolated records with a local SQLite fixture under the real migration. No remote reads or writes.
- [x] Exercise a full fabricated input through the public interface. Include enrollment-only preflight for duplicates before proceeding to the full challenge and handle incomplete data without presenting a result as measured.

### Task 4: Operator report, guide and verification

**Files** — `ops/v4_report.py`, `ops/v4_report.html`, `output/v4.html`, `test/v4-report.spec.ts`, `tests/test_v4_report.py`, `docs/study/v4.md`, V4 schedule CSV, printable PDF, cross-engine test config, README entry and this plan.

- [x] Write tests for a static offline report with keyboard controls, at 320, 390, 820 and 1280 pixels, without network, storage or embedded records. Distinguish demonstration, operator observations, failure and unmeasured cells. Include a printable 28-visit schedule, each arm's ceiling and all five outcome rows.
- [x] Implement the report and operator guide with real commands, consent, quality and cleanup instructions. Rebuild the distributable example, check all links and aggregate provenance and verify a private rehearsal outside the repository.
- [x] Run the full Python, TypeScript, Worker and browser suites in compatible order, verify the built web asset and generated report. Arrange independent task and integrated reviews. Address findings and rerun tests. Keep deployment and real-device visits separate.

## Verification on 28 December

The working tree passed 377 Python tests, 138 Vitest checks, 85 Chromium tests and 44 WebKit tests in the cross-engine configuration. These totals include existing Safari work in this workspace. TypeScript and the Vite build also passed. A clean archive passed all 64 V4 Python tests with warnings treated as errors. Each browser engine passed all four V4 report tests.

- Replayed the operator guide using separate, fabricated SQLite snapshots with eight and 28 records. The handoff left the snapshots unchanged. A separate offline V3 Worker rehearsal rejected all 16 intentionally early returns from the eligible counts.
- Checked 500 synthetic combinations of missing evidence, failures, partial attendance and reordering. Half had incomplete enrollment. Enrollment counts agreed between the two stages. Missing enrollments suppressed scoring.
- Rebuilt the [rehearsal](../../../output/v4.html) and [blank CSV](../../study/v4-schedule.csv) byte for byte. A filtered print of the final report produced the same visible [A4 page](../../../output/pdf/v4-run-sheet.pdf), with all 28 positions once each.
- Review fixes preserve timing deviations after continuity loss, distinguish unmeasured results from zero errors and keep verified failures in the valid denominator. The CLI and HTML include observed results and conservative errors.
- The final reviewer confirmed the three remaining fixes. Manual times cannot establish an intake clock, signed offsets preserve the order of witnessed failures across withdrawals, and both report formats reject unexpected text or counts. The earliest and latest events must be less than 48 hours apart.

All runs used fabricated evidence. The study still requires independent enrollment assignments, supervision, consent and verified network evidence. There was no deployment, collection from real devices, training or change to the live collector.
