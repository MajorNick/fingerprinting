"""Reconcile the fixed Android study using the retained public data only."""

import base64
import csv
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs/study/android-collisions"
REPORT = ROOT / "output/android-collisions.html"


def rows(name):
    with (FOLDER / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


class AndroidReport(unittest.TestCase):
    def setUp(self):
        self.plan = rows("schedule.csv")
        self.visits = rows("visits.csv")
        self.html = REPORT.read_text(encoding="utf-8")
        self.data = json.loads(self.html.split("const data=", 1)[1].split(";\n", 1)[0])

    def test_fixed_panel_and_exceptions(self):
        self.assertEqual(
            sha256((FOLDER / "schedule.csv").read_bytes()).hexdigest(),
            "d1e19472550a99f40a6537393e8f729dcccfdcf59ebbeb4c73e8dca5b10d2075",
        )
        self.assertEqual([v["slot"] for v in self.visits if v["marker"] == "fresh"], ["A01", "A07"])
        self.assertEqual(self.data["first"], ["same", "same", "same", "different"])
        for f, v, shown in zip(self.plan, self.visits, self.data["observations"], strict=True):
            self.assertEqual((f["slot"], f["model"], f["android"] + ".0", f["browser"], f["mode"]),
                             (v["slot"], v["live_model"], v["android"], v["browser"], v["mode"]))
            self.assertEqual((v["consent"], v["drawing"], v["display_parts"], v["groups_available"],
                              v["joined"], v["removed"]), ("study-v1", "skipped", "omitted", "4", "yes", "yes"))
            self.assertIn(v["marker"], ("fresh", "present"))
            self.assertEqual(shown, dict(slot=f["slot"], model=f["model"], android=f["android"],
                                        manufacturer=f["manufacturer"], marker=v["marker"],
                                        groups=["available"] * 4))

    def test_reconstruct_all_subsets_without_saved_tags(self):
        ties = {v["slot"]: set(v["tied_with"].split()) for v in self.visits}
        for slot, others in ties.items():
            self.assertNotIn(slot, others)
            for other in others:
                self.assertEqual(others | {slot}, ties[other] | {other})
        summary = rows("summary.csv")
        group_counts = rows("group-counts.csv")
        labels = {f["slot"]: f for f in self.plan}
        columns = ("planned", "complete", "fresh", "present", "distinct", "singletons",
                   "tied_members", "tied_classes", "largest_class", "pairs", "equal_pairs")
        pools = {"All", "Samsung", "Google", "Android 16", "Android 15", "Android 14"}
        self.assertEqual(len(summary), 12)
        self.assertEqual(len(group_counts), 48)
        self.assertEqual({(r["markers"], r["pool"]) for r in summary},
                         {(k, p) for k in ("all", "fresh_only") for p in pools})
        for r in summary:
            name, markers = r["pool"], r["markers"]
            planned = {f["slot"] for f in self.plan
                       if name in ("All", f["manufacturer"], "Android " + f["android"])}
            fresh = {v["slot"] for v in self.visits if v["marker"] == "fresh"} & planned
            kept = planned if markers == "all" else fresh
            classes = sorted({tuple(sorted((ties[x] & kept) | {x})) for x in kept})
            sizes = [len(c) for c in classes]
            n, unique = len(kept), sizes.count(1)
            equal = sum(y in ties[x] for x, y in combinations(kept, 2))
            self.assertEqual(equal, sum(comb(size, 2) for size in sizes))
            metrics = (n, len(fresh), n - len(fresh), len(classes), unique, n - unique,
                       len(classes) - unique, max(sizes, default=0), comb(n, 2), equal)
            self.assertEqual(tuple(int(r[k]) for k in columns), (len(planned), *metrics))
            d = self.data["overall" if markers == "all" else "fresh"][name]
            self.assertEqual(d["classes"], [list(c) for c in classes])
            self.assertEqual((d["n"], d["markers"].get("fresh", 0), d["markers"].get("present", 0),
                              d["unique"], d["single"], d["tied"], d["duplicate"],
                              d["largest"], d["pairs"], d["equal"]), metrics)
            for suffix, key in (("os", "android"), ("brand", "manufacturer")):
                for prefix, same in (("same_", True), ("cross_", False)):
                    pairs = [(x, y) for x, y in combinations(kept, 2)
                             if (labels[x][key] == labels[y][key]) == same]
                    self.assertEqual(d["cross"][prefix + suffix],
                                     [sum(y in ties[x] for x, y in pairs), len(pairs)])
            matched = [g for g in group_counts if (g["pool"], g["markers"]) == (name, markers)]
            self.assertEqual([g["group"] for g in matched], ["Environment", "Display", "Hardware", "Region"])
            self.assertLessEqual(equal + sum(int(g["only_difference"]) for g in matched), comb(n, 2))
            for g, c in zip(matched, d["contrib"], strict=True):
                self.assertEqual(g["group"], c["group"])
                fields = ("complete", "distinct_values", "pairs", "equal_pairs", "only_difference")
                self.assertEqual(tuple(int(g[k]) for k in fields),
                                 (n, c["distinct"], comb(n, 2), c["same"], c["only_difference"]))
                self.assertLessEqual(equal, c["same"])
                self.assertLessEqual(c["same"] + c["only_difference"], comb(n, 2))

    def test_offline_report_and_fixed_decision(self):
        self.assertIn("7/12", self.html)
        self.assertIn("58.3%", self.html)
        self.assertIn("Keep the 50-configuration benchmark on hold", self.html)
        self.assertEqual(self.data["overall"]["All"]["equal"], 4)
        self.assertEqual(self.data["overall"]["All"]["single"], 7)
        self.assertEqual(self.data["fresh"]["All"]["pairs"], 1)
        self.assertIn("default-src 'none'", self.html)
        (script,) = re.findall(r"<script>(.*?)</script>", self.html, flags=re.S)
        digest = base64.b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", self.html)
        self.assertNotRegex(self.html, r"https?://|localStorage|sessionStorage|fetch\(|document\.cookie")
        for path in [REPORT, *FOLDER.glob("*.csv")]:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?i)\b[0-9a-f]{32,}\b")
