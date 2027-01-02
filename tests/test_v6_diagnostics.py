"""The diagnostics use only fabricated V6 observations and never affect a primary decision."""
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ops.v6.demo import Demo
from ops.v6.rehearsal import BUILD, SCOPE, run, sample
from study.v6 import diagnostics
from study.v6.types import FIELDS, Reading

ALT = "C4M_without_languages"
ABSENT = ("remove_own", "withheld", "enrollment_removal")


def report(rows, **kwargs):
    return diagnostics.diagnose(rows, BUILD, SCOPE, source="synthetic", **kwargs)


def change(rows, p, field, value):
    fields = rows[p]["observation"]["fields"]
    fields[field] = (dict(status="unsupported") if value is None
                     else dict(status="available", token=f"{value:064x}"))


def copy_except_language(rows, dest, src):
    rows[dest]["observation"] = deepcopy(rows[src]["observation"])
    change(rows, dest, "languages", 1000)


class LanguageComparison(unittest.TestCase):
    def test_language_only_recovers_a_true_return_without_changing_primary(self):
        rows = sample("android", "complete")
        change(rows, "B01-P", "languages", 1000)
        primary = run("android", rows)
        self.assertEqual(primary["views"]["full"]["methods"]["C4M"]["cases"]["B01-P"]["reason"], "no_match")
        data = report(rows)
        self.assertEqual(run("android", rows), primary)
        self.assertNotIn("decision", data)
        self.assertNotIn("recommendation", data)
        self.assertEqual((data["revision"], data["qualification"], data["serving_enabled"]),
                         ("android-diagnostics-1", "blocked", False))
        language = data["language"]
        self.assertEqual(language["disposition"], "simulation_only")
        self.assertEqual(language["absent_original"], "inconclusive")
        self.assertEqual(language["illustration"], "independent_replication")
        self.assertEqual(report(rows, incomplete=True)["language"]["illustration"], "inconclusive")
        scopes = language["scopes"]
        self.assertEqual(set(scopes), {"full", "chronological", "remove_own", "withheld"})
        for name, size in (("full", 15), ("chronological", 1), ("remove_own", 14), ("withheld", 15)):
            view = scopes[name]
            case = view["cases"]["B10-H" if name == "withheld" else "B01-P"]
            self.assertEqual(view["available"], view["planned"])
            self.assertEqual(len(case["references"]), size)
            genuine = name in ("full", "chronological")
            self.assertEqual(case["genuine_present"], genuine)
            self.assertEqual(case["C4M"]["reason"], "no_match")
            self.assertEqual(case[ALT]["outcome"], "correct" if genuine else "unknown")
            self.assertEqual(view["changes"]["gained_from_no_match"], ["B01-P"] if genuine else [])
            self.assertEqual(view["changes"]["counts"]["gained_correct"], int(genuine))
            self.assertEqual(view["changes"]["counts"]["new_wrong"], 0)

    def test_rival_distinguishable_only_by_language_causes_tie_and_removed_error(self):
        rows = sample("android", "complete")
        copy_except_language(rows, "B05-S", "B01-S")
        data = report(rows)["language"]
        self.assertEqual(data["illustration"], "reject")
        self.assertEqual(data["absent_original"], "exercised")
        full, removal, earlier = (data["scopes"][s] for s in ("full", "remove_own", "chronological"))
        self.assertIn("B01-P", full["changes"]["lost_correct"])
        self.assertIn("B01-P", full["changes"]["new_ties"])
        self.assertEqual(full["cases"]["B01-P"][ALT]["reason"], "tie")
        self.assertNotIn("B01-P", earlier["changes"]["lost_correct"])
        self.assertEqual(removal["changes"]["new_wrong"], ["B01-P"])
        self.assertEqual(removal["changes"]["residual_wrong"], ["B01-P"])
        self.assertEqual(removal["cases"]["B01-P"][ALT]["selected"], "B05")

    def test_negative_controls_include_harm_avoided_errors_and_residual_links(self):
        rows = sample("android", "complete")
        copy_except_language(rows, "B10-H", "B03-S")
        rows["B13-H"]["observation"] = deepcopy(rows["B02-S"]["observation"])
        rows["B04-H"]["observation"] = deepcopy(rows["B09-S"]["observation"])
        copy_except_language(rows, "B21-S", "B09-S")
        data = report(rows)["language"]
        held = data["scopes"]["withheld"]
        self.assertEqual(data["illustration"], "reject")
        self.assertEqual(held["challenging"], 3)
        self.assertEqual(held["cases"]["B10-H"]["C4M"]["reason"], "no_match")
        self.assertEqual(held["cases"]["B10-H"][ALT]["outcome"], "wrong")
        self.assertEqual(held["changes"]["new_wrong"], ["B10-H"])
        self.assertEqual(held["changes"]["wrong_avoided"], ["B04-H"])
        self.assertEqual(held["changes"]["new_ties"], ["B04-H"])
        self.assertEqual(held["changes"]["residual_wrong"], ["B10-H", "B13-H"])
        self.assertEqual(held["changes"]["changed_wrong"], [])
        self.assertTrue(all(not c["genuine_present"] for c in held["cases"].values()))

    def test_only_language_equality_relaxes_and_every_input_must_be_present(self):
        for field in FIELDS:
            with self.subTest(field=field):
                rows = sample("android", "complete")
                change(rows, "B01-P", field, 216)
                full = report(rows)["language"]["scopes"]["full"]
                expected = "unique" if field == "languages" else "no_match"
                self.assertEqual(full["cases"]["B01-P"][ALT]["reason"], expected)
                change(rows, "B01-P", field, None)
                case = report(rows)["language"]["scopes"]["full"]["cases"]["B01-P"]
                self.assertEqual([case[m]["reason"] for m in ("C4M", ALT)], ["unavailable"]*2)

    def test_missing_or_late_reference_and_unresolved_pools_never_score_a_subset(self):
        for field in ("languages", "timezone", "androidMajor"):
            rows = sample("android", "complete")
            change(rows, "B05-S", field, None)
            views = report(rows)["language"]["scopes"]
            self.assertEqual(views["full"]["available"], 0)
            self.assertEqual(views["remove_own"]["available"], 1)
            self.assertEqual(views["chronological"]["available"], 1)
            self.assertEqual(views["withheld"]["available"], 0)
            self.assertEqual(views["full"]["changes"]["counts"]["unavailable"], 15)
            self.assertEqual(views["full"]["changes"]["new_wrong"], [])
        rows = sample("android", "complete")
        rows["B05-S"]["at"] = rows["B01-P"]["at"]
        timed = report(rows)["language"]["scopes"]["chronological"]["cases"]["B01-P"]
        self.assertEqual(timed["unavailable"], "clock_unresolved")
        self.assertIsNone(timed[ALT]["hits"])
        rows["B05-P"] = dict(status="not_attempted", issued=False, attempted=False)
        rows["B21-S"]["at"] = rows["B10-H"]["at"] + 1
        views = report(rows)["language"]["scopes"]
        self.assertEqual(views["chronological"]["cases"]["B05-P"]["intended"], 2)
        self.assertIsNone(views["chronological"]["cases"]["B05-P"]["genuine_present"])
        self.assertEqual(views["withheld"]["cases"]["B10-H"]["unavailable"], "future_reference")
        self.assertEqual(views["withheld"]["cases"]["B10-H"]["intended"], 15)
        self.assertEqual(views["withheld"]["cases"]["B10-H"]["C4M"]["reason"], "unavailable")

    def test_empty_readings_keep_all_planned_searches(self):
        rows = {p:dict(status="not_attempted", attempted=False, issued=False)
                for p in sample("android", "complete")}
        data = report(rows)
        self.assertFalse(data["complete"])
        self.assertEqual(data["language"]["illustration"], "inconclusive")
        for name, view in data["language"]["scopes"].items():
            self.assertEqual(view["planned"], 3 if name == "withheld" else 15)
            self.assertEqual(len(view["cases"]), view["planned"])
            self.assertEqual(view["changes"]["counts"]["unavailable"], view["planned"])
            self.assertEqual(view["available"], 0)
        for scope in ABSENT:
            counts = data["opportunities"][scope]
            self.assertEqual(counts["c4_unavailable"], counts["planned"])
            self.assertEqual(counts["c4_zero"], 0)
        self.assertEqual(data["lookalikes"]["unavailable"], 4)
        self.assertEqual(data["lookalikes"]["two_candidate_evidence"], "inconclusive")
        rows.pop("B05-P")
        with self.assertRaises(ValueError):
            report(rows)

    def test_planned_reference_can_be_absent_in_the_actual_gallery(self):
        rows = sample("android", "complete")
        rows["B05-S"] = dict(status="withdrawn")
        full = report(rows)["language"]["scopes"]["full"]
        case = full["cases"]["B05-P"]
        self.assertIn("B05-S", case["references"])
        self.assertFalse(case["genuine_present"])
        self.assertEqual((case["actual"], case["intended"]), (14, 15))
        self.assertEqual(full["available"], 0)


