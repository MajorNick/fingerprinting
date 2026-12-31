"""The historical checks are arithmetic over the released flags, never fitted data."""
import csv
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Historical(unittest.TestCase):
    def run_cli(self, *args):
        run = subprocess.run([sys.executable, "-m", "ops.v6", *args], cwd=ROOT,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def test_hidden_harm_and_perfect_repeat_ceiling(self):
        raw = self.run_cli("replay")
        self.assertEqual(raw, self.run_cli("replay"))
        data = json.loads(raw)
        self.assertEqual(data["source"], "historical")
        self.assertEqual(data["live"], "not_run")
        self.assertFalse(data["serving_enabled"])
        self.assertEqual(data["qualification"], "blocked")
        android = data["android"]
        for name, counts in {
            "full": (30, 435, 10, 23, 18, 8, 4, 18),
            "catalog_counterfactual": (30, 435, 1, 29, 28, 2, 0, 28),
            "anchors": (15, 105, 10, 8, 3, 8, 4, 3),
            "anchor_counterfactual": (15, 105, 1, 14, 13, 2, 0, 13),
        }.items():
            row = android[name]
            self.assertEqual(tuple(row[k] for k in ("models", "pairs", "equal_pairs", "classes",
                                                    "singletons", "wrong", "tie", "no_match")), counts)
        self.assertEqual(android["full"]["size_counts"], {"1": 18, "2": 4, "4": 1})
        self.assertEqual(android["full"]["ceiling"], [18, 30])
        self.assertEqual(android["full"]["removals"]["B01"], "B05")
        self.assertEqual(android["full"]["repeats"]["B01"], "tie")
        self.assertEqual(android["transitions"]["new_wrong"], ["B26", "B29"])
        self.assertEqual(len(android["transitions"]["wrong_avoided"]), 8)
        self.assertEqual(android["catalog_counterfactual"]["collisions"], [["B26", "B29"]])
        self.assertEqual(android["groups"]["Display"]["only_difference"], 111)

    def test_safari_chronology_and_marker_exclusion(self):
        data = json.loads(self.run_cli("replay"))["safari"]
        for name, view, counts in [
            ("normal", "full", (16, 8, 5, 0, 3, 8, 3)),
            ("normal", "chronological", (8, 5, 3, 0, 2, 3, 2)),
            ("normal", "clean_chronological", (7, 4, 2, 0, 2, 3, 2)),
            ("private", "full", (6, 6, 2, 0, 4, 0, 4)),
            ("private", "chronological", (3, 3, 1, 0, 2, 0, 2)),
        ]:
            row = data[name][view]
            self.assertEqual(tuple(row[k] for k in ("n", "repeat", "correct", "wrong",
                                                    "tie", "no_match", "other_alone")), counts)
        for panel, equal, leaked in [("normal", 7, 16), ("private", 4, 6)]:
            self.assertEqual(data[panel]["full"]["identical_flags"], equal)
            self.assertEqual(data[panel]["full"]["address_leaks"], leaked)
            self.assertEqual(data[panel]["discrepancies"], {})

    def test_rejects_altered_historical_joins(self):
        from study.v6.history import replay
        for child, old, new in [
            ("android-models-30/visits", "yes,B05", "yes,B01"),
            ("android-models-30/visits", "yes,B05", "yes,B33"),
            ("android-models-30/visits", "B28 B29", "B28"),
            ("android-models-30/visits", "B25 B28 B29", "B25 B28 B28"),
            ("android-models-30/schedule", "B12,", "B11,"),
            ("android-models-30/group-counts", "435,21,111,121", "435,21,111,122"),
            ("safari-lookalikes/comparisons", "an,ap,78", "an,ap,77"),
            ("safari-lookalikes/private-starts/visits", "P01,a2", "P01,a1"),
        ]:
            with self.subTest(child=child, new=new), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for folder in ("android-models-30", "safari-lookalikes"):
                    shutil.copytree(ROOT/"docs/study"/folder, root/folder)
                target = (root/child).with_suffix(".csv")
                raw = target.read_text()
                self.assertIn(old, raw)
                target.write_text(raw.replace(old, new, 1))
                with self.assertRaises(ValueError):
                    replay(root)

    def test_one_source_three_schedules_and_whole_class_folds(self):
        for panel, count, visits in (("android", 18, 48), ("safari-normal", 6, 18),
                                      ("safari-private", 6, 18)):
            csv_data = self.run_cli("schedule", "--panel", panel)
            rows = list(csv.DictReader(io.StringIO(csv_data)))
            self.assertEqual(len(rows), count)
            self.assertEqual(sum(len(r["visits"]) for r in rows), visits)
            self.assertEqual(len({r["model"] for r in rows}), count)
            self.assertEqual([int(r["order"]) for r in rows], list(range(1, count + 1)))
            if panel == "android":
                self.assertEqual([r["slot"] for r in rows], (
                    "B01 B05 B02 B25 B26 B06 B17 B03 B18 B19 B28 B29 B09 B20 B21 B10 B13 B04").split())
                self.assertEqual(rows[12]["model"], "OnePlus 11R")
                self.assertEqual(rows[6]["model"], "Vivo V30")
                self.assertEqual("".join(r["fold"] for r in rows), "AACCCAAABBCCBBBABC")
                self.assertEqual([r["visits"] for r in rows], ["SRP"]*15 + ["H"]*3)
            else:
                self.assertEqual([r["model"] for r in rows],
                                 ["iPhone 13", "iPhone 14", "iPhone 15 Plus", "iPhone 15 Pro Max",
                                  "iPhone 16", "iPhone 16e"])
                self.assertEqual({r["start"] for r in rows}, {panel.split("-")[1]})

    def test_machine_readable_freeze_names_the_primary_rule_and_limits(self):
        for panel in ("android", "safari-normal", "safari-private"):
            data = json.loads(self.run_cli("manifest", "--panel", panel))
            policy = data["policy"]
            self.assertEqual(data["planned_visits"], len(data["positions"]))
            self.assertEqual([r["slot"] for r in data["schedule"]], data["booking_order"])
            self.assertEqual(policy["timing_seconds"], [30, 600])
            self.assertEqual(policy["band_start"], 300)
            self.assertTrue(policy["reject_ties"])
            self.assertFalse(data["serving_enabled"])
            if panel == "android":
                self.assertEqual(policy["primary_scopes"], ["full", "remove_own", "withheld"])
                self.assertEqual(policy["feature_decision"]["complete_positions"], 48)
                self.assertEqual(policy["feature_decision"]["new_wrong_allowed"], 0)
                self.assertEqual(policy["feature_decision"]["lost_correct_allowed"], 0)
                self.assertEqual(policy["feature_decision"]["minimum_both_unique"], 1)
                self.assertEqual(policy["checkpoint_after"], ["B01","B05"])
            else:
                self.assertIsNone(policy["feature_decision"])
                self.assertEqual(policy["primary_scopes"], [])
                self.assertIsNone(policy["fs4"])
