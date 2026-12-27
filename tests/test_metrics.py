"""All records in these arithmetic and disposition checks are artificial."""

import unittest
from dataclasses import replace

from study.manifest import PLATFORMS, Manifest, Slot
from study.metrics import Audit, CASES, Trial, summarize, summarize_cases
from study.qualification import qualify, upper_error
from study.types import Decision


def query(key, case="N-S", ref=None, *, status="valid", platform=PLATFORMS[0], reason=None):
    attempted = status in ("valid", "collection_failed", "unverified", "deviation")
    return Trial(id=key, case=case, platform=platform, status=status, reason=reason,
                 attempted=attempted, expected_ref=ref)


class MetricsTests(unittest.TestCase):
    def test_counts_every_valid_attempt(self):
        rows = [query("a", ref="1"), query("b", ref="2"), query("c", ref="3"),
                query("d", "U"), query("e", "U")]
        decisions = {"a": Decision("1", "unique"), "b": Decision("1", "unique"),
                     "d": Decision("2", "unique"), "e": Decision(None, "tie")}
        total = summarize(rows, decisions).total
        self.assertEqual((total.planned, total.attempted, total.valid, total.scoreable), (5, 5, 5, 4))
        self.assertEqual(total.unknown_reasons, {"missing_decision": 1, "tie": 1})
        self.assertEqual((total.observed.correct, total.observed.wrong,
                          total.observed.return_unknown, total.observed.false_links,
                          total.observed.u_unknown), (1, 1, 1, 1, 1))
        result = total.observed
        self.assertEqual((result.correct_rate, result.wrong_rate, result.u_error,
                          result.precision), (1/3, 1/3, 1/2, 1/3))
        self.assertEqual((result.return_unknown_rate, result.u_unknown_rate), (1/3, 1/2))
        for share, expected in ((0.01, 2/301), (0.10, 2/31), (0.50, 2/7)):
            self.assertAlmostEqual(result.precision_by_share[share], expected)

    def test_failed_collection_and_missing_enrollment_remain_misses(self):
        rows = [query("a", ref="empty"), query("b", ref="2", status="collection_failed"),
                query("c", "U", status="collection_failed")]
        total = summarize(rows, {"b": Decision(None, "missing")}).total
        self.assertEqual((total.valid, total.scoreable), (3, 0))
        self.assertEqual(total.unknown_reasons, {"missing_decision": 1, "collection_failed": 2})
        self.assertEqual((total.observed.returns, total.observed.return_unknown,
                          total.observed.unseen, total.observed.u_unknown), (2, 2, 1, 1))
        self.assertEqual(total.observed.u_error, 0)
        self.assertIsNone(total.observed.precision)
        self.assertIsNone(total.observed.precision_by_share[0.5])
        with self.assertRaises(ValueError):
            summarize(rows, {"b": Decision("2", "unique")})

    def test_unresolved_attempts_only_affect_sensitivity(self):
        rows = [query(None, status="unverified", reason="unknown_network"),
                query(None, status="deviation", reason="marker_present"),
                query(None, "U", status="unverified", reason="not_new"),
                query(None, "U", status="deviation", reason="wrong_mode")]
        for status in ("no_show", "declined", "expired", "withdrawn"):
            rows.extend([query(None, status=status), query(None, "U", status=status)])
        result = summarize(rows, {})
        total = result.total
        self.assertEqual((total.planned, total.attempted, total.valid, total.scoreable), (12, 4, 0, 0))
        self.assertEqual(total.dispositions["withdrawn"], 2)
        self.assertEqual(total.reasons["unknown_network"], 1)
        self.assertEqual(total.unknown_reasons, {})
        self.assertEqual(total, result.by_platform[PLATFORMS[0]])
        self.assertEqual(result.by_platform[PLATFORMS[1]].planned, 0)
        self.assertIsNone(total.observed.correct_rate)
        self.assertIsNone(total.observed.wrong_rate)
        self.assertIsNone(total.observed.u_error)
        self.assertEqual(total.conservative.returns, 2)
        self.assertEqual(total.conservative.correct_rate, 0)
        self.assertEqual(total.conservative.wrong, 0)
        self.assertEqual(total.conservative.unseen, 2)
        self.assertEqual(total.conservative.u_error, 1)

    def test_pilot_accepts_frozen_labels_without_aliases_and_keeps_empty_cases(self):
        labels = [dict(id="q", case="P-C", platform=PLATFORMS[2], status="valid",
                       reason=None, attempted=True, expected_ref="r"),
                  dict(id=None, case="U", platform=PLATFORMS[3], status="unverified",
                       reason="not_new", attempted=True, expected_ref=None)]
        cases = summarize_cases([Trial(**row) for row in labels], {"q": Decision("r", "unique")})
        self.assertEqual(set(cases), {"N-S", "N-C", "P-S", "P-C", "U"})
        self.assertEqual(cases["P-C"].by_platform[PLATFORMS[2]].observed.correct_rate, 1)
        self.assertEqual(cases["U"].total.reasons, {"not_new": 1})
        self.assertEqual(cases["N-C"].case, "N-C")
        self.assertEqual(cases["N-C"].total.planned, 0)
        self.assertEqual(set(cases["N-C"].by_platform), set(PLATFORMS))
        self.assertIsNone(cases["N-C"].total.observed.precision)
        self.assertIsNone(cases["P-C"].total.observed.precision_by_share[0.01])
        self.assertEqual(summarize([], {}, case="N-S").case, "N-S")

    def test_invalid_joins_rejected(self):
        row = query("a", ref="1")
        for rows, answers in (([row, row], {}), ([row, query("a", "U")], {}),
                              ([row], {"q": Decision(None, "extra")}), ([row], {"a": None})):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                summarize_cases(rows, answers)
        with self.assertRaises(ValueError):
            summarize([row], {}, case="N-C")
        for rows, audit in ((iter([row]), None), ([row], True)):
            with self.subTest(audit=audit), self.assertRaises(ValueError):
                summarize(rows, {}, audit=audit)
        for change in (dict(attempted=1), dict(attempted=False), dict(status="unverified"),
                       dict(status="pending"), dict(id=None), dict(expected_ref=None),
                       dict(case="U"), dict(case="U-S"), dict(platform="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(row, **change)


class IntervalTests(unittest.TestCase):
    def test_strict_boundaries(self):
        for family, minimum_u, minimum_correct in (
            (1, 2995, 462), (5, 4603, 466), (20, 5989, 469), (80, 7375, 471),
        ):
            with self.subTest(family=family):
                self.assertLess(upper_error(minimum_u, 0, family), 0.001)
                self.assertGreaterEqual(upper_error(minimum_u - 1, 0, family), 0.001)
                self.assertGreater(1 - upper_error(500, 500 - minimum_correct, family), 0.90)
                self.assertLessEqual(1 - upper_error(500, 501 - minimum_correct, family), 0.90)
        for errors, needed in ((1, 6636), (2, 8403)):
            self.assertLess(upper_error(needed, errors), 0.001)
            self.assertGreaterEqual(upper_error(needed - 1, errors), 0.001)
        self.assertLess(upper_error(15000, 6), 0.001)
        self.assertGreater(upper_error(15000, 7), 0.001)

    def test_empty_extreme_and_large_samples(self):
        self.assertIsNone(upper_error(0, 0))
        self.assertEqual(upper_error(100, 100), 1.0)
        self.assertAlmostEqual(upper_error(20, 0), 0.2056717652757185, places=14)
        self.assertAlmostEqual(upper_error(100000, 99999), 0.99**(1/100000), places=14)
        # The probability of exactly n - 1 or fewer errors is 1 - p**n.
        self.assertAlmostEqual(upper_error(2, 1, 1), 0.95**0.5, places=14)
        self.assertLess(upper_error(100000, 9500), 0.1)
        self.assertGreater(upper_error(100000, 9900), 0.1)

    def test_invalid_binomial_experiments(self):
        for args in ((0, 1), (-1, 0), (5, -1), (True, 0), (1, False), (3.5, 1),
                     (1, 0, 1.5), (1, 0, True), (1, 0, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                upper_error(*args)


def panel(arm_size=500, new_size=4605):
    """Stand-in attestations exercise arithmetic branches only. There is no field data."""
    slots, rows, decisions, ids = [], [], {}, {}
    for role, size in (("normal", arm_size), ("private", arm_size), ("unseen", new_size)):
        for i in range(size):
            unit = f"{role}{i}"
            platform = PLATFORMS[i % 5]
            os = ("Windows", "macOS")[i // 5 % 2] if platform == "Desktop Firefox" else None
            slot = Slot(unit, unit, unit, unit, "blind", platform, role,
                        "5-30 min" if role == "unseen" else None, firefox_os=os)
            slots.append(slot)
            ids[unit] = f"id{unit}"
            if role == "unseen":
                rows.append(query(ids[unit], "U", platform=platform))
                decisions[ids[unit]] = Decision(None, "unknown")
                continue
            for network in ("same", "changed"):
                visit = unit + network
                new = replace(slot, visit_id=visit, checkpoint="5-30 min", network=network)
                slots.append(new)
                ids[visit] = f"id{visit}"
                rows.append(query(ids[visit], new.case, ids[unit], platform=platform))
                if i < 466:
                    decisions[ids[visit]] = Decision(ids[unit], "unique")
    audit = Audit(Manifest(tuple(slots)), ids, source="field", population="representative",
                  frozen_pool=True, independent=True, selection_reviewed=True)
    return rows, decisions, audit


class QualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.decisions, cls.audit = panel()
        cls.cells = summarize_cases(cls.rows, cls.decisions, audit=cls.audit)

    def test_balanced_screen_is_joint_and_requires_full_family(self):
        result = qualify(self.cells, family=5)
        self.assertEqual(result.status, "numerical_pass")
        self.assertFalse(result.reasons)
        self.assertEqual(self.cells["N-S"].pool_size, 1000)
        self.assertEqual(result.bounds, result.conservative_bounds)
        self.assertTrue(all(result.bounds[case] is not None for case in CASES))
        self.assertGreater(result.bounds["N-S"], 0.90)
        self.assertLess(result.bounds["U"], 0.001)
        self.assertEqual(qualify(self.cells, 20).status, "inconclusive")
        for bad in (0, 1, 4, 4.5, True):
            with self.subTest(family=bad), self.assertRaises(ValueError):
                qualify(self.cells, bad)
        for case in CASES:
            partial = {k: v for k, v in self.cells.items() if k != case}
            with self.subTest(case=case):
                self.assertEqual(qualify(partial, 5).status, "inconclusive")
                self.assertIsNone(qualify(partial, 5).bounds[case])

    def test_one_below_cutoff_does_not_pass(self):
        for case in CASES[:-1]:
            key = next(r.id for r in self.rows if r.case == case)
            changed = self.decisions.copy()
            del changed[key]
            result = qualify(summarize_cases(self.rows, changed, audit=self.audit), 5)
            with self.subTest(case=case):
                self.assertEqual(result.status, "inconclusive")
                self.assertLess(result.bounds[case], 0.90)
        changed = {k: d for k, d in self.decisions.items() if not k.endswith("same")}
        self.assertEqual(qualify(summarize_cases(self.rows, changed, audit=self.audit), 5).status,
                         "fail")

    def test_one_unresolved_u_can_reverse_the_result(self):
        rows = [*self.rows[:-1], query(None, "U", status="unverified",
                                      platform=PLATFORMS[-1], reason="not_new")]
        ids, decisions = dict(self.audit.record_ids), self.decisions.copy()
        del decisions[ids.pop("unseen4604")]
        cells = summarize_cases(rows, decisions, audit=replace(self.audit, record_ids=ids))
        result = qualify(cells, 5)
        self.assertEqual(result.status, "inconclusive")
        self.assertLess(result.bounds["U"], 0.001)
        self.assertGreater(result.conservative_bounds["U"], 0.001)
        self.assertTrue(any("conservative" in reason for reason in result.reasons))
        self.assertTrue(any("quota" in reason for reason in result.reasons))

    def test_exploratory_without_independent_evidence_even_if_all_rates_pass(self):
        for audit in (None, replace(self.audit, source="synthetic"), replace(self.audit, source="demo")):
            result = qualify(summarize_cases(self.rows, self.decisions, audit=audit), 5)
            self.assertEqual(result.status, "exploratory")
            self.assertTrue(result.reasons)
            self.assertIsNone(result.bounds["U"])
        empty = qualify(summarize_cases([], {}), 5)
        self.assertEqual(empty.status, "exploratory")
        self.assertTrue(all(any(case in r for r in empty.reasons) for case in CASES))

    def test_sample_requires_one_frozen_independent_representative_pool(self):
        for changes in (dict(population="challenge"), dict(frozen_pool=False),
                        dict(independent=False), dict(selection_reviewed=False)):
            audit = replace(self.audit, **changes)
            with self.subTest(changes=changes):
                result = qualify(summarize_cases(self.rows, self.decisions, audit=audit), 5)
                self.assertNotEqual(result.status, "numerical_pass")
                self.assertTrue(result.reasons)
        with self.assertRaises(ValueError):
            replace(self.audit, independent="yes")
        different = summarize_cases(self.rows, self.decisions, audit=replace(self.audit))
        for case, replacement in (("U", different["U"]), ("N-S", self.cells["P-S"])):
            result = qualify({**self.cells, case: replacement}, 5)
            self.assertEqual(result.status, "inconclusive")

    def test_repeated_reference_household_and_missing_platform_are_not_independent(self):
        rows = [replace(row, expected_ref="idnormal0") if row.case == "N-S" else row
                for row in self.rows]
        decisions = self.decisions.copy()
        decisions.update({r.id: Decision("idnormal0", "unique") for r in rows if r.case == "N-S"})
        cells = summarize_cases(rows, decisions, audit=self.audit)
        self.assertEqual(cells["N-S"].total.observed.correct, 500)
        self.assertEqual(qualify(cells, 5).status, "inconclusive")
        for change in (dict(household_id="one"), dict(platform=PLATFORMS[1])):
            slots = tuple(replace(s, **change) if s.platform == PLATFORMS[0] else s
                          for s in self.audit.manifest.rows)
            audit = replace(self.audit, manifest=Manifest(slots))
            rows = [replace(r, **change) if r.platform == PLATFORMS[0] and "platform" in change
                    else r for r in self.rows]
            result = qualify(summarize_cases(rows, self.decisions, audit=audit), 5)
            with self.subTest(change=change):
                self.assertEqual(result.status, "inconclusive")
                self.assertTrue(result.reasons)

    def test_audit_rejects_missing_enrollment_and_scoring_outside_the_pool(self):
        ids = {k: v for k, v in self.audit.record_ids.items() if k != "private0"}
        small = summarize_cases(self.rows, self.decisions, audit=replace(self.audit, record_ids=ids))
        self.assertLess(small["P-C"].pool_size, 1000)
        self.assertEqual(small["P-C"].total.observed.returns, 500)
        self.assertEqual(qualify(small, 5).status, "inconclusive")
        changed = dict(self.decisions, idprivate0same=Decision("other", "unique"))
        changed["idprivate466same"] = Decision("idprivate466", "unique")
        self.assertEqual(qualify(summarize_cases(self.rows, changed, audit=self.audit), 5).status,
                         "inconclusive")

    def test_frozen_ids_must_be_unique_and_separate_from_coordinator_aliases(self):
        for wrong in ("idprivate0", "normal0", "private0same"):
            ids = dict(self.audit.record_ids, normal0=wrong)
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                replace(self.audit, record_ids=ids)

    def test_mixed_checkpoints_or_unbalanced_firefox_arms_cannot_pass(self):
        for slots in (
            tuple(replace(s, checkpoint="24h +/-4h") if s.case == "N-S" else s
                  for s in self.audit.manifest.rows),
            tuple(replace(s, firefox_os="Windows") if s.firefox_os else s
                  for s in self.audit.manifest.rows),
        ):
            audit = replace(self.audit, manifest=Manifest(slots))
            self.assertEqual(qualify(summarize_cases(self.rows, self.decisions, audit=audit), 5).status,
                             "inconclusive")

    def test_missing_platform_table_breaks_quota_even_if_remaining_groups_are_equal(self):
        cell = self.cells["N-S"]
        partial = {p: table for p, table in cell.by_platform.items() if p != PLATFORMS[3]}
        result = qualify({**self.cells, "N-S": replace(cell, by_platform=partial)}, 5)
        self.assertEqual(result.status, "inconclusive")

    def test_wrong_query_type_never_skips_a_required_bound(self):
        for case, other in (("U", "N-S"), ("N-S", "U")):
            cell = self.cells[case]
            wrong = self.cells[other].total.observed
            for stages in (("observed",), ("conservative",), ("observed", "conservative")):
                total = replace(cell.total, **dict.fromkeys(stages, wrong))
                result = qualify({**self.cells, case: replace(cell, total=total)}, 5)
                with self.subTest(case=case, stages=stages):
                    self.assertEqual(result.status, "inconclusive")
                    self.assertTrue(result.reasons)

    def test_platform_outcomes_must_add_up_even_when_denominators_match(self):
        for case, changes in (("N-S", dict(wrong=1, return_unknown=5)),
                              ("U", dict(false_links=1, u_unknown=920))):
            cell = self.cells[case]
            group = cell.by_platform[PLATFORMS[0]]
            altered = replace(group.observed, **changes)
            group = replace(group, observed=altered, conservative=altered)
            changed = replace(cell, by_platform={**cell.by_platform, PLATFORMS[0]: group})
            with self.subTest(case=case):
                self.assertEqual(qualify({**self.cells, case: changed}, 5).status, "inconclusive")

    def test_invalid_outcomes_cannot_be_hidden_in_reconciled_totals(self):
        for case, changes in (
            ("N-S", dict(wrong=-1, return_unknown=1)), ("U", dict(false_links=-1, u_unknown=1)),
            ("N-S", dict(correct=1)), ("U", dict(u_unknown=1)),
        ):
            def alter(table):
                data = table.observed
                new = replace(data, **{k: getattr(data, k) + v for k, v in changes.items()})
                return replace(table, observed=new, conservative=new)

            cell = self.cells[case]
            groups = dict(cell.by_platform)
            groups[PLATFORMS[0]] = alter(groups[PLATFORMS[0]])
            changed = replace(cell, total=alter(cell.total), by_platform=groups)
            with self.subTest(case=case, changes=changes):
                self.assertEqual(qualify({**self.cells, case: changed}, 5).status, "inconclusive")

    def test_conservative_counts_cannot_change_observed_decisions(self):
        cell = self.cells["N-S"]

        def improve(table):
            data = table.conservative
            new = replace(data, correct=data.correct + 1, return_unknown=data.return_unknown - 1)
            return replace(table, conservative=new)

        groups = dict(cell.by_platform)
        groups[PLATFORMS[0]] = improve(groups[PLATFORMS[0]])
        changed = replace(cell, total=improve(cell.total), by_platform=groups)
        self.assertEqual(qualify({**self.cells, "N-S": changed}, 5).status, "inconclusive")

    def test_unbalanced_enrollment_cannot_hide_behind_balanced_query_groups(self):
        extra = Slot("extra", "extra", "extra", "extra", "blind", PLATFORMS[0], "normal")
        roster = Manifest((*self.audit.manifest.rows, extra))
        audit = replace(self.audit, manifest=roster, record_ids=dict(self.audit.record_ids, extra="idextra"))
        self.assertEqual(qualify(summarize_cases(self.rows, self.decisions, audit=audit), 5).status,
                         "inconclusive")

    def test_extra_no_show_breaks_planned_quota_without_changing_rates(self):
        slot = Slot("reserve", "reserve", "reserve", "reserve", "blind",
                    PLATFORMS[0], "unseen", "5-30 min")
        audit = replace(self.audit, manifest=Manifest((*self.audit.manifest.rows, slot)))
        rows = [*self.rows, query(None, "U", status="no_show")]
        cells = summarize_cases(rows, self.decisions, audit=audit)
        self.assertEqual(cells["U"].total.planned, 4606)
        self.assertEqual(cells["U"].total.conservative.unseen, 4605)
        result = qualify(cells, 5)
        self.assertEqual(result.status, "inconclusive")
        self.assertTrue(any("planned" in r for r in result.reasons))

    def test_firefox_split_is_reported_for_each_arm_and_cell_outside_scoring(self):
        self.assertEqual(self.cells["U"].firefox_planned, {"Windows": 461, "macOS": 460})
        self.assertEqual(self.cells["N-C"].firefox_valid, {"Windows": 50, "macOS": 50})
        self.assertEqual(self.cells["P-S"].pool.firefox_by_arm, {
            "normal": {"Windows": 50, "macOS": 50}, "private": {"Windows": 50, "macOS": 50}})
        self.assertIsNone(summarize([], {}, case="P-C").firefox_valid)

    def test_losses_can_break_only_eligible_firefox_split(self):
        ids, decisions = dict(self.audit.record_ids), self.decisions.copy()
        rows = list(self.rows)
        for index in range(4595, 4600):
            key = ids.pop(f"unseen{index}")
            del decisions[key]
            rows[2000 + index] = query(None, "U", platform=PLATFORMS[index % 5], status="no_show")
        cells = summarize_cases(rows, decisions, audit=replace(self.audit, record_ids=ids))
        self.assertEqual(cells["U"].firefox_valid, {"Windows": 461, "macOS": 459})
        self.assertTrue(any("Firefox" in r for r in qualify(cells, 5).reasons))

    def test_attempted_firefox_split_must_be_provable_even_when_bounds_pass(self):
        # One loss per platform in each block. Among Firefox positions the first
        # extra is Windows, the second macOS. Neither anonymous loss has an ID.
        for losses, expected in ((("no_show",), "numerical_pass"),
                                 (("unverified",), "numerical_pass"),
                                 (("no_show", "unverified"), "inconclusive")):
            with self.subTest(losses=losses):
                rows, decisions, audit = panel(50, 15000 + 5 * len(losses))
                ids = dict(audit.record_ids)
                extra = [query(None, "U", platform=p, status=status)
                         for status in losses for p in PLATFORMS]
                for i in range(len(extra)):
                    del decisions[ids.pop(f"unseen{15000 + i}")]
                rows[-len(extra):] = extra
                cells = summarize_cases(rows, decisions, audit=replace(audit, record_ids=ids))
                result = qualify(cells, 5)
                self.assertLess(result.conservative_bounds["U"], 0.001)
                self.assertEqual(result.status, expected)
                if expected == "inconclusive":
                    self.assertEqual(cells["U"].firefox_planned, {"Windows": 1501, "macOS": 1501})
                    self.assertEqual(cells["U"].firefox_valid, {"Windows": 1500, "macOS": 1500})
                    self.assertEqual(cells["U"].total.attempted, 15005)
                    self.assertTrue(any("attempted Firefox" in r for r in result.reasons))

    def test_small_screen_and_pilot_limits(self):
        for arm_size, new_size, family, status in (
            (20, 20, 5, "inconclusive"), (50, 4605, 5, "numerical_pass"),
            (50, 7375, 80, "inconclusive"),
        ):
            rows, decisions, audit = panel(arm_size, new_size)
            with self.subTest(arm_size=arm_size, family=family):
                cells = summarize_cases(rows, decisions, audit=audit)
                self.assertEqual(qualify(cells, family).status, status)

    def test_designated_returns_require_both_scheduled_network_conditions(self):
        # Dropping five misses preserves the platform quotas and improves the rate.
        omitted = {f"normal{i}same" for i in range(495, 500)}
        slots = tuple(s for s in self.audit.manifest.rows if s.visit_id not in omitted)
        ids = {k: v for k, v in self.audit.record_ids.items() if k not in omitted}
        omitted_ids = {self.audit.record_ids[k] for k in omitted}
        rows = [r for r in self.rows if r.id not in omitted_ids]
        audit = replace(self.audit, manifest=Manifest(slots), record_ids=ids)
        cells = summarize_cases(rows, self.decisions, audit=audit)
        self.assertEqual(qualify(cells, 5).status, "inconclusive")
