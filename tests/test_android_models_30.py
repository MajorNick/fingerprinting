"""Audit the public 30-model benchmark without device access or stored comparison tags."""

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
FOLDER = ROOT / "docs/study/android-models-30"
REPORT = ROOT / "output/android-models-30.html"
GROUPS = ["Environment", "Display", "Hardware", "Region"]


def read(name):
    with (FOLDER / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class AndroidModels(unittest.TestCase):
    def setUp(self):
        self.plan = read("schedule.csv")
        self.visits = read("visits.csv")
        self.sources = {r["slot"]: r for r in self.plan}
        self.ties = {v["slot"]: set(v["tied_with"].split()) for v in self.visits}

    def test_scheduled_visits_and_quality(self):
        self.assertEqual(sha256((FOLDER / "schedule.csv").read_bytes()).hexdigest(),
                         "91002d23c13f619371c7fa6a4e4a9ce28f96002776e1dcc3473527c67956f3ba")
        self.assertEqual(len({m["model"] for m in self.plan}), 30)
        self.assertEqual(len({m["manufacturer"] for m in self.plan}), 8)
        self.assertEqual([sum(m["android"] == os for m in self.plan)
                          for os in ("13", "14", "15")], [10] * 3)
        self.assertEqual(list(self.sources), [f"B{i:02d}" for i in range(1, 31)])
        for m, v in zip(self.plan, self.visits, strict=True):
            s = m["slot"]
            self.assertEqual(v, dict(
                slot=s, bookings="2" if s == "B05" else "1", live_model=m["model"],
                android=m["android"] + ".0", browser="Chrome", mode="normal", persistence="off",
                cookies="empty", local_storage="empty", session_storage="empty", indexeddb="empty",
                cache_storage="empty", service_workers="empty", marker="fresh", groups_available="4",
                consent="study-v1", drawing="skipped", display_parts="omitted", joined="yes",
                marker_removed="yes", catalog_return="yes", removed="yes", local_cleared="yes",
                tied_with=" ".join(sorted(self.ties[s])),
            ))

    def test_full_and_reduced_pools(self):
        for s, related in self.ties.items():
            self.assertNotIn(s, related)
            for t in related:
                self.assertEqual({s} | related, {t} | self.ties[t])
        ties = {tuple(sorted({s} | others)) for s, others in self.ties.items() if others}
        self.assertEqual(ties, {("B01", "B05"), ("B06", "B17"), ("B18", "B19"),
                                ("B20", "B21"), ("B25", "B26", "B28", "B29")})
        summary = read("summary.csv")
        pools = {"All", *("Android " + m["android"] for m in self.plan),
                 *(m["manufacturer"] for m in self.plan)}
        self.assertEqual(len(summary), len(pools))
        self.assertEqual({r["pool"] for r in summary}, pools)
        groups = read("group-counts.csv")
        self.assertEqual(len(groups), 4 * len(pools))
        for row in summary:
            pool = row["pool"]
            chosen = {s for s, m in self.sources.items() if pool in
                      ("All", m["manufacturer"], "Android " + m["android"])}
            n = len(chosen)
            full = sum(not self.ties[s] for s in chosen)
            sizes = [len(g) for g in {frozenset({s} | (self.ties[s] & chosen)) for s in chosen}]
            alone = sizes.count(1)
            equal = sum(b in self.ties[a] for a, b in combinations(chosen, 2))
            self.assertEqual(equal, sum(comb(x, 2) for x in sizes))
            expected = (n, n, n, full, n - full, len(sizes), alone, n - alone,
                        len(sizes) - alone, max(sizes), comb(n, 2), equal)
            columns = ("planned", "complete", "fresh", "singletons_full", "tied_full",
                       "distinct", "singletons", "tied_members", "tied_classes",
                       "largest_class", "pairs", "equal_pairs")
            self.assertEqual(tuple(int(row[k]) for k in columns), expected, pool)
            self.assertGreaterEqual(alone, full)
            subset = [g for g in groups if g["pool"] == pool]
            self.assertEqual([g["group"] for g in subset], GROUPS)
            self.assertLessEqual(sum(int(g["only_difference"]) for g in subset), comb(n, 2) - equal)
            for g in subset:
                count, diff = int(g["equal_pairs"]), int(g["only_difference"])
                self.assertEqual(int(g["pairs"]), comb(n, 2))
                self.assertTrue(equal <= count <= comb(n, 2) - diff)
                self.assertTrue(1 <= int(g["distinct_values"]) <= len(sizes))
                self.assertEqual(int(g["without_group_pairs"]), equal + diff)
                self.assertTrue(0 <= int(g["without_group_singletons"]) <= alone)
                if diff == 0:
                    self.assertEqual(int(g["without_group_singletons"]), alone)
        self.assertEqual([(g["group"], int(g["distinct_values"]), int(g["equal_pairs"]),
                           int(g["only_difference"])) for g in groups if g["pool"] == "All"],
                         list(zip(GROUPS, [1, 17, 3, 4], [435, 21, 352, 162], [0, 111, 4, 7])))

    def test_pair_partitions(self):
        rows = read("pair-counts.csv")
        self.assertEqual(len(rows), 9)
        self.assertEqual({(r["android"], r["manufacturer"]) for r in rows},
                         {(a, b) for a in ("all", "same", "different")
                          for b in ("all", "same", "different")})
        for row in rows:
            pairs = [(a, b) for a, b in combinations(self.sources, 2)
                     if all(row[k] == "all" or (self.sources[a][k] == self.sources[b][k])
                            == (row[k] == "same") for k in ("android", "manufacturer"))]
            self.assertEqual((int(row["pairs"]), int(row["equal_pairs"])),
                             (len(pairs), sum(b in self.ties[a] for a, b in pairs)))

    def test_prior_panel_overlap(self):
        prior = read("../android-collisions/schedule.csv")
        old = {v["slot"]: set(v["tied_with"].split()) for v in read("../android-collisions/visits.csv")}
        by_config = {(m["manufacturer"], m["model"], m["android"]): m["slot"] for m in prior}
        overlap = {s: by_config[k] for s, m in self.sources.items()
                   if (k := (m["manufacturer"], m["model"], m["android"])) in by_config}
        self.assertEqual(len(overlap), 8)
        repeated = {(a, b) for a, b in combinations(overlap, 2) if overlap[b] in old[overlap[a]]}
        self.assertEqual(len(repeated), 3)
        self.assertEqual(repeated, {(a, b) for a, b in combinations(overlap, 2) if b in self.ties[a]})

    def test_dashboard_uses_only_public_results(self):
        html = REPORT.read_text(encoding="utf-8")
        script, = re.findall(r"<script>(.*?)</script>", html, re.S)
        digest = base64.b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn("default-src 'none'", html)
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        self.assertNotRegex(html, r"https?://|fetch\(|XMLHttpRequest|localStorage|document\.cookie|[a-f0-9]{32}")
        data = json.loads(script.split("const data=", 1)[1].split(";\n", 1)[0])
        self.assertEqual(data, dict(
            models=[dict(**m, ties=sorted(self.ties[m["slot"]])) for m in self.plan],
            summary=read("summary.csv"), groups=read("group-counts.csv"), cuts=read("pair-counts.csv"),
        ))
