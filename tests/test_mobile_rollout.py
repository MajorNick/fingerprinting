"""Reconcile the V2 mobile report against supervised observations."""

import json
from pathlib import Path
from shutil import copy
from tempfile import TemporaryDirectory
from unittest import TestCase

from ops import mobile_rollout
from ops.cloud_review import InvalidLog


class MobileRolloutTests(TestCase):
    folder = Path("docs/study/v2-mobile")

    def test_published_table_uses_every_record_from_the_checked_logs(self):
        page = Path("output/v2-mobile.html")
        self.assertTrue(page.is_file(), "missing mobile rollout report")
        embedded = page.read_text(encoding="utf-8").split('id="run-data">', 1)[1].split("</script>", 1)[0]
        data = json.loads(embedded)
        self.assertEqual(data, mobile_rollout.report(self.folder))
        self.assertEqual((data["bookings"], data["visits"], len(data["returns"])), (8, 24, 16))
        self.assertEqual([(r["case"], r["step"]) for r in data["returns"] if r["start_marker"] == "present"],
                         [("M07", "r1"), ("M07", "r2")])
        self.assertEqual(data["counts"]["r1"]["normal"], dict(n=4, basic=3, five=3, incomplete=0))
        self.assertEqual(data["fresh_only"]["r1"]["normal"], dict(n=3, basic=2, five=2, incomplete=0))
        for step in ("r1", "r2"):
            self.assertEqual(data["counts"][step]["private"], dict(n=4, basic=4, five=3, incomplete=0))
        self.assertEqual((data["complete"], data["available"], data["fresh_starts"]), (24, 120, 7))
        for row in data["returns"]:
            self.assertEqual((row["address"], row["operator"], row["marker"]), ("same", "same", "fresh"))
            self.assertEqual((row["prior_closed"], row["timing"]), ("yes", "in_window"))

    def test_incomplete_bookings_cannot_be_published_as_a_complete_run(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            for name in ("schedule.csv", "visits.csv", "sessions.csv"):
                copy(self.folder / name, target)
            rows = (target / "visits.csv").read_text().splitlines()
            (target / "visits.csv").write_text("\n".join(r for r in rows if not r.startswith("M01,r1,")) + "\n")
            with self.assertRaises(InvalidLog):
                mobile_rollout.report(target)

    def test_count_first_and_second_returns_separately_and_keep_incomplete_groups(self):
        rows = [
            dict(step="r1", start="normal", pair=["same"] * 4 + ["diff"]),
            dict(step="r1", start="normal", pair=["same", "unpaired", "same", "same", "unpaired"]),
            dict(step="r1", start="private", pair=["same"] * 5),
            dict(step="r2", start="normal", pair=["same"] * 5),
        ]
        counts = mobile_rollout.counts
        self.assertEqual(counts(rows, "r1", "normal"), dict(n=2, basic=1, five=0, incomplete=1))
        self.assertEqual(counts(rows, "r1", "private"), dict(n=1, basic=1, five=1, incomplete=0))
        self.assertEqual(counts(rows, "r2", "normal"), dict(n=1, basic=1, five=1, incomplete=0))
        self.assertEqual(counts(rows, "r2", "private"), dict(n=0, basic=0, five=0, incomplete=0))

    def test_sensitivity_removes_starts_with_uncertain_freshness_only_when_requested(self):
        base = dict(step="r1", start="normal", pair=["same"] * 5, marker="fresh")
        rows = [
            dict(base, start_marker="present"),
            dict(base, start_marker="unverified"),
            dict(base, start_marker="fresh", pair=["same"] * 4 + ["diff"]),
        ]
        self.assertEqual(mobile_rollout.counts(rows, "r1", "normal")["n"], 3)
        self.assertEqual(mobile_rollout.counts(rows, "r1", "normal", fresh_only=True),
                         dict(n=1, basic=1, five=0, incomplete=0))
