"""Black-box checks of the coordinator's local V4 interface."""
import csv
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def invoke(*options, data="", launcher=False):
    cmd = ["./start-study", "--v4"] if launcher else [sys.executable, "-m", "ops.v4"]
    return subprocess.run([*cmd, *options], input=data, capture_output=True, text=True, timeout=10)


def compact_rows(text):
    return [" ".join(line.split()) for line in text.splitlines()]


def intake(path):
    """Controlled fixture with eight unique starts. No browser or network."""
    from ops.v4_protocol import example
    panel = example()
    panel.update(format="fieldbook-v4", bindings={})
    with sqlite3.connect(path) as db:
        db.executescript(Path("worker/migrations/0001.sql").read_text())
        for i, row in enumerate(panel["visits"], 1):
            visit = row["visit"]
            digest, receipt = f"{i+500:064x}", f"{i+1000:032x}"
            panel["bindings"][visit] = digest
            ts = 100000 + row["second"]
            unit = int(visit[1]) * 3 + ord(visit[2]) - 65
            # An unseen phone is indistinguishable from one enrolled phone.
            if visit == "T1C-0":
                unit = 3
            groups = [dict(status="available", token=f"{unit*10+g:064x}") for g in range(4)]
            obs = json.dumps(dict(version=1, groups=groups + [dict(status="skipped")]))
            addr = unit + 300 if row["connection"] == "cellular" else 200
            db.execute("INSERT INTO tickets VALUES(?,?,?)", (digest, ts-3, ts+3))
            db.execute("INSERT INTO redemptions VALUES(?,?)", (digest, receipt))
            db.execute("INSERT INTO evidence VALUES(?,?)", (receipt, obs))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?)",
                       (receipt, ts, "fresh", f"{addr:064x}", None))
            db.execute("INSERT INTO consents VALUES(?,?,0)", (receipt, "study-v1"))
            row.update(second=None, marker=None, edge=None)
    db.close()
    path.chmod(0o600)
    return panel