class LookalikeChallenges(unittest.TestCase):
    def test_a_favorable_primary_can_coexist_with_a_new_lookalike_error(self):
        rows = sample("android", "hidden-harm")
        for step in "SRP":
            rows["B28-"+step]["observation"]["fields"]["androidMajor"] = deepcopy(
                rows["B26-S"]["observation"]["fields"]["androidMajor"])
        self.assertEqual(run("android", rows)["decision"]["illustration"], "replicate_feature")
        lookalikes = report(rows)["lookalikes"]
        self.assertEqual(lookalikes["tie_to_wrong"], 2)
        self.assertTrue(lookalikes["investigate"])

    def test_shuffle_the_queries_as_well_as_references_and_restore_report_order(self):
        from study.v6 import diagnostic_match
        rows = sample("android", "complete")
        expected = report(rows)
        def symbol(q):
            return rows[q]["observation"]["fields"]["androidMajor"]["token"]

        # Force every shuffle to reverse order, including the repeated B29 query.
        with patch("secrets.SystemRandom.shuffle", lambda self, seq: seq.reverse()), \
                patch.object(diagnostic_match, "without_languages", wraps=diagnostic_match.without_languages) as left, \
                patch.object(diagnostic_match, "filter_major", wraps=diagnostic_match.filter_major) as right:
            self.assertEqual(report(rows), expected)
        queries = [symbol(q) for q in rows if q.endswith("-P")]
        self.assertEqual([c.args[0].major for c in left.call_args_list[:15]], queries[::-1])
        fixed = [symbol(c["query"]) for c in expected["lookalikes"]["cases"]]
        self.assertEqual([c.args[0].major for c in right.call_args_list[-4:]], fixed[::-1])

    def test_specific_counterexample_from_invented_equality_classes(self):
        from study.v6.diagnostic_match import filter_major

        def reading(symbol):
            return Reading(tuple(f"{i:064x}" for i in (*range(1, 9), symbol)))

        for pool in ({"left":reading(101), "right":reading(102)}, {"right":reading(102), "left":reading(101)}):
            for symbol, outcome, winner, survivors in ((102, "unique", "right", 1), (103, "no_match", None, 0)):
                with self.subTest(symbol=symbol):
                    before, after = filter_major(reading(symbol), pool)
                    self.assertEqual((before.hits, before.decision.reason), (2, "tie"))
                    self.assertEqual((after.hits, after.decision.reason, after.decision.ref_id),
                                     (survivors, outcome, winner))

    def test_four_predeclared_searches_three_queries_and_no_substitutions(self):
        rows = sample("android", "hidden-harm")
        data = report(rows)
        fixed = data["lookalikes"]
        self.assertEqual((fixed["planned"], fixed["distinct_queries"], fixed["unavailable"]), (4, 3, 0))
        self.assertEqual(fixed["two_candidate_evidence"], "exercised")
        self.assertTrue(fixed["investigate"])
        self.assertEqual(fixed["tie_to_wrong"], 1)
        self.assertEqual(fixed["tie_to_wrong_rate"], 1/2)
        for case, (query, refs, before, after, a, b) in zip(fixed["cases"], (
                ("B05-P", ["B01-S"], 1, 0, "wrong", "no_match"),
                ("B29-P", ["B26-S"], 1, 1, "wrong", "wrong"),
                ("B29-P", ["B25-S", "B26-S"], 2, 1, "tie", "wrong"),
                ("B28-P", ["B25-S", "B26-S"], 2, 0, "tie", "no_match")), strict=True):
            self.assertEqual((case["query"], case["references"]), (query, refs))
            self.assertFalse(case["genuine_present"])
            self.assertNotIn(query[:-1]+"S", refs)
            self.assertEqual((case["c4_hits"], case["c4m_hits"]), (before, after))
            self.assertEqual((case["C4"], case["C4M"]), (a, b))
            self.assertTrue(case["informative"])
        self.assertEqual(data, report(dict(reversed(list(rows.items())))))
        # Remove the expected collision. A better substitute elsewhere cannot be added.
        change(rows, "B25-S", "platform", 201)
        fixed = report(rows)["lookalikes"]
        self.assertEqual([c["informative"] for c in fixed["cases"]], [True, True, False, False])
        self.assertEqual(fixed["two_candidate_evidence"], "inconclusive")
        self.assertEqual(fixed["tie_to_wrong_rate"], "no opportunities")
        self.assertFalse(fixed["investigate"])

    def test_missing_reported_major_cannot_be_supplied_from_schedule(self):
        rows = sample("android", "hidden-harm")
        change(rows, "B26-S", "androidMajor", None)
        fixed = report(rows)["lookalikes"]
        self.assertEqual(fixed["c4_two_or_more"], 2)
        self.assertEqual(fixed["ties_unavailable"], 2)
        self.assertEqual(fixed["unavailable"], 3)
        self.assertEqual(fixed["two_candidate_evidence"], "inconclusive")
        for case in fixed["cases"][1:]:
            self.assertEqual(case["C4M"], "unavailable")
            self.assertIsNone(case["c4m_hits"])
            self.assertFalse(case["informative"])
        rows = sample("android", "all-tied")
        fixed = report(rows)["lookalikes"]
        self.assertEqual(fixed["tie_to_wrong_rate"], 0)
        self.assertEqual([c["C4M"] for c in fixed["cases"]], ["wrong", "wrong", "tie", "tie"])
        self.assertFalse(fixed["investigate"])
        rows["B29-P"]["consent"]["androidMajor"] = False
        rows["B29-P"]["observation"]["fields"]["androidMajor"] = dict(status="skipped")
        self.assertEqual(report(rows)["lookalikes"]["unavailable"], 2)

    def test_incomplete_clock_or_pool_never_drops_the_harder_search(self):
        for failure in ("missing", "tied", "future", "incomplete", "excluded"):
            rows = sample("android", "hidden-harm")
            if failure == "missing":
                rows["B25-S"] = dict(status="not_attempted", issued=False, attempted=False)
            elif failure == "incomplete":
                change(rows, "B25-S", "timezone", None)
            elif failure == "excluded":
                rows["B25-S"]["context"]["mode"] = "unverified"
            else:
                rows["B25-S"]["at"] = rows["B29-P"]["at"] + int(failure == "future")
            with self.subTest(failure=failure):
                fixed = report(rows)["lookalikes"]
                self.assertEqual((fixed["planned"], fixed["unavailable"]), (4, 2))
                self.assertEqual(fixed["cases"][1]["C4M"], "wrong")
                for case in fixed["cases"][2:]:
                    self.assertEqual(case["references"], ["B25-S", "B26-S"])
                    self.assertEqual((case["C4"], case["C4M"]), ("unavailable",)*2)
                    self.assertIsNone(case["c4_hits"])
                    self.assertFalse(case["informative"])
                self.assertFalse(fixed["investigate"])

    def test_aggregate_opportunities_reconcile_to_unmodified_methods(self):
        for scenario in ("complete", "hidden-harm", "all-tied", "retained-errors"):
            rows = sample("android", scenario)
            primary = run("android", rows)
            extra = report(rows)["opportunities"]
            self.assertEqual(set(extra), set(ABSENT))
            for name, counts in extra.items():
                with self.subTest(scenario=scenario, scope=name):
                    methods = primary["views"][name]["methods"]
                    cases = methods["C4"]["cases"]
                    self.assertEqual(counts["planned"], len(cases))
                    for key, reason in (("c4_zero", "no_match"), ("c4_one", "unique"), ("c4_two_or_more", "tie")):
                        self.assertEqual(counts[key], sum(c["reason"] == reason for c in cases.values()))
                    events = sum(c["reason"] == "tie" and methods["C4M"]["cases"][q]["outcome"] == "wrong"
                                 for q, c in cases.items())
                    self.assertEqual(counts["tie_to_wrong"], events)
                    denom = counts["c4_two_or_more"]
                    self.assertEqual(counts["tie_to_wrong_rate"], events/denom if denom else "no opportunities")

    def test_scorers_only_receive_random_handles_and_readings(self):
        from study.v6 import diagnostic_match
        rows = sample("android", "complete")
        for method in ("filter_major", "without_languages"):
            original = getattr(diagnostic_match, method)

            def blind(query, pool):
                self.assertIs(type(query), Reading)
                for alias, reading in pool.items():
                    self.assertRegex(alias, r"^[0-9a-f]{32}$")
                    self.assertIs(type(reading), Reading)
                return original(query, pool)

            with patch.object(diagnostic_match, method, side_effect=blind) as intercepted:
                data = report(rows)
            self.assertGreater(intercepted.call_count, 0)
            self.assertNotRegex(json.dumps(data), r"[a-f0-9]{32}|Samsung|Chrome|receipt|token|\"at\"")
        with self.assertRaises(ValueError):
            diagnostics.diagnose(rows, "0"*64, SCOPE, source="synthetic")


