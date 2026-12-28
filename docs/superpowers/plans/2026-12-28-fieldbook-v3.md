# Fieldbook V3 implementation plan

> **For agentic workers** — Use superpowers:subagent-driven-development and test-driven-development. Steps use checkboxes for tracking.

**Goal** — Establish whether the apparently stable Safari groups can still separate similar browsers, diagnose display changes during a supervised pair and distinguish measured network changes from planned ones.

**Architecture** — Keep the deployed collector and its five groups intact. A short-lived two-visit display tool runs independently. The offline evaluator compares full and reduced evidence on the same sealed queries. A local report keeps actual lab history apart from constructed examples.

**Tech stack** — Python 3.12+ standard library, TypeScript, Node 24, Vitest and Playwright.

**Spec** — [Reviewed study](../specs/2026-12-27-browser-recognition-design.md) and [Safari follow-up](../../research/2026-12-28-safari-network-check.md).

## Global Constraints

- Supervised, consenting first-party testing only. No hosted changes, vendor services, public recognition, added browser signals, private-mode detection, or changes to browser protections.
- No raw settings, addresses, tokens, codes, receipts or individual predictions in any report. Never put device labels, time, browser mode, network evidence or markers into a score. No live or private inputs in examples.
- Keep the deployed five-group client, V2 defaults, study schema, legacy policy checksums and diagnostic launch working. No new dependencies. Do not change prior study records.
- Use tests first, verify each task, commit only owned paths on the existing study-labels branch. No push. Parallel tasks own disjoint files. Record evidence and limitations.
- Unknowns, missing evidence and failed attempts stay visible. Historical agreement and synthetic outcomes cannot qualify a policy. Recognition stays off.

## Review Focus

- A three-group experiment needs environment, hardware and region at positions 0, 2 and 3. A prefix silently scores the wrong groups.
- Skipping unstable readings can collapse different phones to an exact tie. A never-seen twin may link even with one enrollment.
- A weak single candidate, a close second, tied leaders and fewer than three fitted groups must abstain under the applicable rule.
- Display-only consent must never trigger any of the other six getters. A blocked depth must not erase working dimensions.
- Booking order, an ASN change, a fresh marker or a network button cannot establish an IP change or continuity. Repeat checks cannot inflate the primary denominator.

---

### Task 1: Offline comparison of the reduced evidence

**Files** — Own `study/comparison.py`, `study/weighted.py`, `study/types.py`, `study/v3.py`, optional `study/v3_example.py` and `tests/test_v3.py`. Leave the exact controls, tuning selector and legacy CLI compatible.

**Interfaces** — Add a keyword-only opt-in `include_core=True` to `fit_policies`, default false. Include `two_state_core` and `three_state_core` alongside the same six policies in that mode. Add `study.v3.example()` returning an aggregate dictionary with `synthetic: True`, `verdict: "unqualified"`, `evaluation` and `stress`. Each panel has the usual `evaluate` shape, including `variants`, `paired`, `cases` and enrollment collisions for `core`. Stress keys must include `display_only`, `drawing_only`, `identical` and `never_enrolled`. Supply `python3 -m study.v3 --summary` and JSON by default.

- [x] Write failing tests for masked equality, score, contributions, coverage, checksum and collision counts. Changing display or drawing must leave the reduced score identical. Changing region must matter. Require a weak single result below the floor, a small margin, ties at zero gap and insufficient overlap to produce unknown. Run `python3 -m unittest tests.test_v3`.
- [x] Reuse the existing weighted model and frozen split checks. Select only the three named fitted groups, never substitute a fourth. Preserve exact ratios and locks. Include paired gains, losses, new false links and ties against the baseline and each method's four-group comparator. Retain the full candidate pool and all enrollment failures.
- [x] Add deterministic, fabricated challenge panels for two similar phones distinguished only by display or only by drawing, identical phones, an unseen twin of a lone enrollment, an unseen phone with a different display, and two genuine returns with display or drawing changes. Use the existing synthetic tuning fixture or a compatible one. Keep each challenge separate, use explicit positive illustrative score and gap floors in the V3 demo and show cases where dropping a group hurts. Avoid assumptions about actual Safari performance. Report aggregate decisions only.
- [x] Verify existing and new Python tests, both V2 and V3 demo commands, then commit owned files.

### Task 2: Standalone mobile display diagnostic

**Files** — Own `web/display/`, `ops/display*.mjs`, `test/display*.test.ts`, `test/display*.spec.ts` and `docs/study/v3-display.md`. If necessary, share existing diagnostic helpers in `ops/diagnostic-pair.mjs` or `ops/diagnostics.mjs` while keeping all V2 defaults and safeguards intact. Keep other launch scripts untouched.

**Interfaces** — `node ops/display-check.mjs` launches a loopback-only supervised display pair. Offer optional explicit HTTPS for a controlled local phone via a trusted operator-provided certificate, key and private network bind address. No public listener, discovery, tunnel or certificate installation. Document the exact syntax. The primary agent adds the `./start-study --display` shortcut. Provide a programmatic test entry point and terminal-only result with per-component statuses and equality.

