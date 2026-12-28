"""Reduced-evidence comparisons on fabricated, independent observations."""

import json
import math
import subprocess
import sys
import unittest
from dataclasses import replace

from study.comparison import evaluate, fit_policies, seal
from study.comparison_example import example_inputs
from study.types import Decision, Reference
from study.v3 import example
from study.v3_example import example_inputs as v3_inputs
from study.weighted import contributions, rule, weighted
from tests.test_comparison import METHODS
from tests.test_weighted import fit_inputs, observation


WEIGHTED = ("two_state", "three_state")
ALL_METHODS = METHODS | {"two_state_core", "three_state_core"}


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.a = observation(1, 1, 1, 1, 1)
        self.b = observation(2, 2, 2, 2, 2)
        self.inputs = fit_inputs([self.a, self.b], [self.a, self.b])
        self.reference = Reference("first", self.a)

    def test_opt_in_reuses_the_locked_fits_without_changing_legacy_policies(self):
        legacy = fit_policies(*self.inputs)
        self.assertEqual(set(legacy.variants), METHODS)
        self.assertEqual(legacy.variants["three_state_no_canvas"].checksum,
                         "271a0068cc58185cadb5e6051841a8869d14bd5268267b8f5ee73b5692f0eab1")
        self.assertEqual(legacy.variants["two_state_no_canvas"].checksum,
                         "c9f778df8ee505340f377c1e0fc310ecccac40ea32c76f124b040f83620cd951")
        fitted = fit_policies(*self.inputs, include_core=True)
        self.assertEqual(set(fitted.variants), ALL_METHODS)
        for name, original in legacy.variants.items():
            self.assertEqual(fitted.variants[name].checksum, original.checksum)
        for method in WEIGHTED:
            policy = fitted.variants[method + "_core"]
            self.assertIs(policy.weights, fitted.variants[method + "_no_canvas"].weights)
            self.assertEqual(policy.groups, ("environment", "hardware", "region"))
            with self.assertRaises(ValueError):
                rule(policy, checksum=legacy.variants[method + "_no_canvas"].checksum)
            with self.assertRaises(ValueError):
                replace(policy, canvas=True)
            with self.assertRaises(ValueError):
                replace(policy, weights=None)
        with self.assertRaises(ValueError):
            fit_policies(*self.inputs, include_core=1)

    def test_scores_and_terms_use_wire_positions_zero_two_three(self):
        a = observation(10, 20, 30, 40, 50)
        b = observation(11, 20, 31, 41, 50)
        # The second fitting return matches only the first anchor on hardware
        # and neither on region. This makes each selected weight distinct.
        changed = observation(11, 20, 30, 42, 50)
        fitted = fit_policies(*fit_inputs([a, b], [a, changed]), include_core=True)
        reference = Reference("first", a)
        for method in WEIGHTED:
            policy = fitted.variants[method + "_core"]
            score = rule(policy, checksum=policy.checksum)((reference,))
            for display, drawing in ((20, 50), (21, 50), (20, 51), ("blocked", "skipped")):
                query = observation(10, display, 30, 40, drawing)
                with self.subTest(method=method, display=display, drawing=drawing):
                    self.assertEqual(score(query), Decision("first", "unique", 1.791759469228))
                    self.assertEqual(contributions(query, reference, policy), {
                        "environment": math.log(3), "hardware": 0, "region": math.log(2),
                    })
            moved = observation(10, 20, 30, 41, 50)
            self.assertEqual(score(moved), Decision("first", "unique", .69314718056))
            self.assertEqual(contributions(moved, reference, policy)["region"], math.log(2/3))

    def test_single_score_floor_close_runner_up_and_zero_gap_ties_abstain(self):
        policies = fit_policies(*self.inputs, include_core=True, minimum=2., gap=2.2)
        close = Reference("second", observation(1, 1, 1, 2, 1))
        twin = Reference("third", observation(1, 2, 1, 1, 2))
        for method in WEIGHTED:
            policy = policies.variants[method + "_core"]
            self.assertEqual(weighted(self.a, (close,), policy),
                             Decision(None, "minimum", 1.098612288668))
            self.assertEqual(weighted(self.a, (close, self.reference), policy),
                             Decision(None, "margin", 3.295836866004, 2.197224577336))
            self.assertEqual(weighted(self.a, (self.reference, twin), replace(policy, gap=0)),
                             Decision(None, "tie", 3.295836866004, 0))

    def test_missing_or_unfitted_core_groups_cannot_borrow_display_or_drawing(self):
        missing = observation(2, 2, 2, "blocked", 2)
        partial = fit_inputs([self.a, missing], [self.a])
        fitted = fit_policies(*self.inputs, include_core=True)
        unfitted = fit_policies(*partial, include_core=True)
        for method in WEIGHTED:
            policy = fitted.variants[method + "_core"]
            for index in (0, 2, 3):
                values = [1] * 5
                values[index] = "blocked"
                query = observation(*values)
                for q, ref in ((query, self.reference), (self.a, Reference("empty", query))):
                    self.assertEqual(weighted(q, (ref,), policy), Decision(None, "insufficient"))
            partial_policy = unfitted.variants[method + "_core"]
            self.assertEqual(weighted(self.a, (self.reference,), partial_policy),
                             Decision(None, "insufficient"))
            self.assertIsNone(contributions(self.a, self.reference, partial_policy)["region"])

    def test_core_collisions_ignore_display_and_drawing_but_count_failed_enrollments(self):
        fitted = fit_policies(*self.inputs, include_core=True)
        pool = (
            self.reference,
            Reference("same", observation(1, "blocked", 1, 1, "skipped")),
            Reference("distinct", observation(1, 1, 1, 2, 1)),
            Reference("partial", observation(1, 1, 1, "blocked", 1)),
            Reference("failed", observation(*["error"] * 5)),
        )
        sealed = seal(fitted, pool, {"query": self.a})
        self.assertEqual(len(sealed.ids), 5)
        self.assertEqual(sealed.enrollment["core"], {
            "distinct_signatures": 2, "ambiguous_records": 2, "incomplete_records": 2,
        })
        self.assertEqual(sealed.enrollment["no_canvas"]["incomplete_records"], 3)
        for method in WEIGHTED:
            self.assertEqual(sealed.predictions[method + "_core"]["query"].reason, "tie")

    def test_paired_tables_share_all_eligible_queries_and_frozen_roster_checks(self):
        pairs, refs, panel, *_ = example_inputs()
        wave, split, pool, queries, trials = panel
        policies = fit_policies(pairs, refs, include_core=True)
        sealed = seal(policies, pool, queries)
        result = evaluate(sealed, wave, trials, split=split)
        for method in WEIGHTED:
            core = method + "_core"
            for baseline in ("exact_no_canvas", method + "_no_canvas"):
                key = f"{core}_vs_{baseline}"
                self.assertIn(key, result["paired"])
                self.assertIn(key, result["cases"]["P-S"]["paired"])
            unknown = result["cases"]["P-S"]["variants"][core]["unknown_reasons"]
            self.assertEqual((unknown["collection_failed"], unknown["missing_decision"]), (1, 1))
        with self.assertRaises(ValueError):
            evaluate(seal(policies, pool[:-1], queries), wave, trials, split=split)
        with self.assertRaises(ValueError):
            evaluate(sealed, wave, trials, split="fit")
        with self.assertRaises(ValueError):
            evaluate(sealed, replace(wave, name="other"), trials, split=split)


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = example()
        cls.stress = cls.report["stress"]

    def test_all_panels_are_separate_aggregate_only_and_unqualified(self):
        self.assertIs(self.report["synthetic"], True)
        self.assertEqual(self.report["verdict"], "unqualified")
        self.assertNotRegex(json.dumps(self.report), r'[0-9a-f]{32}|"(ref_id|predictions|token)"')
        primary = self.report["evaluation"]
        self.assertEqual((primary["split"], primary["pool_size"]), ("tuning", 10))
        self.assertEqual(primary["cases"]["U"]["valid"], 5)
        self.assertEqual(primary["enrollment"]["core"]["incomplete_records"], 1)
        for panel in (primary, *self.stress.values()):
            self.assertEqual(panel["verdict"], "unqualified")
            self.assertEqual(set(panel["variants"]), ALL_METHODS)
            self.assertEqual(panel["weighted"], {"minimum": 10., "gap": 1.})
            self.assertIn("core", panel["enrollment"])
        for panel in self.stress.values():
            self.assertEqual(panel["split"], "challenge")

    def test_fitting_and_each_challenge_use_independent_fabricated_households(self):
        pairs, refs, tuning, stress = v3_inputs()
        self.assertEqual(self.report["fit_size"], 101)
        self.assertEqual(len(refs), 101)
        seen = {slot.household_id for slot in pairs[0].wave.manifest.rows}
        self.assertEqual(len(seen), 101)
        for wave, split, *_ in (tuning, *stress.values()):
            members = {slot.household_id for slot in wave.assignments(split).values()}
            self.assertTrue(seen.isdisjoint(members))
            seen.update(members)

    def test_challenges_are_labeled_ios_safari_only_on_the_evaluator_side(self):
        for name, panel in self.stress.items():
            with self.subTest(panel=name):
                ios = panel["platforms"]["iOS Safari"]
                self.assertEqual(ios["enrolled"], panel["pool_size"])
                self.assertEqual(ios["cases"], panel["cases"])
                for platform, rows in panel["platforms"].items():
                    if platform != "iOS Safari":
                        self.assertEqual(rows["enrolled"], 0)
                        self.assertTrue(all(case["planned"] == 0 for case in rows["cases"].values()))

        # The two inherited challenges must send exactly the V2 blinded inputs
        # into seal, even though their coordinator labels differ.
        _, _, _, old_twins, old_new = example_inputs()
        _, _, _, challenges = v3_inputs()
        for key, original in (("identical", old_twins), ("never_enrolled", old_new)):
            self.assertEqual(original[4][0].platform, "Android Chrome")
            self.assertEqual(challenges[key][2:4], original[2:4])

    def test_private_returns_recover_only_the_changed_display_against_four_groups(self):
        self.assertIn("private_changes", self.stress.keys())
        panel = self.stress["private_changes"]
        self.assertEqual(panel["pool_size"], 2)
        self.assertEqual(panel["enrollment"]["core"]["distinct_signatures"], 2)
        self.assertEqual({case: cell["valid"] for case, cell in panel["cases"].items()},
                         {"N-S": 1, "N-C": 0, "P-S": 1, "P-C": 0, "U": 0})
        self.assertEqual(panel["variants"]["exact_with_canvas"]["observed"]["correct"], 0)
        for method in WEIGHTED:
            core = method + "_core"
            self.assertEqual(panel["variants"][core]["observed"]["correct"], 2)
            for baseline in ("exact_no_canvas", method + "_no_canvas"):
                key = f"{core}_vs_{baseline}"
                changes = panel["paired"][key]
                self.assertEqual((changes["gained"], changes["lost"]), (1, 0))
                self.assertEqual(panel["cases"]["N-S"]["paired"][key]["gained"], 1)
                self.assertEqual(panel["cases"]["P-S"]["paired"][key]["gained"], 0)

        _, _, _, challenges = v3_inputs()
        _, _, pool, queries, trials = challenges["private_changes"]
        refs = {ref.ref_id: ref.observation.groups for ref in pool}
        for trial in trials:
            anchor, query = refs[trial.expected_ref], queries[trial.id].groups
            self.assertTrue(all(group.status == "available" for group in anchor + query))
            groups = zip(anchor, query, strict=True)
            changed = {i for i, (before, after) in enumerate(groups) if before != after}
            self.assertEqual(changed, {"N-S": {1, 4}, "P-S": {4}}[trial.case])

    def test_distinguishing_group_removal_turns_two_correct_returns_into_ties(self):
        display = self.stress["display_only"]
        drawing = self.stress["drawing_only"]
        for panel in (display, drawing):
            self.assertEqual(panel["pool_size"], 2)
            self.assertEqual(panel["enrollment"]["core"]["ambiguous_records"], 2)
            self.assertEqual(panel["enrollment"]["with_canvas"]["ambiguous_records"], 0)
        self.assertEqual(display["enrollment"]["no_canvas"]["ambiguous_records"], 0)
        self.assertEqual(drawing["enrollment"]["no_canvas"]["ambiguous_records"], 2)
        for method in WEIGHTED:
            core = method + "_core"
            for baseline in ("exact_no_canvas", method + "_no_canvas"):
                changes = display["paired"][f"{core}_vs_{baseline}"]
                self.assertEqual((changes["lost"], changes["ties_added"]), (2, 2))
            changes = drawing["paired"][f"{core}_vs_{method}_with_canvas"]
            self.assertEqual((changes["lost"], changes["ties_added"]), (2, 2))
            self.assertEqual(drawing["variants"][method + "_no_canvas"]["unknown_reasons"],
                             {"tie": 2})
            primary = self.report["evaluation"]["paired"][f"{core}_vs_exact_no_canvas"]
            self.assertEqual(primary["gained"], 2)

    def test_two_identical_enrollments_tie_and_one_links_the_new_twin(self):
        twins = self.stress["identical"]
        new = self.stress["never_enrolled"]
        self.assertEqual((twins["pool_size"], new["pool_size"]), (2, 1))
        for name in ALL_METHODS:
            self.assertEqual(twins["variants"][name]["unknown_reasons"], {"tie": 2})
            self.assertEqual(new["variants"][name]["observed"]["false_links"], 1)

    def test_dropping_display_can_create_a_new_false_link(self):
        panel = self.stress["new_display_only"]
        self.assertEqual((panel["pool_size"], panel["cases"]["U"]["valid"]), (1, 1))
        for method in WEIGHTED:
            core = method + "_core"
            for baseline in ("exact_no_canvas", method + "_no_canvas"):
                changes = panel["cases"]["U"]["paired"][f"{core}_vs_{baseline}"]
                self.assertEqual((changes["false_links_added"], changes["gained"]), (1, 0))


class CliTests(unittest.TestCase):
    def test_json_and_short_summary_are_deterministic_and_aggregate_only(self):
        def output(*args):
            result = subprocess.run([sys.executable, "-m", "study.v3", *args],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotRegex(result.stdout, r"[0-9a-f]{32}")
            return result.stdout

        report = json.loads(output())
        self.assertEqual(report, example())
        summary = output("--summary")
        self.assertIn("synthetic", summary.lower())
        self.assertIn("unqualified", summary.lower())
        self.assertRegex(summary, r"20 planned returns.*19 attempted.*1 declined.*1 unverified")
        self.assertRegex(summary, r"18 eligible returns.*16 with decisions")
        self.assertRegex(summary, r"Unknowns include 1 failed collection and 1 missing decision.*"
                                  r"1 failed collection among 5 new queries")
        self.assertRegex(summary, r"two_state_core\s+7\s+1\s+10\s+2\s+3\s+2\s+0\b")
        self.assertIn("iOS Safari", summary)
        for method in WEIGHTED:
            self.assertRegex(summary, rf"{method}_core\s+2/2 correct.*1 gained.*0 lost")
        for policy in ALL_METHODS:
            self.assertIn(policy, summary)