class OperatorReports(unittest.TestCase):
    def test_two_private_outputs_share_the_registration_and_are_removed_together(self):
        for action in ("withdraw", "recover", "retire"):
            with self.subTest(action=action), TemporaryDirectory() as tmp, closing(Demo(Path(tmp))) as d:
                d.prepare()
                d.booking()
                d.cleanup()
                self.assertFalse((d.home/"diagnostics.json").exists())
                d.op("close", incomplete=True)
                status = d.op("evaluate")
                primary = json.loads((d.home/"analysis.json").read_text())
                path = d.home/"diagnostics.json"
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                text = path.read_text()
                self.assertNotRegex(text, r"[0-9a-f]{32}|\"at\"|receipt|token|Chrome|Samsung|workers\.dev")
                extra = json.loads(text)
                self.assertEqual(primary["procedure"], extra["procedure"])
                self.assertEqual(extra["procedure"]["digest"], status["procedure"]["digest"])
                self.assertEqual(extra["procedure"]["comparisons"]["diagnostics"]["revision"], extra["revision"])
                self.assertEqual(extra["source"], "synthetic")
                self.assertFalse(extra["complete"])
                self.assertEqual(primary["recommendation"], "simulation_only")
                self.assertNotIn("recommendation", extra)
                self.assertEqual(extra["language"]["scopes"]["chronological"]["available"], 1)
                d.op("evaluate")
                self.assertEqual(json.loads(path.read_text()), extra)
                d.op(action, **({"slot":"B01"} if action == "withdraw" else {}))
                self.assertFalse(path.exists())
                self.assertFalse((d.home/"analysis.json").exists())
                d.cleanup()

    def test_safari_and_unresolved_browser_cleanup_produce_no_android_diagnostic(self):
        for panel in ("safari-private", "safari-normal", "android"):
            with self.subTest(panel=panel), TemporaryDirectory() as tmp, closing(Demo(Path(tmp), panel)) as d:
                d.prepare()
                if panel == "android":
                    d.booking()
                    d.cleanup()
                    d.booking(imported=False)
                    d.op("withdraw", slot="B05")
                    d.cleanup()
                    with self.assertRaises(ValueError):
                        d.op("close", incomplete=True)
                    with self.assertRaises(ValueError):
                        d.op("evaluate")
                    self.assertFalse((d.home/"analysis.json").exists())
                else:
                    d.op("close", incomplete=True)
                    d.op("evaluate")
                    self.assertTrue((d.home/"analysis.json").exists())
                self.assertFalse((d.home/"diagnostics.json").exists())

    def test_disposable_cli_uses_only_fabricated_data(self):
        with TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-m", "ops.v6", "diagnose", "--scenario", "hidden-harm"]
            output = subprocess.run(cmd, capture_output=True, check=True, text=True,
                                    env=dict(os.environ, FIELDBOOK_V6_HOME=tmp))
            self.assertFalse(list(Path(tmp).iterdir()))
            data = json.loads(output.stdout)
            self.assertEqual(data["source"], "synthetic")
            self.assertEqual(data["scenario"], "hidden-harm")
            self.assertTrue(data["lookalikes"]["investigate"])
            self.assertEqual(data["language"]["disposition"], "simulation_only")
            self.assertFalse(data["serving_enabled"])
