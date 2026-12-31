"""Only the reviewed public recount and named synthetic examples can reach this release."""
from copy import deepcopy
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Report(unittest.TestCase):
    def cli(self, *args):
        with TemporaryDirectory() as tmp:
            sentinel = Path(tmp)/"ledger.json"
            sentinel.write_text("PRIVATE_CANARY_DO_NOT_DISCOVER")
            result = subprocess.run([sys.executable, "-m", "ops.v6", *args],
                capture_output=True, env=dict(os.environ, FIELDBOOK_V6_HOME=tmp), cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(b"PRIVATE_CANARY", result.stdout + result.stderr)
            self.assertEqual(sentinel.read_text(), "PRIVATE_CANARY_DO_NOT_DISCOVER")
            return result.stdout

    def test_public_release_is_reproducible_and_separate(self):
        html = self.cli("report")
        self.assertEqual(html, self.cli("report"))
        self.assertEqual(html, (ROOT/"output/v6.html").read_bytes())
        self.assertNotRegex(html.decode(), r"[a-f0-9]{32}|https?://|V6_KEY|V6_NONCE|ledger.json")
        self.assertIn(b"synthetic", html)
        self.assertIn(b"not_run", html)

    def test_print_packets_csv_and_manifests_share_every_position(self):
        for panel, n, count in (("android", 18, 48), ("safari-normal", 6, 18), ("safari-private", 6, 18)):
            manifest = self.cli("manifest", "--panel", panel)
            schedule = self.cli("schedule", "--panel", panel)
            packet = self.cli("packet", "--panel", panel)
            self.assertEqual(manifest, (ROOT/f"configs/v6/{panel}.json").read_bytes())
            self.assertEqual(schedule, (ROOT/f"docs/study/v6/{panel}.csv").read_bytes())
            self.assertEqual(packet, (ROOT/f"docs/study/v6/{panel}.html").read_bytes())
            rows = list(csv.DictReader(io.StringIO(schedule.decode())))
            data = json.loads(manifest)
            self.assertEqual(len(rows), n)
            self.assertEqual(len(data["positions"]), count)
            self.assertEqual(rows, [{**row,"order":str(row["order"])} for row in data["schedule"]])
            self.assertEqual([r["slot"]+"-"+step for r in rows for step in r["visits"]], data["positions"])
            for visit in data["positions"]:
                self.assertEqual(packet.decode().count(">"+visit+"<"), 1)
            self.assertNotRegex(packet.decode(), r"[a-f0-9]{32}|<script|https?://")
            if panel == "android":
                self.assertIn(b"checkpoint", packet.lower())
                self.assertEqual(packet.count(b"Record Device Info. The Android browser hint is optional."), 6)
                last = packet.split(b"<section>")[-1]
                self.assertNotIn(b"S &lt; R", last)
                self.assertIn(b"freeze-gallery", last)
            else:
                self.assertNotIn(b"Android", packet)
                self.assertIn(b"minor", packet)

    def test_hidden_fields_missing_scope_and_impossible_totals_block_publication(self):
        from ops.v6.report import public, validate
        original = public()
        validate(original)
        for attack in ("unexpected", "coverage", "scope", "receipt", "swap", "real", "qualification"):
            data = deepcopy(original)
            sample = data["examples"]["android/complete"]
            view = sample["views"]["full"]
            if attack == "unexpected":
                sample["positions"]["B01-P"]["hidden"] = "private-canary"
            elif attack == "coverage":
                sample["coverage"]["planned"] = 47
            elif attack == "scope":
                view["methods"]["C4"]["cases"].pop("B05-P")
            elif attack == "receipt":
                data["history"]["android"]["full"]["receipt"] = "bad"
            elif attack == "swap":
                a, b = (view["methods"]["C4M"]["cases"][k] for k in ("B01-P","B05-P"))
                a["selected"], b["selected"] = b["selected"], a["selected"]
            elif attack == "real":
                sample["source"] = "supervised"
            else:
                sample["serving_enabled"] = True
            with self.subTest(attack=attack), self.assertRaises(ValueError):
                validate(data)

    def test_diagnostic_controls_and_unknown_activity_are_in_the_reviewed_release(self):
        from ops.v6.report import public, validate
        data = public()
        examples = data["examples"]
        self.assertEqual(len(examples), 11)
        controls = {"android/reduced-gallery", "android/three-symbol", "android/retained-errors"}
        self.assertTrue(controls <= examples.keys())
        self.assertTrue(all(examples[k]["recommendation"] == "simulation_only" for k in controls))
        interrupted = examples["android/interrupted"]["positions"]["B05-P"]
        self.assertIs(interrupted["issued"], True)
        self.assertIsNone(interrupted["attempted"])
        reduced = examples["android/reduced-gallery"]["views"]["full"]["methods"]["C4"]
        self.assertEqual(reduced["comparisons"]["complete"]["queries"], 0)
        self.assertIsNone(reduced["comparisons"]["complete"]["accuracy"])
        validate(data)
        for row, field, value in ((interrupted, "attempted", False),
                                  (reduced["cases"]["B05-P"], "comparison", "complete"),
                                  (reduced["comparisons"]["complete"], "accuracy", 1)):
            with self.subTest(field=field):
                before, row[field] = row[field], value
                with self.assertRaises(ValueError):
                    validate(data)
                row[field] = before
