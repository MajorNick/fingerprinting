"""Frozen public schedules and default-deny operator forms."""
from collections import Counter
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import subprocess
import sys

from ops.v5 import protocol


class PublicPlan(TestCase):
    def test_fixed_gallery_and_orders(self):
        for name, want in (("challenge", (12, 8, 28)), ("pilot", (60, 40, 140))):
            plan = protocol.schedule(name)
            anchors = [p for p in plan if p["case"] == "anchor"]
            self.assertEqual((len(set(p["slot"] for p in plan)), len(anchors), len(plan)), want)
            self.assertEqual(plan[:len(anchors)], anchors)
            self.assertEqual(len(set(p["visit"] for p in plan)), want[2])
            for tag in ("N-S", "N-C", "P-S", "P-C", "U"):
                self.assertEqual(sum(p["case"] == tag for p in plan), want[1] // 2)
            self.assertEqual(Counter(p["connection"] for p in plan if p["step"] == 1)["wifi"],
                             want[1] // 2)
            self.assertTrue(all(p["mode"] == "private" for p in plan[len(anchors):]))
        rows = protocol.schedule("pilot")
        self.assertEqual(Counter(p["os"] for p in rows if p["platform"] == "Desktop Firefox"
                                 and p["step"] == 0), {"Windows": 6, "macOS": 6})
        self.assertEqual(Counter(p["connection"] for p in rows if p["case"].endswith("-C")),
                         {"cellular": 16, "hotspot": 24})
        self.assertEqual([p["case"] for p in protocol.schedule("challenge") if p["slot"] == "T1B"],
                         ["anchor", "N-C", "N-S"])
        with self.assertRaises(ValueError):
            protocol.schedule("confirmation")

    def test_frozen_baseline(self):
        digest = protocol.baseline()
        self.assertRegex(digest, "^[0-9a-f]{64}$")
        payload = subprocess.check_output([sys.executable, "-m", "ops.v4", "--html"])
        self.assertEqual(payload, Path("output/v4.html").read_bytes())
        with patch.object(Path, "read_bytes", return_value=b"unexpected change"):
            with self.assertRaises(ValueError):
                protocol.baseline()

    def test_templates_do_not_assume_permission_or_evidence(self):
        for name, n, q in (("challenge", 12, 28), ("pilot", 60, 140)):
            reg = protocol.template(name, "register")
            self.assertEqual(len(reg["inventory"]), n)
            self.assertTrue(all(x["permission"] is None for x in reg["inventory"].values()))
            self.assertIsNone(reg["independent"])
            visit = protocol.template(name, "close")["visits"]
            self.assertEqual(len(visit), q)
            self.assertTrue(all(x["consent"] is None and x["outcome"] is None
                                for x in visit.values()))
            self.assertEqual(len(protocol.template(name, "preflight")["visits"]), n*2//3)
        with self.assertRaises(ValueError):
            protocol.template("pilot", "live")
