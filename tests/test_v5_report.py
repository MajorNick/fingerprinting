"""Check only reviewed public aggregates and numerical examples reach the page."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from unittest.mock import patch

from ops.v5 import history, report
from ops import v4


class Report(TestCase):
    def test_identical_control_is_shown_without_a_new_source_claim(self):
        data = history.evidence()
        for k, cell in v4.example()["cases"].items():
            for count in ("correct", "wrong", "unknown", "false_links"):
                self.assertEqual(data["control"][k][count], cell[count])
                self.assertEqual(data["synthetic"]["challenge"]["metrics"]["cases"][k][count], cell[count])

    def test_new_adapter_output_needs_its_own_public_review(self):
        data = history.evidence()
        data["pairs"][0]["note"] = "unapproved material"
        with patch.object(history, "evidence", return_value=data):
            with self.assertRaises(ValueError):
                report.html()

    def test_dashboard_sources_reconcile(self):
        data = history.evidence()
        field = data["field"]
        self.assertEqual((field["measured"], field["total"]), (0, 80))
        self.assertEqual(field["galleries"], [100, 1000, 10000, 100000])
        self.assertEqual(len(field["gaps"]), 4)
        self.assertIsNone(field["wrong_limit"])
        bookings = data["supervised"]
        self.assertEqual([(b["version"], b["set"], b["accepted"], b["planned"],
                           b["first_equal"], b["first"], b["second_equal"], b["second"])
                          for b in bookings],
                         [("V1", "planned", 140, 140, 29, 40, 31, 40),
                          ("V2", "planned", 24, 24, 7, 8, 7, 8),
                          ("V3", "planned", 13, 18, 3, 4, 3, 4),
                          ("V3", "additional", 6, 6, 1, 2, 1, 2),
                          ("V4", "planned", 6, 12, 1, 2, 1, 2),
                          ("V4", "additional", 6, 6, 1, 2, 1, 2)])
        self.assertEqual(bookings[0]["standalone"], 20)
        self.assertEqual(bookings[0]["matrix"], {"same": {"same": 38, "changed": 2},
                                                "changed": {"same": 34, "changed": 6}})
        self.assertEqual(bookings[0]["first_five"], 21)
        self.assertIsNone(bookings[-1]["first_five"])
        self.assertEqual(sum(c["observed"] for c in bookings[4]["cells"]
                             if c["os"].startswith("iOS 26")), 0)
        self.assertEqual(sum(c["planned"] for c in bookings[4]["cells"]
                             if c["os"].startswith("iOS 26")), 4)
        self.assertFalse(any("correct" in row for row in bookings))
        self.assertEqual([(p["repeat"], p["correct"], p["tie"], p["unknown"], p["n"])
                          for p in data["pairs"]], [(8, 5, 3, 11, 16), (6, 2, 4, 4, 6)])
        self.assertEqual(len(data["external"]), 18)
        self.assertEqual(data["external"][0]["hit_single"], 569)
        self.assertEqual(data["external"][0]["heldout"], 500000)
        self.assertEqual(data["external"][0]["singleton"], 499487)
        self.assertEqual(data["synthetic"]["challenge"]["metrics"]["cases"]["P-C"]["wrong"], 1)
        self.assertEqual(data["synthetic"]["pilot"]["metrics"]["cases"]["U"]["false_links"], 0)
        self.assertEqual(data["planning"]["5"], {"returns": 44, "unseen": 4603, "out_of_500": 466})
        self.assertEqual(data["planning"]["80"]["unseen"], 7375)

    def test_reject_unsafe_or_impossible_totals(self):
        data = history.evidence()
        for path, value in [
                (("field", "measured"), 1), (("field", "wrong_limit"), .001),
                (("pairs", 1, "unknown"), 3), (("pairs", 0, "tie"), True),
                (("supervised", 0, "matrix", "same", "changed"), 1),
                (("supervised", 2, "first_equal"), 5), (("supervised", 3, "set"), "planned"),
                (("supervised", 0, "cells", 1, "browser"), "</script><script>alert(1)</script>"),
                (("external", 0, "singleton"), 500001), (("external", 0, "heldout"), 0),
                (("synthetic", "challenge", "metrics", "cases", "N-S", "correct"), 4),
                (("synthetic", "challenge", "metrics", "enrollment", "normal", "ceiling"), 1),
                (("synthetic", "pilot", "metrics", "cases", "U", "harm_rate"), float("nan")),
                (("synthetic", "pilot", "may_advance"), True),
                (("planning", "5", "unseen"), 4602), (("note",), "private label")]:
            changed = deepcopy(data)
            row = changed
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                report.validate(changed)
        with patch.object(history, "_source", return_value=b"changed"):
            with self.assertRaises(ValueError):
                history.evidence()

    def test_public_document_is_reproducible_and_has_no_private_path(self):
        document = report.html()
        self.assertEqual(document, Path("output/v5.html").read_text())
        self.assertEqual(subprocess.check_output([sys.executable, "-m", "ops.v5", "report"]),
                         document.encode())
        raw = document.split('<script id="evidence" type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw), history.evidence())
        self.assertIn("connect-src 'none'", document)
        for blocked in ("T1A", "P01-", "B29", "iPhone 16", "address_tag", "operator_tag",
                        "witness.json", "receipt", "profile", "localStorage", "sessionStorage",
                        "fetch(", "XMLHttpRequest", "http://", "https://", "type=\"file\""):
            self.assertNotIn(blocked, document)
