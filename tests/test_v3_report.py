"""The offline report may carry study counts, never inputs or individual predictions."""

import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ops import v3_report


class V3Report(unittest.TestCase):
    def test_report_preserves_real_cohorts_and_three_group_comparison(self):
        data = v3_report.data()
        self.assertEqual(len(data["history"]), 24)
        first = [r for r in data["history"] if r["step"] == "r1" and not r["fresh_only"]]
        combined = lambda cohort, group: sum(r[group] for r in first if r["cohort"] == cohort)
        self.assertEqual([combined("earlier", key) for key in
                          ("n", "five", "four", "three", "display_diff", "drawing_diff")],
                         [16, 1, 9, 16, 7, 15])
        self.assertEqual([combined("v2", key) for key in ("n", "five", "four", "three")],
                         [4, 2, 3, 4])
        self.assertTrue(all(r["address"]["diff"]["n"] == 0 for r in data["history"]))
        for r in data["history"]:
            self.assertEqual(sum(b["n"] for b in r["address"].values()), r["n"])
        self.assertTrue(data["synthetic"])
        self.assertEqual(data["verdict"], "unqualified")
        self.assertEqual(len(data["scenarios"]["evaluation"]["variants"]), 8)
        twins = data["scenarios"]["display_only"]["variants"]
        self.assertGreater(twins["two_state_core"]["ties"], 0)
        self.assertEqual(twins["two_state_no_canvas"]["ties"], 0)
        unseen = data["scenarios"]["new_display_only"]["variants"]
        self.assertEqual(unseen["two_state_core"]["false_links"], 1)
        self.assertEqual(unseen["exact_no_canvas"]["false_links"], 0)
        self.assertEqual(data["scenarios"]["evaluation"]["without_display"],
                         {"gained": 2, "lost": 1, "false_links_added": 0, "false_links_removed": 0})
        self.assertEqual(data["scenarios"]["new_display_only"]["without_display"]["false_links_added"], 1)
        drift = data["scenarios"]["private_changes"]
        self.assertEqual(drift["without_display"]["gained"], 1)
        self.assertEqual(drift["variants"]["two_state_core"]["correct"], 2)

    def test_allowlist_never_includes_extra_metadata_and_rejects_mislabeled_input(self):
        from ops.safari import report
        from study.v3 import example
        history, sample = report(), example()
        sentinel = "</script><p>not for the report"
        history["rows"][0]["case"] = sentinel
        sample["evaluation"]["cases"]["P-S"]["dispositions"][sentinel] = 3
        sample["evaluation"]["variants"]["two_state_core"]["observed"]["id"] = sentinel
        sample["stress"]["identical"]["individual"] = sentinel
        selected = v3_report.aggregate(history, sample)
        self.assertNotIn(sentinel, json.dumps(selected))
        sample["synthetic"] = False
        with self.assertRaises(ValueError):
            v3_report.aggregate(history, sample)
        sample["synthetic"] = True
        history["rows"][0]["address"]["same"]["n"] = True
        with self.assertRaises(ValueError):
            v3_report.aggregate(history, sample)

    def test_coverage_keeps_only_validated_counts_and_counts_missing_decisions_once(self):
        from ops.safari import report
        from study.v3 import example
        history, sample = report(), example()
        scenario = v3_report.aggregate(history, sample)["scenarios"]["evaluation"]
        self.assertEqual(scenario.get("coverage"), {
            "planned": 20, "attempted": 19, "eligible": 18, "with_decision": 16,
            "declined": 1, "unverified": 1, "collection_failed": 1, "missing_decision": 1,
            "unseen": 5, "unseen_collection_failed": 1,
        })
        cases = sample["evaluation"]["cases"]
        observed = sample["evaluation"]["variants"]["two_state_core"]["observed"]
        for source, key, invalid in (
            (cases["P-S"]["dispositions"], "declined", True),
            (cases["N-S"], "planned", -1),
            (cases["P-S"], "attempted", 5),
            (cases["P-C"], "attempted", 4),
            (cases["P-S"], "scoreable", 4),
            (cases["U"]["dispositions"], "collection_failed", "1"),
            (cases["U"]["dispositions"], "collection_failed", 6),
            (observed, "u_unknown", 2),
            (observed, "return_unknown", 9),
        ):
            with self.subTest(key=key, invalid=invalid):
                original = source[key]
                try:
                    source[key] = invalid
                    with self.assertRaises(ValueError):
                        v3_report.aggregate(history, sample)
                finally:
                    source[key] = original

    def test_snapshot_reproduces_offline_with_no_individual_results(self):
        html = v3_report.html()
        self.assertEqual(html, Path("output/v3.html").read_text(encoding="utf-8"))
        self.assertNotRegex(html, r"[a-f0-9]{32}|https?://")
        self.assertIn("connect-src 'none'", html)
        self.assertNotIn("localStorage", html)
        self.assertNotIn("sessionStorage", html)
        payload = re.search(r'<script type="application/json" id="report-data">(.+?)</script>', html)
        self.assertIsNotNone(payload)
        # Check data only. SVG move commands can also read as M followed by two digits.
        self.assertNotRegex(payload[1], r"\b[BM][0-9]{2}\b")
        self.assertEqual(json.loads(payload[1]), v3_report.data())

    def test_local_display_shortcut_only_forwards_explicit_arguments(self):
        with TemporaryDirectory() as folder:
            stub = Path(folder) / "node"
            stub.write_text('#!/bin/sh\nif [ "$1" != "-e" ]; then printf "%s\\n" "$@"; fi\n')
            stub.chmod(0o700)
            env = dict(os.environ, PATH=folder + os.pathsep + os.environ["PATH"])
            for option, expected, args in (
                ("--diagnostics", "ops/diagnostics.mjs", []),
                ("--display", "ops/display-check.mjs", []),
                ("--display", "ops/display-check.mjs", ["--bind", "192.168.1.4",
                 "--cert", "cert folder/cert.pem", "--key", "cert folder/key.pem"]),
            ):
                completed = subprocess.run(["./start-study", option, *args], env=env, text=True,
                                           capture_output=True, timeout=5)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(completed.stdout.splitlines(), [expected, *args])
            invalid = subprocess.run(["./start-study", "--not-a-mode"], env=env, text=True,
                                     capture_output=True, timeout=5)
            self.assertEqual(invalid.returncode, 2)
            self.assertIn("--display", invalid.stderr)