class V4Launch(unittest.TestCase):
    def accepted(self, *options, **kwargs):
        p = invoke(*options, **kwargs)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        return p.stdout

    def refused(self, *options, **kwargs):
        p = invoke(*options, **kwargs)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")
        self.assertNotIn("Traceback", p.stderr)
        self.assertNotIn("PRIVATE_RECORD", p.stderr)

    def test_reproducible_anonymous_rehearsal(self):
        result = self.accepted()
        self.assertEqual(self.accepted(), result)
        self.assertNotRegex(result, r"[0-9a-f]{16}|T[1-4][ABC]|observation|receipt")
        data = json.loads(result)
        self.assertEqual(data["source"], "synthetic")
        self.assertEqual(data["verdict"], "unqualified")
        self.assertEqual(data["enrollment"]["all"]["ambiguous"], 4)
        self.assertEqual(data["enrollment"]["normal"]["ceiling"], 0.25)
        self.assertEqual(data["enrollment"]["private"]["ceiling"], 0.75)
        self.assertEqual(data["cases"]["U"]["false_links"], 1)
        self.assertEqual(data["cases"]["P-C"]["wrong"], 1)
        self.assertIn("Synthetic", self.accepted(launcher=True))
        self.assertEqual(self.accepted("--summary"), self.accepted(launcher=True))

    def test_summary_pairs_observed_outcomes_with_conservative_errors_and_reasons(self):
        text = self.accepted("--summary")
        rows = compact_rows(text)
        self.assertIn("Case Valid Correct Wrong Unknown U links Attempted Scored Conservative", rows)
        self.assertIn("P-C 4/4 2 1 1 - 4 4 2/4", rows)
        self.assertIn("U 4/4 - - 3 1 4 4 1/4", rows)
        self.assertIn("N-C · no match 1, tie 3", rows)
        self.assertIn("P-S · missing group 1, tie 1", rows)
        self.assertNotRegex(text, r"[0-9a-f]{16}|T[1-4][ABC]|receipt")

    def test_summary_rejects_unsafe_or_inconsistent_unknown_reasons(self):
        from ops import v4
        for reasons in ({"PRIVATE_RECORD": 3}, {"tie": "PRIVATE_RECORD"}, {"tie": 2},
                        {"tie": True, "missing": 2}, {"tie": 4, "missing": -1}):
            report = v4.example()
            report["cases"]["N-S"]["reasons"] = reasons
            with self.subTest(reasons=reasons):
                with self.assertRaises(ValueError) as error:
                    v4.summary(report)
                self.assertNotIn("PRIVATE_RECORD", str(error.exception))

    def test_summary_rejects_inconsistent_coverage(self):
        from ops import v4
        report = v4.example()
        report["coverage"]["N-S"]["valid"] = 3
        with self.assertRaises(ValueError):
            v4.summary(report)

    def test_blank_template_and_visit_schedule(self):
        draft = json.loads(self.accepted("--template"))
        self.assertEqual(draft["format"], "fieldbook-v4")
        self.assertEqual(len(draft["inventory"]), 12)
        self.assertEqual(len(draft["visits"]), 28)
        self.assertTrue(all(v["consent"] is None for v in draft["visits"]))
        self.assertTrue(all(d is None for d in draft["bindings"].values()))
        schedule = list(csv.DictReader(io.StringIO(self.accepted("--schedule", launcher=True))))
        self.assertEqual(len(schedule), 28)
        self.assertEqual([r["visit"] for r in schedule], list(draft["bindings"]))
        self.assertEqual([r["case"] for r in schedule[:8]], ["anchor"]*8)
        self.assertEqual([r["case"] for r in schedule[-4:]], ["U"]*4)
        self.refused("--audit", data=json.dumps(draft))

    def test_refuses_ambiguous_inputs_without_echoing_material(self):
        self.refused("--PRIVATE_RECORD")
        self.refused("--template", "--audit")
        self.refused("--database", "/PRIVATE_RECORD")
        self.refused("--audit", "--database", "/PRIVATE_RECORD", data='{"visits": [],"visits":[]}')
        for contents in ('{"PRIVATE_RECORD":true}', "null", "[" * 2000, "{", " " * 131073):
            self.refused("--audit", "--database", "/PRIVATE_RECORD", data=contents)

    def test_summary_reports_unmeasured_and_keeps_missing_visits_for_every_pool(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"PRIVATE_RECORD.sqlite"
            wave = intake(path)
            draft = json.loads(self.accepted("--template"))
            for row in draft["visits"][-4:]:
                wave["bindings"][row["visit"]] = None
                row["outcome"] = "no_show"
            wave["visits"][-4:] = draft["visits"][-4:]
            for complete in (True, False):
                wave["visits"][0]["continuity"] = complete
                text = self.accepted("--audit", "--summary", "--database", str(path), data=json.dumps(wave))
                self.assertIn("U · no show 4", text)
                self.assertIn("U 0/4 unmeasured 0 0 -", compact_rows(text))
                if not complete:
                    self.assertIn("No decisions were scored", text)

    def test_summary_counts_unverified_attempts_only_in_conservative_fraction(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"PRIVATE_RECORD.sqlite"
            wave = intake(path)
            for row in wave["visits"][-4:]:
                row["newness"] = None
            absent = json.loads(self.accepted("--template"))["visits"][-1]
            absent["outcome"] = "no_show"
            wave["bindings"][absent["visit"]] = None
            wave["visits"][-1] = absent
            text = self.accepted("--audit", "--summary", "--database", str(path), data=json.dumps(wave))
            self.assertIn("U 0/4 unmeasured 3 0 3/3", compact_rows(text))
            self.assertIn("U · no show 1, unverified 3", text)

    def test_summary_withholds_all_results_for_incomplete_enrollment(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"PRIVATE_RECORD.sqlite"
            wave = intake(path)
            wave["visits"][0]["continuity"] = None
            text = self.accepted("--audit", "--summary", "--database", str(path), data=json.dumps(wave))
            self.assertIn("U 4/4 unmeasured 4 0 -", compact_rows(text))
            self.assertIn("N-S 3/4 unmeasured 4 0 -", compact_rows(text))
            self.assertNotIn("Unknown reasons", text)

    def test_private_sqlite_wave_and_anchor_only_preflight(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"PRIVATE_RECORD.sqlite"
            wave = intake(path)
            options = ("--database", str(path))
            raw = json.dumps(wave)
            saved = path.read_bytes()
            output = self.accepted("--audit", *options, data=raw)
            report = json.loads(output)
            self.assertEqual(report["source"], "operator")
            self.assertEqual(report["verdict"], "unqualified")
            self.assertNotRegex(output, r"[0-9a-f]{16}|T[1-4][ABC]|PRIVATE_RECORD|receipt")
            self.assertEqual(report["enrollment"]["all"]["unique"], 8)
            self.assertEqual([report["cases"][c]["correct"] for c in ("N-S","N-C","P-S","P-C")], [4]*4)
            self.assertEqual(report["cases"]["U"]["false_links"], 1)
            # A preflight must not silently inspect existing queries.
            self.refused("--preflight", *options, data=raw)
            blank = json.loads(self.accepted("--template"))
            wave["visits"][8:] = blank["visits"][8:]
            for v in wave["visits"][8:]:
                wave["bindings"][v["visit"]] = None
            pre = json.loads(self.accepted("--preflight", *options, data=json.dumps(wave)))
            self.assertEqual(pre["enrollment"], report["enrollment"])
            self.assertIsNone(pre["cases"])
            text = self.accepted("--preflight", "--summary", *options, data=json.dumps(wave))
            self.assertIn("Enrollment check only", text)
            self.assertNotRegex(text, r"Attempted|Scored|Conservative|Unknown reasons|[NP]-[SC]|\bU\b")
            self.assertEqual(path.read_bytes(), saved)
            self.refused("--audit", *options, data=json.dumps(wave))
            self.refused("--audit", *options, data='{"format":"fieldbook-v4",'+raw[1:])
            self.refused("--audit", *options, data=raw.replace('"edge": null','"edge": "same"',1))

    def test_withdrawal_failure_and_disputed_network(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"PRIVATE_RECORD.sqlite"
            wave = intake(path)
            options = ("--audit", "--database", str(path))
            def visit(key):
                return next(v for v in wave["visits"] if v["visit"] == key)
            visit("T1A-2")["connection"] = "wifi"
            visit("T2B-1")["continuity"] = None
            with sqlite3.connect(path) as db:
                missing = json.dumps({"version":1,"groups":[{"status":"timeout"}]*4+[{"status":"skipped"}]})
                db.execute("UPDATE evidence SET observation=? WHERE receipt IN "
                           "(SELECT receipt FROM redemptions WHERE digest=?)",
                           (missing, wave["bindings"]["T1B-2"]))
            db.close()
            data = json.loads(self.accepted(*options, data=json.dumps(wave)))
            self.assertEqual(data["cases"]["N-C"]["valid"], 3)
            self.assertEqual(data["cases"]["P-S"]["valid"], 3)
            self.assertEqual(data["cases"]["N-S"]["unknown"], 1)
            self.assertEqual(data["cases"]["N-S"]["scoreable"], 3)
            self.assertEqual(data["coverage"]["N-S"]["collection_failed"], 1)
            self.assertEqual(data["issues"]["N-C"], {"connection_mismatch": 1})
            self.assertEqual(data["issues"]["P-S"], {"continuity_unverified": 1})
            text = self.accepted(*options, "--summary", data=json.dumps(wave))
            self.assertIn("connection mismatch", text)
            self.assertIn("N-S · collection failed 1, collected 3", text.partition("Visit coverage")[2])
            self.assertIn("N-S 4/4 3 0 1 - 4 3 1/4", compact_rows(text))
            self.assertIn("N-C 3/4 3 0 0 - 4 3 1/4", compact_rows(text))
            self.assertIn("N-S · collection failed 1", text.partition("Visit coverage")[0])
            self.assertIn("Valid visits include verified collection failures", text)
            self.assertNotRegex(text, r"[0-9a-f]{16}|T[1-4][ABC]|PRIVATE_RECORD|receipt")
            blank = json.loads(self.accepted("--template"))
            for draft in blank["visits"]:
                key = draft["visit"]
                if key.startswith("T1A"):
                    visit(key).update(draft, outcome="withdrawn")
                    wave["bindings"][key] = None
            data = json.loads(self.accepted(*options, data=json.dumps(wave)))
            self.assertFalse(data["pool_complete"])
            self.assertIsNone(data["enrollment"]["normal"]["ceiling"])
            self.assertIsNone(data["cases"]["U"]["false_links"])
