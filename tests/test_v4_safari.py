"""Checks on the separate BrowserStack release log, never a V4 scoring panel."""
from io import StringIO
from pathlib import Path
import unittest

from ops import v4_safari


class SafariRelease(unittest.TestCase):
    def sample(self):
        rows = [",".join(v4_safari.FIELDS)]
        for case, device, os, mode in (("A", "16", "18.6", "normal"), ("B", "16", "18.6", "private"),
                                       ("C", "17", "26.5", "normal"), ("D", "17 Pro", "26.5", "private")):
            prefix = f"{case},planned,iPhone {device},{os},"
            closed = "yes" if mode == "private" else "na"
            rows.append(prefix + f"start,{mode},accepted,{closed},,fresh,,,available,available,available,available,skipped,absent")
            for step, age in (("r1", 300), ("r2", 1800)):
                rows.append(prefix + f"{step},private,accepted,yes,{age},fresh,same,same,same,diff,same,same,skipped,absent")
        return "\n".join(rows) + "\n"

    def test_keeps_repeats_separate_and_checks_both_window_edges(self):
        report = v4_safari.render(StringIO(self.sample()))
        self.assertIn("0/4", report)
        self.assertIn("300 s", report)
        self.assertIn("1800 s", report)
        self.assertIn("Repeat", report)
        self.assertNotIn("Additional bookings", report)

    def test_rejects_private_fields_and_ambiguous_rows(self):
        sample = self.sample()
        for old, new in (("case,set", "case,receipt"), ("18.6", "1234567890abcdef"),
                         ("r1,private", "r2,private"), ("r1,private", "r1,normal"),
                         ("yes,300", "no,300"), ("yes,300", "yes,299"),
                         ("yes,1800", "yes,300"), ("yes,1800", "yes,1801"),
                         ("fresh", "<script>"), ("skipped", "available"),
                         ("accepted", "blocked"), ("available", "same")):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                v4_safari.render(StringIO(sample.replace(old, new, 1)))
        with self.assertRaises(ValueError):
            v4_safari.render(StringIO(sample.rsplit("\n", 2)[0]))

    def test_blocked_slots_count_only_in_coverage(self):
        rows = self.sample().splitlines()
        for i in range(7, 13):
            rows[i] = ",".join(rows[i].split(",")[:6] + ["blocked"] + [""] * 11)
        with self.assertRaises(ValueError):
            v4_safari.render(StringIO("\n".join(rows)))
        for line in rows[1:7]:
            extra = line.replace("A,planned", "E,additional").replace("B,planned", "F,additional")
            rows.append(extra.replace("iPhone 16,", "iPhone 16 Pro,").replace(",diff,", ",same,"))
        planned, additional = v4_safari.render(StringIO("\n".join(rows))).split("Additional bookings")
        self.assertIn("2/4", planned)
        self.assertIn("0/2", planned)
        self.assertIn("2/2", additional)
        self.assertIn("8 unchanged", additional)
        self.assertEqual(planned.count("Private browsing unavailable"), 2)
        rows[9] = rows[9][:-1] + ",absent"
        with self.assertRaises(ValueError):
            v4_safari.render(StringIO("\n".join(rows)))

    def test_published_report_matches_the_visit_flags(self):
        with v4_safari.LOG.open(newline="") as stream:
            page = v4_safari.render(stream)
        self.assertEqual(page, Path("output/v4-safari.html").read_text())
        self.assertIn("connect-src 'none'", page)
        self.assertNotRegex(page, r"\b[0-9a-f]{16,}\b|https?://|<script|localStorage|sessionStorage")
