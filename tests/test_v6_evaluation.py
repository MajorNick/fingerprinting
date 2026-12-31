"""Run complete and damaged panels across the same coordinator and scorer boundary."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class ComparisonTests(unittest.TestCase):
    def test_unreadable_genuine_and_rival_leave_the_wrong_link_visible(self):
        from ops.v6.rehearsal import rehearse, run, sample
        rows = sample("android", "complete")
        before = run("android", rows)["views"]["full"]["methods"]["C4"]
        rows["B05-S"]["observation"]["fields"]["depth"] = dict(status="unsupported")
        data = run("android", rows)
        full = data["views"]["full"]["methods"]["C4"]
        self.assertEqual((full["planned"], full["comparable"], full["coverage"]), (15, 15, 1))
        for query, outcome in (("B01-P", "correct"), ("B05-P", "wrong")):
            self.assertEqual(before["cases"][query]["reason"], "tie")
            case = full["cases"][query]
            self.assertEqual((case["actual"], case["intended"], case["readable"]), (15, 15, 14))
            self.assertEqual((case["outcome"], case["selected"]), (outcome, "B01"))
            self.assertEqual(case["comparison"], "reduced")
        self.assertEqual(full["comparisons"]["complete"],
                         dict(queries=0, correct=0, wrong=0, unknown=0, accuracy=None))
        self.assertEqual(full["comparisons"]["reduced"],
                         dict(queries=15, correct=4, wrong=1, unknown=10, accuracy=4/15))
        self.assertEqual(before["comparisons"]["complete"]["accuracy"], 3/15)
        self.assertEqual(data["decision"]["illustration"], "inconclusive")
        self.assertEqual(rehearse("android", "reduced-gallery")["views"], data["views"])

    def test_missing_query_time_retains_planned_pool_and_blocks_completion(self):
        from ops.v6.rehearsal import run, sample
        for panel, query, scope, size in (
            ("android", "B05-P", "chronological", 2),
            ("android", "B10-H", "withheld", 15),
            ("android", "B10-H", "fold_A_withheld", 5),
            ("safari-private", "SP02-P", "pair_1_chronological", 2),
        ):
            rows = sample(panel, "complete")
            rows[query] = dict(status="interrupted", issued=True, attempted=None)
            for name, method in run(panel, rows)["views"][scope]["methods"].items():
                with self.subTest(panel=panel, query=query, scope=scope, method=name):
                    case = method["cases"][query]
                    self.assertFalse(case["gallery_complete"])
                    self.assertFalse(case["pool_resolved"])
                    self.assertEqual((case["actual"], case["readable"], case["intended"]), (0, 0, size))
                    self.assertEqual((case["reason"], case["comparison"]), ("interrupted", "unavailable"))
                    self.assertFalse(method["complete_gallery"])
                    self.assertEqual(method["comparisons"]["complete"]["queries"], method["planned"]-1)

    def test_observed_order_and_blocked_clocks(self):
        from ops.v6.rehearsal import run, sample
        rows = sample("android", "complete")
        rows["B05-S"]["at"] = rows["B01-P"]["at"] - 1
        case = run("android", rows)["views"]["chronological"]["methods"]["C4"]["cases"]["B01-P"]
        self.assertEqual((case["actual"], case["intended"], case["reason"]), (2, 2, "tie"))
        rows["B05-S"]["at"] += 1
        case = run("android", rows)["views"]["chronological"]["methods"]["C4"]["cases"]["B01-P"]
        self.assertEqual(case["reason"], "clock_unresolved")
        self.assertFalse(case["gallery_complete"])
        self.assertFalse(case["pool_resolved"])
        self.assertEqual(case["comparison"], "unavailable")

    def test_reduced_and_complete_counts_follow_method_and_scope(self):
        from ops.v6.rehearsal import run, sample
        rows = sample("android", "complete")
        rows["B05-S"]["observation"]["fields"]["depth"] = dict(status="unsupported")
        views = run("android", rows)["views"]
        for scope, name, complete, reduced in (
            ("remove_own", "C4", 1, 14), ("enrollment_removal", "C4", 0, 14),
            ("withheld", "C4M", 0, 3), ("fold_A_withheld", "C4", 0, 1),
            ("fold_A_returns", "C4", 0, 5), ("fold_A_returns", "FS4", 5, 0),
            ("fold_B_returns", "C4", 5, 0),
        ):
            with self.subTest(scope=scope, method=name):
                method = views[scope]["methods"][name]
                parts = method["comparisons"]
                self.assertEqual(parts["complete"]["queries"], complete)
                self.assertEqual(parts["reduced"]["queries"], reduced)
                self.assertEqual(complete+reduced, method["comparable"])
        removal = views["remove_own"]["methods"]["C4"]
        self.assertEqual(removal["cases"]["B05-P"]["comparison"], "complete")
        self.assertEqual(removal["comparisons"]["complete"]["wrong"], 1)
        self.assertEqual(removal["comparisons"]["reduced"]["wrong"], 6)
        rows["B05-S"] = dict(status="collection_failed", issued=True, attempted=True)
        views = run("android", rows)["views"]
        for scope in ("fold_A_returns", "fold_A_withheld"):
            fs = views[scope]["methods"]["FS4"]
            self.assertEqual(fs["comparable"], 0)
            self.assertEqual({c["comparison"] for c in fs["cases"].values()}, {"unavailable"})
        self.assertEqual(views["withheld"]["methods"]["C4"]["cases"]["B10-H"]["actual"], 14)

    def test_safari_and_missing_major_pair_the_same_queries_across_different_pools(self):
        from ops.v6.rehearsal import rehearse, run, sample
        rows = sample("safari-normal", "complete")
        rows["SN02-S"]["observation"]["fields"]["depth"] = dict(status="unsupported")
        views = run("safari-normal", rows)["views"]
        for scope, complete, reduced in (("full", 0, 6), ("pair_1", 0, 2), ("pair_1_rival", 1, 1),
                                         ("pair_1_chronological", 0, 1)):
            a, b = (views[scope]["methods"][k] for k in ("C4", "C3"))
            self.assertEqual(a["cases"].keys(), b["cases"].keys())
            self.assertEqual(a["comparisons"]["complete"]["queries"], complete)
            self.assertEqual(a["comparisons"]["reduced"]["queries"], reduced)
            self.assertEqual(b["comparisons"]["complete"]["queries"], b["planned"])
        full = rehearse("android", "missing-rival")["views"]["full"]
        a, b = (full["methods"][k] for k in ("C4", "C4M"))
        self.assertEqual(a["cases"].keys(), b["cases"].keys())
        self.assertEqual(a["comparisons"]["complete"]["queries"], 15)
        self.assertEqual(b["comparisons"]["reduced"]["queries"], 13)
        self.assertEqual(b["comparisons"]["complete"]["queries"], 0)
        self.assertEqual(full["changes"]["C4-C4M"]["unavailable"], ["B01-P", "B05-P"])
        for p in ("B01-P", "B05-P"):
            self.assertEqual(b["cases"][p]["reason"], "missing_rival_major")
            self.assertEqual(b["cases"][p]["comparison"], "unavailable")

    def test_three_invented_symbols_leave_two_new_removal_errors(self):
        from collections import Counter
        from ops.v6.rehearsal import rehearse, sample
        rows = sample("android", "three-symbol")
        symbols = {p: row["observation"]["fields"]["androidMajor"]["token"] for p, row in rows.items()}
        self.assertEqual(len(set(symbols.values())), 3)
        self.assertEqual(sorted(Counter(s for p, s in symbols.items() if p.endswith("-S")).values()), [5]*3)
        data = rehearse("android", "three-symbol")
        self.assertEqual(data["enrollment"]["C4M"]["collisions"], [["B26", "B29"]])
        full = data["views"]["full"]["methods"]
        self.assertEqual([full[m]["comparisons"]["complete"]["correct"] for m in ("C4", "C4M")], [3, 13])
        decision = data["decision"]
        self.assertEqual(decision["wrong_counts"]["remove_own"],
                         dict(c4=8, new_wrong=2, wrong_avoided=8, both_wrong=0, residual_wrong=2))
        self.assertEqual(decision["new_wrong"]["remove_own"], ["B26-P", "B29-P"])
        self.assertEqual(decision["illustration"], "do_not_advance")
        self.assertEqual(decision["reasons"], ["new_wrong"])

    def test_repeat_errors_stay_visible_beside_a_favorable_illustration(self):
        from ops.v6.rehearsal import rehearse, sample
        data = rehearse("android", "retained-errors")
        expected = {"B10-H": "B09", "B13-H": "B02", "B04-H": "B03"}
        for result in data["views"]["withheld"]["methods"].values():
            self.assertEqual({p: c["selected"] for p, c in result["cases"].items()}, expected)
            self.assertEqual(result["comparisons"]["complete"]["wrong"], 3)
        decision = data["decision"]
        self.assertEqual(decision["wrong_counts"]["withheld"],
                         dict(c4=3, new_wrong=0, wrong_avoided=0, both_wrong=3, residual_wrong=3))
        self.assertEqual(decision["residual_wrong"]["withheld"], sorted(expected))
        self.assertEqual(decision["illustration"], "replicate_feature")
        self.assertEqual(decision["recommendation"], "simulation_only")
        for panel in ("safari-normal", "safari-private"):
            for scenario in ("three-symbol", "reduced-gallery", "retained-errors"):
                with self.subTest(panel=panel, scenario=scenario), self.assertRaises(ValueError):
                    sample(panel, scenario)


class PanelTests(unittest.TestCase):
    def test_attempt_denominators_exclude_withdrawals_and_propagate_unknowns(self):
        from ops.v6.rehearsal import rehearse, sample, run
        interrupted = rehearse("android", "interrupted")
        self.assertEqual(interrupted["coverage"]["attempted"], 5)
        self.assertEqual(interrupted["coverage"]["issued"], 6)
        self.assertEqual(interrupted["coverage"]["attempts_unknown"], 1)
        rows = sample("android", "complete")
        for step in "SRP":
            rows["B02-"+step] = dict(status="withdrawn")
        rows["B05-P"] = dict(status="cancelled", issued=True, attempted=None)
        report = run("android", rows)
        coverage = report["coverage"]
        self.assertEqual(coverage["dispositions"]["withdrawn"], 3)
        self.assertEqual(coverage["issued"], 45)
        self.assertEqual(coverage["attempted"], 44)
        self.assertEqual(coverage["attempts_unknown"], 1)
        full = report["views"]["full"]["methods"]["C4M"]
        self.assertEqual(full["issued"], 14)
        self.assertEqual(full["attempted"], 13)
        self.assertEqual(full["attempts_unknown"], 1)
        self.assertGreater(full["selected"], 0)
        self.assertIsNone(full["selected_per_attempt"])
        for source in (report["positions"], full["cases"]):
            self.assertIsNone(source["B02-P"]["issued"])
            self.assertIsNone(source["B02-P"]["attempted"])
            self.assertIs(source["B05-P"]["issued"], True)
            self.assertIsNone(source["B05-P"]["attempted"])
        rows["B05-P"]["attempted"] = False
        resolved = run("android", rows)["views"]["full"]["methods"]["C4M"]
        self.assertEqual(resolved["attempts_unknown"], 0)
        self.assertEqual(resolved["selected_per_attempt"], full["selected"]/13)

    def test_attempt_stages_require_explicit_consistent_evidence(self):
        from ops.v6.rehearsal import sample, run
        rows = sample("android", "complete")
        accepted = rows["B01-P"]
        absent = dict(status="interrupted", issued=True, attempted=None)
        bad = [{k: v for k, v in row.items() if k != field}
               for row in (accepted, absent) for field in ("issued", "attempted")]
        bad.extend([dict(accepted, attempted=False), dict(accepted, issued=False),
                    dict(accepted, attempted=None), dict(accepted, attempted=1),
                    dict(absent, issued=1), dict(absent, attempted="unknown"),
                    dict(absent, issued=False), dict(absent, issued=False, attempted=True),
                    dict(absent, status="storage_rejected", attempted=False),
                    dict(absent, status="collection_failed"), dict(absent, hidden=True),
                    dict(absent, status="declined", attempted=True),
                    dict(absent, status="not_attempted", attempted=True),
                    dict(absent, status="missed_window", attempted=False),
                    dict(absent, status="withdrawn")])
        for i, row in enumerate(bad):
            rows["B01-P"] = row
            with self.subTest(index=i), self.assertRaises(ValueError):
                run("android", rows)

    def test_malformed_query_stage_cannot_restore_an_unresolved_rate(self):
        from ops.v6.rehearsal import rehearse
        from study.v6.metrics import summarize
        cases = rehearse("android", "interrupted")["views"]["full"]["methods"]["C4M"]["cases"]
        unknown = cases["B05-P"]
        for key in ("issued", "attempted"):
            cases["B05-P"] = {k: v for k, v in unknown.items() if k != key}
            with self.subTest(omitted=key), self.assertRaises(ValueError):
                summarize(cases)
        for extra in (dict(issued=False), dict(issued=None), dict(attempted="unknown"),
                      dict(attempted=0), dict(issued=1), dict(reason="storage_rejected", attempted=False)):
            cases["B05-P"] = dict(unknown, **extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                summarize(cases)

    def test_complete_android_does_not_claim_real_evidence(self):
        result = subprocess.run([sys.executable, "-m", "ops.v6", "rehearse", "--panel", "android",
                                 "--scenario", "complete"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["source"], "synthetic")
        self.assertEqual(data["live"], "not_run")
        self.assertEqual(data["qualification"], "blocked")
        self.assertIs(data["serving_enabled"], False)
        self.assertEqual(data["recommendation"], "simulation_only")
        self.assertEqual(data["coverage"]["planned"], 48)
        self.assertTrue(data["complete"])
        self.assertEqual(data["decision"]["illustration"], "replicate_feature")
        self.assertEqual(data["pairs"]["counts"]["split_and_repeated"], 10)
        self.assertEqual(data["pairs"]["both_unique"], 10)
        self.assertEqual(data["enrollment"]["C4"]["singletons"], 3)
        self.assertEqual(data["enrollment"]["C4M"]["singletons"], 15)
        self.assertEqual(data["views"]["full"]["methods"]["C4"]["correct"], 3)
        self.assertEqual(data["views"]["full"]["methods"]["C4M"]["correct"], 15)
        self.assertEqual(data["views"]["withheld"]["methods"]["C4M"]["wrong"], 0)
        self.assertEqual(data["views"]["remove_own"]["methods"]["C4"]["wrong"], 8)
        self.assertEqual(data["views"]["enrollment_removal"]["methods"]["C4"]["wrong"], 8)
        self.assertEqual(data["views"]["chronological"]["methods"]["C4"]["cases"]["B01-P"]["actual"], 1)
        self.assertEqual(data["views"]["chronological"]["methods"]["C4"]["cases"]["B21-P"]["actual"], 15)
        self.assertEqual(set(data["former_singletons"]), {"B02", "B03", "B09"})
        for fold in "ABC":
            for scope, steps in (("returns", "P"*5), ("withheld", "H")):
                view = data["views"]["fold_"+fold+"_"+scope]
                self.assertEqual(set(view["methods"]), {"C4", "C4M", "FS4"})
                for method in view["methods"].values():
                    self.assertEqual(method["planned"], len(steps))
                    self.assertEqual({c["actual"] for c in method["cases"].values()}, {5})
                    self.assertEqual({q[-1] for q in method["cases"]}, set(steps))
            self.assertEqual(data["folds"][fold]["training"], 10)

    def test_seven_ordered_pair_outcomes_and_third_rival(self):
        from ops.v6.rehearsal import sample, run
        for expected in ("baseline_incomplete", "already_separate", "major_unavailable", "still_tied",
                         "split_return_unverified", "split_unstable", "split_and_repeated", "third_rival"):
            rows = sample("android", "complete")
            def field(pos, name):
                return rows[pos]["observation"]["fields"][name]
            def change(pos, name, value):
                rows[pos]["observation"]["fields"][name] = value
            if expected == "baseline_incomplete":
                change("B01-S", "touch", dict(status="blocked"))
            elif expected == "already_separate":
                change("B01-S", "resolution", field("B02-S", "resolution"))
            elif expected == "major_unavailable":
                change("B01-S", "androidMajor", dict(status="unsupported"))
            elif expected == "still_tied":
                change("B01-S", "androidMajor", field("B05-S", "androidMajor"))
            elif expected == "split_return_unverified":
                rows["B05-P"]["context"]["teardown"] = False
            elif expected == "split_unstable":
                change("B01-P", "androidMajor", field("B05-P", "androidMajor"))
            elif expected == "third_rival":
                rows["B02-S"]["observation"] = deepcopy(rows["B01-S"]["observation"])
            data = run("android", rows)
            pair = data["pairs"]["items"]["B01/B05"]
            with self.subTest(expected=expected):
                self.assertEqual(sum(data["pairs"]["counts"].values()), 10)
                self.assertEqual(pair["category"], "split_and_repeated" if expected == "third_rival" else expected)
                self.assertEqual(pair["both_unique"], expected == "split_and_repeated")
                if expected == "third_rival":
                    self.assertIn(["B01", "B02"], data["new_collisions"])
                if expected == "split_unstable":
                    self.assertIn("B01-P", data["decision"]["new_wrong"]["full"])
                    self.assertEqual(data["decision"]["illustration"], "do_not_advance")
                if expected == "baseline_incomplete":
                    self.assertIsNone(data["enrollment"]["C4"]["ceiling"])
                    self.assertEqual(data["enrollment"]["C4"]["complete"], 14)
                    self.assertEqual(data["decision"]["illustration"], "inconclusive")

    def test_denominators_unavailable_rivals_no_success_by_omission(self):
        from ops.v6.rehearsal import rehearse, sample, run
        data = rehearse("android", "missing-rival")
        self.assertTrue(data["baseline_complete"])
        self.assertFalse(data["complete"])
        self.assertEqual(data["views"]["full"]["methods"]["C4M"]["cases"]["B01-P"]["reason"],
                         "missing_rival_major")
        self.assertEqual(data["decision"]["illustration"], "inconclusive")
        data = rehearse("android", "interrupted")
        self.assertEqual(data["coverage"]["planned"], 48)
        self.assertFalse(data["complete"])
        self.assertEqual(data["decision"]["illustration"], "inconclusive")
        rows = sample("android", "complete")
        rows["B01-R"] = dict(status="collection_failed", issued=True, attempted=True)
        rows["B05-P"] = dict(status="collection_failed", issued=True, attempted=True)
        rows["B03-S"] = dict(status="private_unavailable", issued=False, attempted=False)
        data = run("android", rows)
        self.assertFalse(data["complete"])
        self.assertFalse(data["baseline_complete"])
        full = data["views"]["full"]["methods"]["C4"]
        self.assertEqual(full["cases"]["B01-P"]["reason"], "tie")
        self.assertEqual(full["cases"]["B05-P"]["reason"], "collection_failed")
        self.assertEqual(full["cases"]["B05-P"]["outcome"], "unknown")
        self.assertEqual(full["cases"]["B01-P"]["actual"], 14)
        self.assertFalse(full["complete_gallery"])
        self.assertEqual(full["correct"] + full["wrong"] + full["unknown"], full["eligible"])
        self.assertFalse(data["folds"]["B"]["available"])
        empty = run("android", {p: dict(status="not_attempted", issued=False, attempted=False) for p in rows})
        self.assertIsNone(empty["views"]["full"]["methods"]["C4"]["correct_rate"])
        self.assertEqual(empty["stability"]["P"]["C4"]["unavailable"], 15)
        self.assertIsNone(empty["stability"]["P"]["C4"]["same_comparable"])

    def test_no_information_residual_harm_and_lost_correct(self):
        from ops.v6.rehearsal import rehearse, sample, run
        rows = sample("android", "complete")
        for pos, row in rows.items():
            row["observation"]["fields"]["resolution"]["token"] = f"{int(pos[1:3]):064x}"
        self.assertEqual(run("android", rows)["decision"]["illustration"], "inconclusive")
        tied = rehearse("android", "all-tied")
        self.assertEqual(tied["decision"]["illustration"], "do_not_advance")
        unstable = rehearse("android", "unstable")
        self.assertEqual(unstable["enrollment"]["C4M"]["singletons"], 15)
        self.assertEqual(unstable["views"]["full"]["methods"]["C4M"]["correct"], 0)
        self.assertEqual(set(unstable["decision"]["lost_correct"]), {"B02-P", "B03-P", "B09-P"})
        self.assertEqual(unstable["decision"]["illustration"], "do_not_advance")
        rows = sample("android", "complete")
        rows["B10-H"]["observation"] = deepcopy(rows["B02-S"]["observation"])
        data = run("android", rows)
        self.assertIn("B10-H", data["decision"]["residual_wrong"]["withheld"])
        rows["B10-H"]["observation"] = deepcopy(rows["B01-S"]["observation"])
        data = run("android", rows)
        self.assertIn("B10-H", data["decision"]["new_wrong"]["withheld"])
        self.assertEqual(data["decision"]["illustration"], "do_not_advance")

    def test_safari_separate_pairs_display_drift_and_tie(self):
        from ops.v6.rehearsal import rehearse
        drift = rehearse("safari-normal", "display-drift")
        self.assertEqual(drift["coverage"]["planned"], 18)
        self.assertEqual(drift["stability"]["P"]["resolution"]["different"], 6)
        self.assertEqual(drift["stability"]["P"]["display"]["first_only"], 6)
        self.assertEqual(drift["stability"]["R"]["resolution"]["same"], 6)
        self.assertEqual(set(drift["views"]["full"]["methods"]), {"C4", "C3"})
        for i in (1, 2, 3):
            key = f"pair_{i}"
            self.assertEqual(drift["views"][key]["methods"]["C4"]["planned"], 2)
            self.assertEqual(drift["views"][key+"_chronological"]["methods"]["C4"]["eligible"], 1)
            self.assertEqual(drift["views"][key+"_rival"]["methods"]["C3"]["wrong"], 2)
        private = rehearse("safari-private", "all-tied")
        self.assertEqual(private["views"]["full"]["methods"]["C4"]["reasons"], {"tie": 6})
        self.assertEqual(private["recommendation"], "exploratory_only")
        self.assertNotIn("FS4", json.dumps(private))
        self.assertNotIn("C4M", json.dumps(private))
        self.assertNotIn("androidMajor", private["stability"]["P"])

    def test_device_info_requires_minor_only_for_safari_and_exact_continuity(self):
        from ops.v6.rehearsal import sample, run
        for panel, slot, version, expected in (
            ("android", "B01", "15", "accepted"),
            ("android", "B05", "13.1", "accepted"),
            ("android", "B05", "13.1.2", "accepted"),
            ("android", "B05", "13.1.2 beta", "configuration_mismatch"),
            ("android", "B05", "15", "configuration_mismatch"),
            ("safari-normal", "SN01", "16", "configuration_mismatch"),
            ("safari-private", "SP01", "16.5.1", "accepted"),
        ):
            with self.subTest(panel=panel, version=version):
                rows = sample(panel, "complete")
                for step in "SRP":
                    rows[slot+"-"+step]["context"]["version"] = version
                positions = run(panel, rows)["positions"]
                for step in "SRP":
                    self.assertEqual(positions[slot+"-"+step]["status"], expected)
        rows = sample("android", "complete")
        rows["B01-P"]["context"]["version"] = "15"
        self.assertEqual(run("android", rows)["positions"]["B01-P"]["status"], "configuration_mismatch")

    def test_clock_window_visibility_and_configuration(self):
        from ops.v6.rehearsal import sample, run
        base = sample("android", "complete")
        for gap, reason in ((29, "off_window"), (30, "accepted"), (299, "accepted"),
                             (300, "accepted"), (600, "accepted"), (601, "off_window")):
            rows = deepcopy(base)
            rows["B01-P"]["at"] = rows["B01-S"]["at"] + gap
            data = run("android", rows)
            self.assertEqual(data["positions"]["B01-P"]["status"], reason)
            if reason == "accepted":
                self.assertEqual(data["positions"]["B01-P"]["band"],
                                 "30–299" if gap < 300 else "300–600")
        for pos, part, key, value, expected in (
            ("B05-P", "context", "mode", "normal", "mode_mismatch"),
            ("B05-P", "context", "continuity", False, "continuity_lost"),
            ("B05-P", "context", "teardown", False, "teardown_unverified"),
            ("B05-S", "context", "model", "other", "configuration_mismatch"),
            ("B05-S", "context", "version", "16.0", "configuration_mismatch"),
            ("B05-R", None, "at", base["B05-S"]["at"], "clock_unresolved"),
        ):
            rows = deepcopy(base)
            obj = rows[pos][part] if part else rows[pos]
            obj[key] = value
            data = run("android", rows)
            self.assertEqual(data["positions"][pos]["status"], expected)
            self.assertFalse(data["complete"])
        rows = deepcopy(base)
        rows["B05-S"]["at"] = rows["B01-P"]["at"]
        data = run("android", rows)
        self.assertEqual(data["views"]["chronological"]["methods"]["C4"]["cases"]["B01-P"]["reason"],
                         "clock_unresolved")
        rows = deepcopy(base)
        rows["B01-P"]["quality"]["storage"]["cache"] = "unavailable"
        data = run("android", rows)
        self.assertEqual(data["coverage"]["limited"], 1)
        self.assertFalse(data["complete"])
        self.assertEqual(data["stability"]["P"]["C4"]["same"], 14)
        self.assertEqual(data["limited_diagnostic"]["stability"]["P"]["C4"]["same"], 15)
        rows["B01-S"]["quality"]["storage"]["cache"] = "unavailable"
        with self.assertRaises(ValueError):
            run("android", rows)

    def test_bad_join_hidden_fields_private_refusal_and_no_catalog_shortcut(self):
        from ops.v6.rehearsal import sample, run
        base = sample("android", "complete")
        for key, value in [("build", "0"*64), ("scope", "0"*64), ("unexpected", True),
                           ("status", "uncertain"), ("at", True)]:
            rows = deepcopy(base)
            rows["B01-R"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                run("android", rows)
        for rows in (dict(base, foreign=base["B01-P"]), {p:r for p,r in base.items() if p != "B01-P"}):
            with self.assertRaises(ValueError):
                run("android", rows)
        rows = deepcopy(base)
        rows["B02-P"]["observation"]["fields"]["androidMajor"] = dict(status="skipped")
        rows["B02-P"]["consent"]["androidMajor"] = False
        data = run("android", rows)
        self.assertTrue(data["baseline_complete"])
        self.assertFalse(data["complete"])
        self.assertEqual(data["views"]["full"]["methods"]["C4M"]["cases"]["B02-P"]["reason"], "missing_major")
        rows["B02-P"]["observation"]["fields"]["androidMajor"] = dict(status="absent")
        with self.assertRaises(ValueError):
            run("android", rows)

    def test_order_metadata_and_sealed_ids(self):
        from ops.v6.rehearsal import sample, run
        from study.v6 import evaluate
        from study.v6.metrics import reconcile, transitions
        sample_rows = sample("android", "complete")
        before = run("android", sample_rows)
        for row in sample_rows.values():
            row["at"] += 8
            row["context"]["version"] = row["context"]["version"].split(".")[0]+".2"
        shuffled = dict(reversed(sample_rows.items()))
        self.assertEqual(before["views"], run("android", shuffled)["views"])
        for a, b, c in ((["a"], [], []), (["a"], ["a"], []), (["a", "a"], ["a"], ["a"]),
                        (["a"], ["a", "a"], ["a"]), (["a"], ["a"], ["b"])):
            with self.assertRaises(ValueError):
                reconcile(a, b, c)
        with patch.object(evaluate, "seal", return_value={}), self.assertRaises(ValueError):
            run("android", sample_rows)
        a = dict(outcome="wrong", reason="unique", selected="B01")
        b = dict(a, selected="B02")
        self.assertEqual(transitions({"x": a}, {"x": b})["changed_wrong"], ["x"])

    def test_legacy_incomplete_inputs_cannot_become_rejections(self):
        from tests.test_select import fixture
        from tests.test_metrics import panel
        from study.types import Decision
        from study.v6.metrics import reconcile
        run = fixture(unseen=4605)
        rows, decisions, _ = panel()
        query_ids = {t.id for t in run.trials}
        expected = {t.id for t in rows}
        complete = {i: decisions.get(i, Decision(None, "tie")) for i in expected}
        reconcile(query_ids, run.queries, query_ids)
        reconcile(expected, expected, complete)
        for count in (1, 4605):
            missing = {f"u{i}" for i in range(count)}
            with self.assertRaises(ValueError):
                reconcile(query_ids, set(run.queries)-missing, query_ids)
            with self.assertRaises(ValueError):
                reconcile(expected, expected, set(complete)-{"idunseen"+str(i) for i in range(count)})

    def test_network_never_implied_by_verified_start(self):
        from tests.v5_support import EPOCH, setup, build
        from ops.v5.intake import snapshot
        from ops.v5.adjudicate import adjudicate
        from ops.v6.adjudicate import preflight
        state, packet = setup()
        with tempfile.TemporaryDirectory() as tmp:
            file = build(Path(tmp)/"intake.sqlite", state, packet)
            records = snapshot(file, state["issues"], EPOCH+910)
            records["T1A-0"]["address_tag"] = None
            try:
                legacy = {r["visit"]:r for r in adjudicate(state, packet, records, EPOCH+910)}
            except ValueError:
                pass  # A future defensive fix in V5 can also stop earlier.
            else:
                if legacy["T1A-0"]["status"] == "valid":
                    self.assertEqual(legacy["T1A-1"]["reason"], "edge_unverified")
        self.assertEqual(preflight("controlled_network"), "unmeasured")
        self.assertEqual(preflight("short_return"), "diagnostic")

    def test_private_bands_keep_all_rivals_and_unbanded_positions(self):
        from ops.v6.rehearsal import sample, run
        rows = sample("android", "complete")
        rows["B05-P"] = dict(status="interrupted", issued=True, attempted=None)
        rows["B02-P"]["at"] = rows["B02-S"]["at"] + 601
        rows["B01-P"]["consent"]["androidMajor"] = False
        rows["B01-P"]["observation"]["fields"]["androidMajor"] = dict(status="skipped")
        data = run("android", rows)
        self.assertEqual(data["coverage"]["comparable"], 46)
        self.assertEqual(data["coverage"]["enhanced_comparable"], 45)
        self.assertEqual(data["coverage"]["enhanced_missing"], 3)
        self.assertEqual(data["positions"]["B01-P"]["option"], "declined")
        bands = data["bands"]
        self.assertEqual(set(bands), {"30–299", "300–600", "unbanded"})
        seen = set()
        for name, view in bands.items():
            cases = view["methods"]["C4"]["cases"]
            self.assertFalse(seen.intersection(cases))
            self.assertEqual(set(cases), set(view["methods"]["C4M"]["cases"]))
            for p, case in cases.items():
                self.assertEqual(case, data["views"]["full"]["methods"]["C4"]["cases"][p])
                self.assertEqual(case["actual"], 15)
                self.assertEqual(data["positions"][p]["band"] or "unbanded", name)
            seen.update(cases)
        self.assertEqual(len(seen), 15)
        self.assertEqual(set(bands["unbanded"]["methods"]["C4"]["cases"]), {"B05-P","B02-P"})
        self.assertEqual(bands["30–299"]["methods"]["C4"]["cases"]["B01-P"]["reason"], "tie")
        self.assertEqual(bands["30–299"]["methods"]["C4M"]["cases"]["B01-P"]["reason"], "missing_major")
        self.assertEqual(run("safari-normal", sample("safari-normal", "complete"))["positions"]["SN01-S"]["option"],
                         "inapplicable")

    def test_simulated_gain_does_not_outweigh_new_removal_links(self):
        from ops.v6.rehearsal import rehearse
        data = rehearse("android", "hidden-harm")
        decision = data["decision"]
        self.assertEqual(decision["illustration"], "do_not_advance")
        self.assertEqual(decision["reasons"], ["new_wrong"])
        self.assertEqual(decision["new_wrong"]["remove_own"], ["B26-P", "B29-P"])
        self.assertEqual(decision["net_correct"], 10)
        changes = data["views"]["remove_own"]["changes"]["C4-C4M"]["counts"]
        self.assertEqual((changes["wrong_avoided"], changes["new_wrong"]), (8, 2))

    def test_fixed_folds_train_only_on_other_enrollments_and_private_returns(self):
        from ops.v6.adjudicate import adjudicate
        from ops.v6.protocol import schedule
        from ops.v6.rehearsal import sample, BUILD, SCOPE
        from study.v6.folds import partitions, fit
        plan = schedule("android")
        visits = adjudicate("android", sample("android", "complete"), BUILD, SCOPE)
        with patch("study.v6.folds.fit", wraps=fit) as fit_calls:
            for fold, testing, probe, _, _ in partitions(plan, visits):
                allowed = {r["slot"] for r in plan if r["fold"] != fold and r["visits"] == "SRP"}
                self.assertTrue(allowed.isdisjoint(testing+probe))
                pairs = fit_calls.call_args.args[0]
                self.assertEqual({(id(a), id(b)) for a, b in pairs},
                                 {(id(visits[s+"-S"].reading), id(visits[s+"-P"].reading)) for s in allowed})
        self.assertEqual(fit_calls.call_count, 3)

    def test_anonymous_scorer_sees_no_catalog_or_quality_and_rejects_unknown_reason(self):
        from ops.v6.rehearsal import sample, run
        from ops.v6.protocol import schedule, positions
        from study.v6 import evaluate
        from study.v6.types import Reading
        from study.types import Decision
        rows = sample("android", "complete")
        original = run("android", rows)
        labels = schedule("android")
        renamed = positions("android")
        for label in labels:
            label["model"] = "test " + label["slot"]
            label["major"] = "99"
        for p, (label, step) in renamed.items():
            label["model"] = "test " + label["slot"]
            label["major"] = "99"
            rows[p]["context"].update(model=label["model"], version="99.1")
            rows[p]["at"] += 17
            if step == "R":
                rows[p]["context"]["teardown"] = False
        seal = evaluate.seal
        def inspect(rule, tasks, model):
            for alias, task in tasks.items():
                self.assertRegex(alias, r"^[a-f0-9]{32}$")
                self.assertIs(type(task.query), Reading)
                self.assertEqual(set(task.__slots__), {"query", "pool", "intended"})
                for ref, reading in task.pool.items():
                    self.assertRegex(ref, r"^[a-f0-9]{32}$")
                    self.assertIs(type(reading), Reading)
            return seal(rule, tasks, model)
        with patch("ops.v6.adjudicate.positions", return_value=renamed), \
             patch("study.v6.evaluate.schedule", return_value=labels), \
             patch.object(evaluate, "seal", side_effect=inspect):
            self.assertEqual(run("android", rows)["views"], original["views"])
        def invalid(_, tasks, model):
            return {q: Decision(None, "fabricated") for q in tasks}
        with patch.object(evaluate, "seal", side_effect=invalid), self.assertRaises(ValueError):
            run("android", sample("android", "complete"))

    def test_weighted_gallery_size_counts_jointly_fitted_groups(self):
        from ops.v6.rehearsal import run, sample, rehearse
        rows = sample("android", "complete")
        rows["B01-S"]["observation"]["fields"]["vendor"] = dict(status="unsupported")
        view = run("android", rows)["views"]["fold_A_returns"]["methods"]
        self.assertEqual(view["C4"]["cases"]["B05-P"]["readable"], 4)
        weighted = view["FS4"]["cases"]["B05-P"]
        self.assertEqual(weighted["readable"], 5)
        self.assertTrue(weighted["gallery_complete"])
        rows["B05-P"]["observation"]["fields"]["depth"] = dict(status="unsupported")
        weighted = run("android", rows)["views"]["fold_A_returns"]["methods"]["FS4"]["cases"]["B05-P"]
        self.assertEqual(weighted["readable"], 4)
        self.assertEqual(weighted["reason"], "insufficient")
        self.assertFalse(weighted["gallery_complete"])
        interrupted = rehearse("android", "interrupted")
        no_fit = interrupted["views"]["fold_A_returns"]["methods"]["FS4"]["cases"]["B01-P"]
        self.assertEqual(no_fit["reason"], "fold_unavailable")
        self.assertEqual(no_fit["readable"], 0)
        self.assertEqual(no_fit["actual"], 2)
