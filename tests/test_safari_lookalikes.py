"""Offline checks for the four supervised visits in each model pair."""
import csv
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ops import cloud_review
from ops import safari_lookalikes as lab


class PublishedResults(unittest.TestCase):
    def test_schedules_stay_separate_and_published_report_is_reproducible(self):
        primary = lab.read()
        extra = lab.read(lab.FOLDER / "private-starts", private=True)
        self.assertEqual(len(primary["pairs"]), 8)
        self.assertEqual(len(extra["pairs"]), 3)
        self.assertEqual(sum(len(p["visits"]) for wave in (primary, extra) for p in wave["pairs"]), 44)
        stats = lab.summary(primary["pairs"])
        self.assertEqual(stats["five"]["same_flags"], [7, 14])
        self.assertEqual(stats["four"]["same_flags"], [7, 16])
        self.assertEqual(stats["four"]["separators"], {"region": 6, "display": 3})
        self.assertEqual(stats["three"]["outcomes"]["both"], 10)
        self.assertEqual(Path("output/safari-lookalikes.html").read_text(), lab.render())


class ComparisonTest(unittest.TestCase):
    def test_equal_mismatch_patterns_are_indistinguishable_by_reweighting(self):
        self.assertTrue(hasattr(lab, "differences"))
        own = dict.fromkeys(cloud_review.GROUPS, "same")
        own["drawing"] = "diff"
        other = dict(own)
        self.assertEqual(lab.compare(own, other, cloud_review.GROUPS), "neither")
        self.assertEqual(lab.differences(own, other, cloud_review.GROUPS), [])
        other["display"] = "diff"
        self.assertEqual(lab.differences(own, other, cloud_review.GROUPS), ["display"])
        other["drawing"] = "unpaired"
        self.assertIsNone(lab.differences(own, other, cloud_review.GROUPS))
        self.assertEqual(lab.differences(own, other, cloud_review.GROUPS[:-1]), ["display"])

    def test_two_known_phones_and_a_single_absent_phone(self):
        expected = {
            ("same", "same"): "both", ("same", "diff"): "own",
            ("diff", "same"): "other", ("diff", "diff"): "neither",
            ("unpaired", "diff"): "incomplete", ("same", "unpaired"): "incomplete",
        }
        for (own, other), outcome in expected.items():
            with self.subTest(own=own, other=other):
                def flags(value):
                    return {**dict.fromkeys(cloud_review.GROUPS, "same"), "drawing": value}
                self.assertEqual(lab.compare(flags(own), flags(other), cloud_review.GROUPS), outcome)
                self.assertEqual(lab.compare(flags(own), flags(other), cloud_review.GROUPS[:-1]), "both")


class LogTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        for name in ("visits", "comparisons", "schedule"):
            rows = (Path("docs/study/safari-lookalikes") / (name + ".csv")).read_text().splitlines()
            if name != "schedule":
                rows = rows[:1] + [row for row in rows[1:] if row.startswith("L01,")]
            (self.path / (name + ".csv")).write_text("\n".join(rows) + "\n")

    def edit(self, filename, row, field, value):
        path = self.path / (filename + ".csv")
        rows = list(csv.reader(StringIO(path.read_text())))
        rows[row][rows[0].index(field)] = value
        with path.open("w", newline="") as out:
            csv.writer(out).writerows(rows)

    def test_each_private_visit_compared_in_both_directions(self):
        self.assertTrue(hasattr(lab, "read"))
        result = lab.read(self.path)
        self.assertEqual(result["scheduled"], 8)
        self.assertEqual(result["pairs"][0]["outcomes"], {
            "five": ["incomplete", "incomplete"], "four": ["own", "own"], "three": ["own", "own"]})
        self.assertFalse(result["pairs"][0]["same_version"])
        self.assertEqual(result["pairs"][0]["same_region"], False)

    def test_different_denominators_for_controls_queries_and_one_wrong_reference(self):
        self.assertTrue(hasattr(lab, "summary"))
        stats = lab.summary(lab.read(self.path)["pairs"])
        self.assertEqual(stats["five"]["controls"], [0, 1])
        self.assertEqual(stats["five"].get("other_alone"), [0, 1])
        self.assertEqual(stats["five"]["outcomes"]["incomplete"], 2)
        self.assertEqual(stats["four"]["outcomes"]["own"], 2)
        self.assertEqual(stats["four"]["controls"], [2, 2])
        self.assertEqual(stats["four"].get("other_alone"), [0, 2])
        self.assertEqual(stats["four"].get("start_pairs"), [0, 1])
        self.assertEqual(stats["three"].get("return_pairs"), [0, 1])
        self.assertEqual(stats["five"].get("same_flags"), [0, 0])
        self.assertEqual(stats["four"].get("same_flags"), [0, 2])
        self.assertEqual(stats["four"].get("separators"), {"region": 2})

    def test_offline_report_contains_only_validated_flags_and_counts(self):
        self.assertTrue(hasattr(lab, "render"))
        page = lab.render(self.path)
        self.assertIn("connect-src 'none'", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("localStorage", page)
        raw = page.split('id="observations">', 1)[1].split('</script>', 1)[0]
        data = json.loads(raw)
        self.assertEqual(data["pairs"], lab.read(self.path)["pairs"])
        self.assertEqual(data["scheduled"], 8)
        self.assertEqual(data["summary"], lab.summary(data["pairs"]))
        self.assertNotRegex(page, r"[0-9a-f]{32}")

    def test_private_start_rehearsal_has_separate_input_and_totals(self):
        private = self.path / "private-starts"
        private.mkdir()
        private.joinpath("schedule.csv").write_bytes(lab.FOLDER.joinpath("private-starts/schedule.csv").read_bytes())
        for filename in ("visits.csv", "comparisons.csv"):
            text = (self.path / filename).read_text().replace("L01,", "P03,")
            for key, position in zip(("an", "ap", "bn", "bp"), ("a1", "a2", "b1", "b2")):
                text = text.replace("," + key + ",", "," + position + ",")
            (private / filename).write_text(text)
        data = json.loads(lab.render(self.path).split('id="observations">', 1)[1].split('</script>', 1)[0])
        self.assertIn("private", data)
        self.assertEqual(data["private"]["scheduled"], 3)
        self.assertEqual(data["scheduled"], 8)
        self.assertEqual([p["pair"] for p in data["private"]["pairs"]], ["P03"])
        self.assertEqual([p["pair"] for p in data["pairs"]], ["L01"])
        self.assertEqual(data["private"]["summary"], data["summary"])

    def test_detects_inconsistent_flags_version_elapsed_time_and_cleanup(self):
        self.assertTrue(hasattr(lab, "read"))
        for edit in [("visits", 1, "reported_ios", "17.0"),
                     ("visits", 2, "session_ended", "no"),
                     ("visits", 2, "tickets_cleared", "no"),
                     ("comparisons", 1, "environment", "diff"),
                     ("comparisons", 1, "drawing", "same"),
                     ("comparisons", 1, "later_marker", "present"),
                     ("comparisons", 4, "elapsed_s", "198"),
                     ("comparisons", 1, "earlier", "ap")]:
            with self.subTest(edit=edit):
                path = self.path / (edit[0] + ".csv")
                saved = path.read_bytes()
                self.edit(*edit)
                with self.assertRaises(cloud_review.InvalidLog):
                    lab.read(self.path)
                path.write_bytes(saved)
