from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from ops import v4
from ops.v5.protocol import schedule
from study import v5, v5_stats
from study.types import Group, Observation, Decision


def observed(value):
    groups = tuple(Group("available", f"{x:064x}") if x else Group("timeout")
                   for x in (1, value, 1, 1))
    return Observation(1, groups + (Group("skipped"),))


def panel(name="challenge"):
    rows = schedule(name)
    ids = {p["slot"]: n+1 for n, p in enumerate(rows) if not p["step"]}
    return [dict(r, status="valid", reason=None, observation=observed(ids[r["slot"]]),
                 transport=r["connection"], edge=(None if not r["step"] else
                                                  "same" if r["case"].endswith("S") else "diff"))
            for r in rows]


class Evaluation(TestCase):
    def test_ties_across_arms(self):
        rows = panel()
        for r in rows:
            if r["slot"] in ("T1B", "T4A"):
                r["observation"] = observed(1 if r["slot"] == "T1B" else 6)
        report = v5.evaluate(rows)
        stats = report["enrollment"]
        self.assertEqual(stats["all"]["unique"], 4)
        self.assertEqual(stats["all"]["equal_pairs"], 2)
        self.assertEqual(stats["all"]["pairs"], 28)
        self.assertEqual(stats["all"]["distinct"], 6)
        self.assertEqual(stats["normal"]["unique"], 1)
        self.assertEqual(stats["private"]["unique"], 3)
        self.assertEqual(report["cases"]["N-S"]["reasons"], {"tie": 3})
        self.assertEqual(report["cases"]["N-S"]["repeats"], 4)
        self.assertFalse(stats["can_continue"])
        self.assertEqual(v5.evaluate(rows[::-1]), report)

    def test_unknown_wrong_and_unseen(self):
        _, values = v4._example()
        rows = panel()
        for r in rows:
            r["observation"] = observed(values[r["visit"]][1])
        report = v5.evaluate(rows)
        for key, ref in v4.example()["cases"].items():
            for field in ("correct", "wrong", "unknown", "false_links", "reasons"):
                self.assertEqual(report["cases"][key][field], ref[field])
        self.assertEqual(report["cases"]["P-C"]["wrong"], 1)
        self.assertEqual(report["cases"]["U"]["false_links"], 1)
        self.assertEqual(report["decision"]["stage"], "stop_harm")
        self.assertEqual(report["availability"]["display"]["timeout"], 1)
        self.assertNotIn("T1A", json.dumps(report))
        self.assertNotIn(f"{1:064x}", json.dumps(report))

    def test_missing_prediction_is_fatal(self):
        rows = panel()
        with patch.object(v5, "_seal", return_value={}):
            with self.assertRaises(ValueError):
                v5.evaluate(rows)
        with patch.object(v5, "exact_exhaustive", return_value=Decision(None, "missing")):
            with self.assertRaises(ValueError):
                v5.evaluate(rows)

    def test_losses_cannot_improve_u_or_conceal_an_incomplete_start(self):
        rows = panel()
        rows[-1].update(status="collection_failed", observation=None)
        rows[-2].update(status="unverified", reason="newness_unverified")
        rows[-3].update(status="withdrawn", observation=None)
        r = v5.evaluate(rows)
        u = r["cases"]["U"]
        self.assertEqual((u["planned"], u["attempted"], u["eligible"], u["scoreable"]),
                         (4, 3, 2, 1))
        self.assertEqual((u["false_links"], u["unknown"], u["explicit_rejections"]), (0, 2, 1))
        self.assertEqual(u["possible_harm"], 2)
        self.assertEqual(r["decision"]["stage"], "incomplete")
        rows[0].update(status="collection_failed", observation=None)
        rows[1].update(observation=observed(None))
        s = v5.enrollment(rows)["all"]
        self.assertEqual((s["incomplete"], s["pairs"], s["unique"]), (2, 15, 6))
        rows[0].update(status="withdrawn")
        with self.assertRaises(ValueError):
            v5.evaluate(rows)

    def test_stop_at_strict_boundary_and_report_subgroups(self):
        rows = panel("pilot")
        report = v5.evaluate(rows)
        self.assertEqual(report["decision"]["stage"], "review_only")
        self.assertEqual(report["decision"]["qualification"], "blocked")
        self.assertIsNone(report["decision"]["wrong_return_limit"])
        self.assertEqual(report["strata"]["Desktop Firefox"]["macOS"]["N-S"]["correct"], 2)
        self.assertEqual(report["network"]["changed"]["diff"], 40)
        genuine = [r for r in rows if r["case"] == "N-S"]
        genuine[0]["observation"] = observed(180)
        self.assertEqual(v5.evaluate(rows)["decision"]["stage"], "review_only")
        genuine[1]["observation"] = observed(181)
        self.assertEqual(v5.evaluate(rows)["decision"]["stage"], "stop_rate")
        genuine[1]["observation"] = observed(2)
        self.assertEqual(v5.evaluate(rows)["decision"]["stage"], "stop_harm")

    def test_unscored_unseen_and_unset_limit_block(self):
        cases = v5.evaluate(panel())["cases"]
        cells = deepcopy(cases)
        cells["U"].update(planned=4605, eligible=4605, scoreable=0, unknown=4605)
        self.assertEqual(v5_stats.assess(cells, True)["stage"], "incomplete")
        cells = deepcopy(cases)
        for key in ("N-S", "N-C", "P-S", "P-C"):
            cells[key].update(planned=500, attempted=500, eligible=500, scoreable=500,
                              compared=500, correct=466, wrong=34)
        self.assertEqual(v5_stats.assess(cells, True)["stage"], "stop_harm")
        cells["N-S"].update(planned=100, eligible=100, attempted=100, scoreable=100,
                            compared=100, correct=66, wrong=0, unknown=34)
        self.assertEqual(v5_stats.assess(cells, True)["qualification"], "blocked")

    def test_incorrect_counts_do_not_reach_a_report(self):
        result = v5.evaluate(panel())
        result["cases"]["N-S"]["unique_own"] = 1
        with self.assertRaises(ValueError):
            v5.validate(result)
        with self.assertRaises(ValueError):
            v5.evaluate(panel() + [panel()[0]])

    def test_dropped_platform_and_false_coverage_are_rejected(self):
        result = v5.evaluate(panel("pilot"))
        for field in ("network", "transport", "availability", "dispositions"):
            changed = deepcopy(result)
            if field == "network":
                changed[field]["same"]["same"] = 2
            elif field == "availability":
                changed[field]["region"]["available"] = 3
            else:
                changed[field].clear()
            with self.subTest(field=field), self.assertRaises(ValueError):
                v5.validate(changed)
        biased = panel("pilot")
        for r in biased:
            if r["platform"] == "Android Chrome":
                r.update(platform="iOS Safari", os="iOS")
        with self.assertRaises(ValueError):
            v5.evaluate(biased)

    def test_impossible_collisions_and_misleading_measurements_never_reconcile(self):
        rows = panel()
        for r in rows:
            if r["slot"] in ("T1B", "T4A"):
                r["observation"] = observed(1 if r["slot"] == "T1B" else 6)
        two_pairs = v5.evaluate(rows)
        self.assertEqual(two_pairs["enrollment"]["all"]["equal_pairs"], 2)
        two_pairs["enrollment"]["all"].update(equal_pairs=6, pair_rate=6/28)
        with self.subTest(case="impossible partition"), self.assertRaises(ValueError):
            v5.validate(two_pairs)
        complete = v5.evaluate(panel())
        for path, value in [(("enrollment", "normal", "ceiling"), True),
                            (("enrollment", "all", "pair_rate"), False),
                            (("enrollment", "all", "distinct_rate"), 1),
                            (("network", "same"), {"diff": 8}),
                            (("network", "changed"), {"unverified": 8}),
                            (("transport",), {"wifi": 8, "hotspot": 8}),
                            (("availability", "display"), {"timeout": 28}),
                            (("warnings",), {"marker_present": 140}),
                            (("warnings",), {"marker_present": 1})]:
            data = deepcopy(complete)
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                v5.validate(data)

    def test_partial_readings_and_irregular_duplicate_classes_reconcile(self):
        rows = panel()
        # A triple and a pair produce four pairs, with three unique starts.
        for row in rows:
            if row["slot"] in ("T1A", "T1B", "T2A"):
                row["observation"] = observed(87)
            if row["slot"] in ("T2B", "T3A"):
                row["observation"] = observed(89)
        rows[-1].update(observation=observed(None))
        data = v5.evaluate(rows)
        self.assertEqual(data["enrollment"]["all"]["equal_pairs"], 4)
        self.assertEqual(data["availability"]["display"]["timeout"], 1)
        data["availability"]["display"] = {"available": 28}
        with self.assertRaises(ValueError):
            v5.validate(data)


class IntervalTests(TestCase):
    def test_strict_limits(self):
        bounds = v5_stats.bounds
        self.assertGreaterEqual(bounds(4602, 0, 5)["upper"], .001)
        self.assertLess(bounds(4603, 0, 5)["upper"], .001)
        self.assertGreater(bounds(500, 466, 5)["lower"], .90)
        self.assertLess(bounds(500, 465, 5)["lower"], .90)
        self.assertAlmostEqual(bounds(4, 4, 1)["lower"], .4728708045)
        self.assertAlmostEqual(bounds(20, 0, 1)["upper"], .1391083407)
        self.assertAlmostEqual(bounds(4, 0, 1)["two_sided"][1], .602364636, places=7)
        self.assertIsNone(bounds(0, 0, 5)["upper"])
        self.assertEqual(bounds(1, 0, 1)["quota_upper"], 1)
        self.assertEqual(bounds(4, 4, 5)["upper"], 1)
        for args in [(0, 1, 5), (4, -1, 5), (5, True, 1), (5, 2, 0)]:
            with self.assertRaises(ValueError):
                bounds(*args)
