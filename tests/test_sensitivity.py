"""Reproduce the frozen BrowserStack pilot. All checks use aggregate counts."""
from pathlib import Path
import unittest
from unittest.mock import patch

from ops import sensitivity
from ops.cloud_review import GROUPS, InvalidLog, read_records


class PilotEvidence(unittest.TestCase):
    def test_first_returns_include_unavailable_readings_and_both_starts(self):
        table = sensitivity.results()["r1"]["all"]
        self.assertEqual(len(table), 16)
        self.assertEqual(table["0123"]["total"], [40, 29, 2, 0, 0])
        self.assertEqual(table["01234"]["total"], [40, 21, 2, 0, 8])
        self.assertEqual(table["023"]["total"], [40, 36, 2, 7, 0])
        self.assertEqual(table["023"]["normal"][:2], [20, 18])
        self.assertEqual(table["023"]["private"][:2], [20, 18])
        self.assertEqual(table["0123"]["platforms"]["macOS Safari"]["normal"][:2], [4, 0])
        self.assertEqual(table["0123"]["platforms"]["macOS Safari"]["private"][:2], [4, 4])

    def test_observed_address_change_is_separate_from_the_scheduled_one(self):
        report = sensitivity.results()
        self.assertEqual(report["r1"]["same"]["0123"]["total"], [37, 26, 2, 0, 0])
        self.assertEqual(report["r2"]["same"]["0123"]["total"], [35, 26, 0, 0, 0])
        changed = report["r1"]["diff"]["0123"]
        self.assertEqual(changed["total"], [3, 3, 0, 0, 0])
        self.assertEqual(changed["platforms"]["iOS Safari"]["normal"][0], 0)
        self.assertEqual(report["r2"]["diff"]["0123"]["total"], [5, 5, 0, 0, 0])
        self.assertEqual(report["r2"]["all"]["0123"]["total"], [40, 31, 0, 0, 0])

    def test_changes_are_counted_individually_in_both_directions(self):
        # One previously different display now drops out, one stable return loses drawing.
        flags = [("same", "diff", "same", "same", "same"),
                 ("same", "same", "same", "same", "diff"),
                 ("same", "same", "same", "same", "unpaired")]
        self.assertEqual(sensitivity.counts(flags, (0, 2, 3, 4)), [3, 1, 1, 1, 2])

    def test_incomplete_or_uncleared_run_cannot_produce_a_finished_report(self):
        plan, visits, closed = read_records()
        one = next(key for key in plan if len(visits[key]) == 3)
        for records in [(plan, visits, {k: v for k, v in closed.items() if k != one}),
                        (plan, {**visits, one: visits[one][:-1]}, closed)]:
            with patch.object(sensitivity, "read_records", return_value=records):
                with self.assertRaises(InvalidLog):
                    sensitivity.results()

    def test_offline_view_contains_no_case_handles_or_personal_values(self):
        page = sensitivity.html(sensitivity.results())
        for name in GROUPS:
            self.assertIn(name.capitalize(), page)
        self.assertNotRegex(page, r'\bB[0-9][0-9]\b|[0-9a-f]{32}|https?://')
        self.assertIn("connect-src 'none'", page)
        self.assertEqual(page, Path("output/v2-agreement.html").read_text(encoding="utf8"))