- [x] Drive a failing focused browser/contract test first. Include positive consent and separate one-use codes on both visits, decline, withdrawal, expiry at 30 minutes for the entire pair, duplicate, wrong origin, late work and no initial or unrelated reads. Reuse V2 pair behavior where practical without broadening its local-only scope.
- [x] Collect only normalized resolution and depth via `web/readings.ts` after separate, affirmative consent and operator authorization. No raw values on the wire, ordinary study intake, storage, marker, network tags, full-group digests or drawing. Use independent pair-scoped tags in memory only. Clear on completion, expiry or withdrawal. Show only same, different or unpaired and availability in the terminal. Keep the three-second collection budget. Stop on cancellation or page exit.
- [x] Provide accessible narrow mobile and desktop layouts. Verify rotation, one unavailable component, cancellation, fresh contexts and cleanup. Exercise the opt-in HTTPS path with a local test, including origin and host restrictions. Never lower browser protections. Document that the tool checks display agreement only and cannot establish identity or IP changes.
- [x] Run focused Vitest and Playwright tests, existing diagnostic tests and typecheck. Exercise both local diagnostics in Chromium and WebKit, preserving strict origin checks. Name the Playwright output directory separately when other tests run. Commit owned files.

### Task 3: Safari evidence and network review

**Files** — Own `ops/safari.py`, `tests/test_safari.py` and optional `docs/study/v3-network.md`.

**Interfaces** — Provide `ops.safari.report()` for the two historical cohorts with validated counts, and an offline, reusable adjudicator for future supervised 5–30 minute visit sequences using only de-identified comparison flags. Supply `python3 -m ops.safari` for aggregate JSON and a documented strict input example for future checks. Discuss the return shape with the primary agent early for report integration.

- [x] Write tests before implementation for the six rows of the Safari research note, second returns, the M07 fresh-start sensitivity, no observed Safari changes, and unmeasured conditions. Use the existing cloud and V2 validators. Keep cohorts, platforms, modes, first and repeat returns, same/different/unverified evidence distinct. Never infer a gallery from these files.
- [x] For new supervised checks validate the two scheduled attempts per original anchor, assigned order, native closure, fresh markers, elapsed seconds, continuity, controlled intervention and actual edge relation. Separate verified, unverified, deviating and failed attempts. Preserve both attempts when the switch fails. A restart with uncertain continuity is unverified. Network operator equality alone cannot promote a change. Reject unexpected fields, duplicate attempts and invalid types. Never emit row identifiers or free text.
- [x] Test the new adjudicator with fabricated same-first, changed-first, wrong-network, stale, incomplete and interrupted cases. Give the operator a usable command, a synthetic input example, a coverage table with `--adjudicate --summary`, and evidence definitions. Run focused Python tests and commit owned files.

### Task 4: Integrate and verify

**Files** — Own `ops/v3_report.py`, `ops/v3_report.html`, `output/v3.html`, `tests/test_v3_report.py`, `tests/test_v3_pool.py`, `test/v3-report.spec.ts`, `playwright.v3.config.ts`, `start-study`, `README.md`, `docs/study/v3.md` and the plan.

- [x] Test the aggregate-only, self-contained report against the preceding interfaces. Verify first and repeat returns, platform and fresh-start controls, empty network cells and independent simulated lookalike cases.
- [x] Build the report with an explicit provenance label for each section, strong mobile layout, keyboard controls and no remote resources. Document how to launch each tool and how to interpret both errors and abstentions. Show failed collections, missing decisions and excluded attempts in the mixed tuning example.
- [x] Exercise the last candidate at 100, 1,000, 10,000 and 100,000 fabricated enrollments. Check for ties in both reduced methods when this candidate differs from the first only in display. Use `python3 -m unittest tests.test_v3_pool` to reproduce this functional check. No synthetic pool can qualify a study checkpoint.
- [x] Check the existing launch paths and display shortcut. Run all Python, TypeScript, browser and worker tests, rebuild the report and inspect narrow and wide layouts. Resolve independent task reviews and a final integrated review. Commit the verified work on the study branch.

## Verification on 28 December 2026

The integrated review approved the local build at `c109a00`. The final run passed 291 Python tests, 122 Vitest tests, 70 Chromium checks and 40 WebKit checks. TypeScript, the Vite build and the [offline report](../../../output/v3.html) reproduction passed. All four V2 comparison commands produced the same bytes as `c19fc31`. Run the shared-memory cleanup and dashboard suites separately.

The two browser engines exercised fast and slow phone clocks and delayed confirmation. Only the operator service can confirm closure. The local HTTPS test used a temporary certificate without changing system trust. No physical phone, network handoff or new hosted visit was used for V3. Recognition remains off. See the [operator guide](../../study/v3.md) for the next supervised checks.
