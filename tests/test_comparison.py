"""Offline paired comparisons on fabricated evidence and independent labels."""

import json
import subprocess
import sys
import unittest
from collections.abc import Mapping
from dataclasses import fields, is_dataclass, replace

from study.comparison import evaluate, fit_policies, seal
from study.comparison_example import example_inputs
from study.manifest import CHECKPOINTS
from study.metrics import Trial
from study.types import FitPair, Reference
from tests.test_weighted import observation, slot, wave_for


METHODS = {
    "exact_no_canvas", "exact_with_canvas",
    "three_state_no_canvas", "three_state_with_canvas",
    "two_state_no_canvas", "two_state_with_canvas",
}


class ExampleTests(unittest.TestCase):
    def example(self, *args):
        result = subprocess.run([sys.executable, "-m", "study.comparison", *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_fabricated_cli_keeps_both_lookalike_errors_out_of_the_evaluation(self):
        report = self.example()
        self.assertEqual((report["source"], report["verdict"]), ("synthetic", "unqualified"))
        self.assertEqual(report["fit_pool_size"], 100)
        main = report["evaluation"]
        self.assertEqual(main["pool_size"], 10)
        self.assertEqual(main["cases"]["U"]["valid"], 5)
        self.assertTrue(main["low_u"])
        self.assertEqual(main["enrollment"]["no_canvas"]["ambiguous_records"], 2)
        self.assertEqual(main["enrollment"]["with_canvas"]["incomplete_records"], 2)
        twins = report["stress"]["both_enrolled"]
        new = report["stress"]["never_enrolled"]
        self.assertEqual((twins["pool_size"], new["pool_size"]), (2, 1))
        for panel in (main, twins, new):
            self.assertEqual(set(panel["variants"]), METHODS)
        for name in METHODS:
            self.assertEqual(twins["variants"][name]["unknown_reasons"], {"tie": 2})
            self.assertEqual(new["variants"][name]["observed"]["false_links"], 1)
        self.assertNotIn("winner", report)

    def test_synthetic_panels_keep_opaque_handles_and_separate_households(self):
        pairs, _, *panels = example_inputs()
        households = {s.household_id for s in pairs[0].wave.manifest.rows}
        for wave, split, *_ in panels:
            selected = wave.assignments(split)
            members = {s.household_id for s in selected.values()}
            self.assertTrue(households.isdisjoint(members))
            households.update(members)
            for handle in wave.record_ids.values():
                self.assertRegex(handle, "^[0-9a-f]{32}$")

    def test_lookalike_panel_uses_the_same_platform_and_leaves_field_grid_unmeasured(self):
        report = self.example()
        both = report["stress"]["both_enrolled"]["platforms"]["Android Chrome"]
        self.assertEqual(both["enrolled"], 2)
        self.assertEqual(both["cases"]["N-S"]["valid"], 2)
        self.assertEqual(report["field_grid"]["status"], "unmeasured")

    def test_same_cell_recovers_two_ties_and_loses_two_genuine_returns(self):
        panel = self.example("--details")["evaluation"]
        cell = panel["cases"]["N-S"]
        self.assertEqual(cell["valid"], 5)
        self.assertEqual(cell["variants"]["exact_no_canvas"]["observed"]["correct"], 2)
        self.assertEqual(cell["variants"]["exact_with_canvas"]["observed"]["correct"], 2)
        paired = cell["paired"]["exact_with_canvas_vs_exact_no_canvas"]
        self.assertEqual((paired["gained"], paired["lost"]), (2, 2))
        self.assertEqual(paired["ties_removed"], 2)
        self.assertEqual(cell["paired"]["two_state_with_canvas_vs_three_state_with_canvas"]["gained"], 1)
        self.assertEqual(panel["cases"]["P-C"]["variants"]["exact_no_canvas"]["observed"]["wrong"], 1)

    def test_failed_and_absent_trials_retain_their_own_denominators(self):
        panel = self.example("--details")["evaluation"]
        same = panel["cases"]["P-S"]
        self.assertEqual([same[k] for k in ("planned", "attempted", "valid", "scoreable")],
                         [5, 4, 4, 2])
        self.assertEqual(same["dispositions"]["declined"], 1)
        missing = panel["platforms"]["macOS Safari"]["cases"]["P-S"]
        self.assertEqual((missing["status"], missing["valid"]), ("unmeasured", 0))
        for name in METHODS:
            reasons = same["variants"][name]["unknown_reasons"]
            self.assertEqual((reasons["collection_failed"], reasons["missing_decision"]), (1, 1))
            changed = panel["cases"]["P-C"]["variants"][name]
            self.assertEqual(changed["conservative"]["return_unknown"],
                             changed["observed"]["return_unknown"] + 1)
        new = panel["cases"]["U"]
        self.assertEqual(new["variants"]["exact_no_canvas"]["observed"]["false_links"], 2)
        self.assertEqual(new["paired"]["exact_with_canvas_vs_exact_no_canvas"]["false_links_removed"], 1)
        self.assertEqual(new["paired"]["two_state_no_canvas_vs_exact_no_canvas"]["false_links_added"], 1)

    def test_short_report_keeps_all_six_methods_and_evidence_warning(self):
        result = subprocess.run([sys.executable, "-m", "study.comparison", "--summary"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(len(result.stdout), 2000)
        self.assertIn("unqualified", result.stdout.lower())
        for name in METHODS:
            self.assertIn(name, result.stdout)
        self.assertNotRegex(result.stdout, r"[0-9a-f]{32}")


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.wave = wave_for([
            slot("fit-a", "a", "fit"), slot("fit-b", "b", "fit"),
            slot("aq", "a", "fit", network="same"), slot("bq", "b", "fit", network="same"),
            slot("secret-left", "left", "tuning"), slot("secret-right", "right", "tuning"),
            slot("secret-query", "left", "tuning", network="same"),
            slot("secret-skipped", "right", "tuning", network="changed"),
            slot("secret-u", "new", "tuning", role="unseen"),
        ])
        ids = dict(self.wave.record_ids)
        del ids["visit-secret-skipped"]
        self.wave = replace(self.wave, name="secret-wave", record_ids=ids)
        a, b = observation(*[1] * 5), observation(*[2] * 5)
        self.fit_pool = Reference("fit-a", a), Reference("fit-b", b)
        self.pairs = [FitPair(self.wave, "aq", a), FitPair(self.wave, "bq", b)]
        self.policies = fit_policies(self.pairs, self.fit_pool)
        self.pool = Reference("secret-left", a), Reference("secret-right", b)
        self.queries = {"secret-query": a, "secret-u": None}
        self.trials = (
            Trial("secret-query", "N-S", "iOS Safari", "valid", "secret-reason", True, "secret-left"),
            Trial(None, "N-C", "iOS Safari", "withdrawn", None, False, None),
            Trial("secret-u", "U", "iOS Safari", "collection_failed", None, True, None),
        )
        self.sealed = seal(self.policies, self.pool, self.queries)

    def test_analyst_rejects_aliases_metadata_and_missing_handles(self):
        for key in (None, "", " ", " secret-query", "secret-left"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                seal(self.policies, self.pool, {key: None})
        for bad in ([], {"secret-query": {"platform": "iOS Safari"}}):
            with self.subTest(), self.assertRaises(ValueError):
                seal(self.policies, self.pool, bad)

    def test_evaluator_refuses_different_wave_or_fit_assignments(self):
        ids = dict(self.wave.record_ids)
        ids["visit-fit-b"] = "unrelated"
        for other in (replace(self.wave, name="another-wave"), replace(self.wave, record_ids=ids)):
            with self.subTest(), self.assertRaises(ValueError):
                evaluate(self.sealed, other, self.trials)

    def test_analyst_refuses_mixed_fits_or_mislabeled_method(self):
        wave = replace(self.wave, name="another-wave")
        other = fit_policies([replace(p, wave=wave) for p in self.pairs], self.fit_pool)
        for model in (other.two_state, self.policies.three_state,
                      replace(self.policies.two_state, fit_stamp="0" * 64)):
            with self.subTest(), self.assertRaises((TypeError, ValueError)):
                replace(self.policies, two_state=model)

    def test_fits_cannot_mix_different_queries_from_the_same_roster(self):
        a, b = self.pairs
        shifted = fit_policies([replace(a, query=b.query), replace(b, query=a.query)], self.fit_pool)
        other = seal(shifted, self.pool, self.queries)
        for method in ("two_state", "three_state"):
            name = method + "_no_canvas"
            self.assertEqual(self.sealed.predictions[name]["secret-query"].ref_id, "secret-left")
            self.assertEqual(other.predictions[name]["secret-query"].ref_id, "secret-right")
            with self.subTest(method=method), self.assertRaises((TypeError, ValueError)):
                replace(self.policies, **{method: getattr(shifted, method)})

    def test_saved_results_identify_the_validated_panel_without_the_cli_wrapper(self):
        pairs, refs, *panels = example_inputs()
        policies = fit_policies(pairs, refs)
        for panel, expected in zip(panels, ("tuning", "challenge", "challenge"), strict=True):
            wave, split, pool, queries, trials = panel
            report = evaluate(seal(policies, pool, queries), wave, trials, split=split)
            with self.subTest(expected=expected):
                self.assertEqual(report.get("split"), expected)

    def test_split_roster_and_every_assigned_anchor_are_required(self):
        for bad in (dict(split="fit"), dict(split="challenge"), dict(split="blind"),
                    dict(split="pilot"), dict(checkpoint=CHECKPOINTS[1])):
            with self.subTest(), self.assertRaises(ValueError):
                evaluate(self.sealed, self.wave, self.trials, **bad)
        for pool in (self.fit_pool, self.pool[:1], self.pool + self.fit_pool):
            with self.subTest(), self.assertRaises(ValueError):
                evaluate(seal(self.policies, pool, self.queries), self.wave, self.trials)

    def test_rejects_incorrect_label_failed_join_or_omitted_withdrawal(self):
        first, skipped, new = self.trials
        for bad in ((first, new), (first, replace(skipped, case="N-S"), new),
                    (replace(first, expected_ref="fit-b"), skipped, new),
                    (replace(first, expected_ref="secret-right"), skipped, new),
                    (replace(first, platform="Android Chrome"), skipped, new),
                    (first, skipped, replace(new, status="valid")),
                    (first, skipped, replace(new, id="secret-foreign"))):
            with self.subTest(), self.assertRaises(ValueError):
                evaluate(self.sealed, self.wave, bad)

    def test_unresolved_new_attempt_is_a_conservative_error_even_in_an_empty_cell(self):
        ids = dict(self.wave.record_ids)
        del ids["visit-secret-u"]
        wave = replace(self.wave, record_ids=ids)
        trials = (*self.trials[:2], Trial(None, "U", "iOS Safari", "unverified", None, True, None))
        sealed = seal(self.policies, self.pool, {"secret-query": self.queries["secret-query"]})
        result = evaluate(sealed, wave, trials)["cases"]["U"]
        self.assertEqual((result["status"], result["attempted"], result["valid"]), ("unmeasured", 1, 0))
        self.assertIn("variants", result)
        for variant in result["variants"].values():
            self.assertEqual(variant["conservative"]["false_links"], 1)

    def test_join_cannot_publish_free_text_or_rewrite_sealed_decisions(self):
        baseline = "exact_no_canvas"
        predictions = self.sealed.predictions
        self.queries.clear()
        with self.assertRaises(TypeError):
            predictions[baseline]["secret-query"] = None
        with self.assertRaises(TypeError):
            predictions["secret-method"] = predictions[baseline]
        first = evaluate(self.sealed, self.wave, self.trials)
        handles = dict(self.wave.record_ids)
        handles["visit-secret-left"] = "secret-right"
        handles["visit-secret-right"] = "secret-left"
        relabeled = (replace(self.trials[0], expected_ref="secret-right"), *self.trials[1:])
        second = evaluate(self.sealed, replace(self.wave, record_ids=handles), relabeled)
        self.assertEqual(first["variants"][baseline]["observed"]["correct"], 1)
        self.assertEqual(second["variants"][baseline]["observed"]["wrong"], 1)
        self.assertEqual(predictions[baseline]["secret-query"].ref_id, "secret-left")
        for report in (first, second):
            self.assertNotIn("secret-", json.dumps(report))
            self.assertNotRegex(json.dumps(report), r"[0-9a-f]{32}")
        # Decisions and counts must be computed by the analyst stage. Neither
        # arbitrary method names nor free-text unknown reasons may be substituted.
        bad = dict(predictions)
        bad["secret-method"] = bad[baseline]
        with self.assertRaises((TypeError, ValueError)):
            evaluate(replace(self.sealed, predictions=bad), self.wave, self.trials)

    def test_sealed_result_does_not_retain_observation_values(self):
        def contents(obj):
            if is_dataclass(obj):
                return {f.name: getattr(obj, f.name) for f in fields(obj)}
            return dict(obj) if isinstance(obj, Mapping) else list(obj)

        data = json.dumps(self.sealed, default=contents)
        self.assertNotRegex(data, r"0{63}[12]")

    def test_paired_wrong_link_is_not_a_genuine_recovery(self):
        altered = {**self.queries, "secret-query": observation(2, 2, 2, 7, 7)}
        for floor, wrong in ((0, 1), (15, 0)):
            policies = fit_policies(self.pairs, self.fit_pool, minimum=floor)
            frozen = seal(policies, self.pool, altered)
            report = evaluate(frozen, self.wave, self.trials)
            change = report["paired"]["two_state_no_canvas_vs_exact_no_canvas"]
            self.assertEqual((change["wrong_added"], change["gained"]), (wrong, 0))

    def test_unassigned_anchor_changes_actual_pool_size_without_erasing_planned_slot(self):
        ids = dict(self.wave.record_ids)
        del ids["visit-secret-right"]
        wave = replace(self.wave, record_ids=ids)
        frozen = seal(self.policies, self.pool[:1], self.queries)
        report = evaluate(frozen, wave, self.trials)
        self.assertEqual(report["pool_size"], 1)
        self.assertEqual(report["platforms"]["iOS Safari"]["enrolled"], 1)
        self.assertEqual(report["enrollment"].get("planned"), 2)
        self.assertEqual(report["enrollment"]["unassigned"], 1)
        self.assertEqual(report["platforms"]["iOS Safari"]["planned_enrollments"], 2)

    def test_invalid_thresholds_cannot_be_frozen(self):
        for invalid in (dict(minimum=-1), dict(gap=float("nan")), dict(minimum="secret")):
            with self.subTest(), self.assertRaises(ValueError):
                fit_policies(self.pairs, self.fit_pool, **invalid)
