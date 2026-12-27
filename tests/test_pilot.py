"""Offline pilot checks. All files, visits and edge comparisons here are artificial."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from ops import StudyError
from ops.field import FieldStudy
from ops.records import join_receipts
from ops.transfer import freeze
from tests.test_lifecycle import NORMAL, PRIVATE, UNSEEN, inventory

CONFIG = "configs/pilot.json"


def command(action, *extra, config=CONFIG):
    return subprocess.run([sys.executable, "-m", "study.cli", action, "--config", config, *extra],
                          text=True, capture_output=True, timeout=10)


class RehearsalTests(unittest.TestCase):
    def test_pilot_totals(self):
        with patch.dict(os.environ, FIELDBOOK_HOME="/absent", FIELDBOOK_WAVE="never-read"):
            run = command("rehearse")
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["source"], "synthetic")
        self.assertEqual(report["verdict"], "exploratory")
        self.assertEqual(report["planned"], dict(slots=60, anchors=40, returns=80, U=20, visits=140))
        self.assertEqual(report["pool_size"], 40)
        self.assertEqual(set(report["platforms"]), {
            "iOS Safari", "Android Chrome", "Windows Chrome", "macOS Safari", "Desktop Firefox",
        })
        self.assertEqual(set(report["cases"]), {"N-S", "N-C", "P-S", "P-C", "U"})
        for cell in report["cases"].values():
            self.assertEqual(cell["planned"], 20)
            self.assertEqual(sum(cell["dispositions"].values()), 20)
        self.assertEqual(report["field_grid"]["status"], "unmeasured")
        self.assertEqual(report["field_grid"]["pools"], [100, 1000, 10000, 100000])
        self.assertEqual(len(report["field_grid"]["checkpoints"]), 4)
        self.assertNotRegex(run.stdout, r"[0-9a-f]{32}|P[0-9]{2}|expected_ref|token|receipt|ticket")

    def test_rehearsal_distinguishes_query_ties_from_ambiguous_enrollments(self):
        run = command("rehearse")
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(set(report["exact"]), {"no_canvas", "with_canvas"})
        for variant in report["exact"].values():
            self.assertEqual(variant["enrollment"]["ambiguous_records"], 2)
            self.assertEqual(sum(c["unknown_reasons"].get("tie", 0)
                                 for c in variant["cases"].values()), 4)
        self.assertGreater(report["exact"]["with_canvas"]["enrollment"]["incomplete_records"],
                           report["exact"]["no_canvas"]["enrollment"]["incomplete_records"])
        self.assertEqual(report["synthetic_controls"]["weighted_ties"], 2)

    def test_missing_storage_or_bad_arguments_never_fall_back_or_echo(self):
        with patch.dict(os.environ, FIELDBOOK_HOME="", FIELDBOOK_WAVE="private-label"):
            for run in (command("pilot"), command("rehearse", config="private-label"),
                        command("pilot", "--unexpected", "private-label")):
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(run.stdout, "")
                self.assertNotRegex(run.stderr, "Traceback|private-label")
                self.assertIn("refused", run.stderr.lower())

    def test_wrong_size_and_ambiguous_protocol_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "plan.json"
            source = json.dumps(json.loads(Path(CONFIG).read_text()))
            for change in ('"slots": 60.0', '"slots": 59', '"slots": 60, "slots": 60'):
                with self.subTest(change=change):
                    config.write_text(source.replace('"slots": 60', change))
                    run = command("rehearse", config=config)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertEqual(run.stdout, "")


class OperatorPilotTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory(dir="/dev/shm"))
        self.enterContext(patch.dict(os.environ, FIELDBOOK_HOME=home, FIELDBOOK_WAVE="private-wave"))
        self.root = Path(home) / "private-wave"
        self.started = int(time.time()) - 3600
        with patch("time.time", return_value=self.started):
            FieldStudy.create("private-wave", inventory(), encrypted_storage=True)

    def submit(self, visit, second=0, *, freshness="fresh", value="a", address="a"):
        """Write a fabricated intake to the isolated SQLite copy, never an HTTP endpoint."""
        with closing(sqlite3.connect(self.root / "control.sqlite")) as db:
            code = db.execute("SELECT code FROM visits WHERE visit_id=?", (visit,)).fetchone()[0]
        digest = sha256(code.encode()).hexdigest()
        receipt = digest[:32]
        group = {"status": "available", "token": value * 64} if value else {"status": "blocked"}
        wire = {"version": 1, "groups": [group] * 4 + [{"status": "skipped"}]}
        with closing(sqlite3.connect(self.root / "intake.sqlite")) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("INSERT INTO redemptions VALUES(?,?)", (digest, receipt))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,NULL)",
                       (receipt, self.started + second, freshness, address * 64))
            db.execute("INSERT INTO consents VALUES(?,'study-v1',0)", (receipt,))
            db.execute("INSERT INTO evidence VALUES(?,?)", (receipt, json.dumps(wire)))

    def finish(self, field):
        # Close the untouched synthetic positions as expired, distinct from explicit no-shows.
        with patch("time.time", return_value=self.started + 172801):
            field.maintenance()
            freeze(field)

    def report(self):
        run = command("pilot")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        self.assertNotRegex(run.stdout, r"[0-9a-f]{32}|P[0-9]{2}|private-wave|expected_ref|token|ticket")
        report = json.loads(run.stdout)
        self.assertEqual(report["source"], "operator")
        self.assertEqual(report["verdict"], "exploratory")
        self.assertNotIn("synthetic_controls", report)
        return report

    def test_no_manufactured_success(self):
        self.submit("P01-0")
        self.submit("P01-1", 310, freshness="present")
        self.submit("P01-2", 620)  # Requested changed, actually same.
        self.submit("P02-0", value="b")
        self.submit("P02-1", 320, value="b", address="b")
        self.submit("P02-2", 650, value=None)
        with FieldStudy("private-wave") as field:
            packet = field._queue.snapshot()
            packet["joins"].append(packet["joins"][0].copy())
            with self.assertRaises(StudyError, msg="A duplicate receipt must abort the whole join"):
                join_receipts(packet)
            field.sync()
            field.review("P01-0", NORMAL)
            field.review("P01-1", PRIVATE)
            field.review("P01-2", PRIVATE)
            field.review("P02-0", NORMAL)
            field.mark("P02-1", "device_mismatch")
            field.review("P02-2", PRIVATE)
            field.mark("P09-0", "no_show")
            field.mark("P10-0", "interrupted")
            self.finish(field)
        report = self.report()
        self.assertEqual(report["pool_size"], 2)
        cases = report["cases"]
        self.assertEqual(cases["N-S"]["reasons"]["marker_present"], 1)
        self.assertEqual(cases["N-C"]["reasons"]["network_mismatch"], 1)
        self.assertEqual(cases["N-C"]["reasons"]["device_mismatch"], 1)
        self.assertEqual(cases["N-C"]["status"], "unmeasured")
        self.assertEqual(cases["U"]["reasons"]["no_show"], 1)
        self.assertEqual(cases["U"]["reasons"]["interrupted"], 1)
        self.assertEqual(cases["U"]["attempted"], 1)
        self.assertEqual(report["unavailable_query_groups"], {"blocked": 4, "skipped": 1})
        for variant in report["exact"].values():
            outcomes = variant["cases"]
            self.assertEqual(outcomes["N-S"]["unknown_reasons"], {"missing": 1})
            self.assertEqual(outcomes["N-S"]["observed"], dict(correct=0, wrong=0, unknown=1))
            self.assertEqual(outcomes["N-S"]["conservative"]["unknown"], 2)
            self.assertEqual(outcomes["N-C"]["conservative"]["unknown"], 2)
            self.assertEqual(outcomes["U"]["observed"]["false_links"], 0)
            self.assertEqual(outcomes["U"]["conservative"]["false_links"], 1)

    def test_empty_anchor_and_witnessed_failures_stay_in_their_denominators(self):
        self.submit("P02-0")
        self.submit("P01-2", 650, address="b")
        self.submit("P09-0", 310)
        proof = dict(revision="study-v1", canvas=False, attempted_at=self.started, address_tag="a" * 64)
        with FieldStudy("private-wave") as field:
            field.sync()
            field.review("P02-0", NORMAL)
            field.record_failure("P01-0", PRIVATE, proof)
            proof["attempted_at"] += 310
            field.record_failure("P01-1", PRIVATE, proof)
            field.review("P01-2", PRIVATE)
            field.review("P09-0", UNSEEN)
            field.record_failure("P10-0", UNSEEN, proof)
            self.finish(field)
        report = self.report()
        self.assertEqual(report["pool_size"], 2)
        self.assertEqual(report["enrollment"]["dispositions"]["collection_failed"], 1)
        self.assertEqual(report["cases"]["N-S"]["valid"], 1)
        self.assertEqual(report["cases"]["N-S"]["scoreable"], 0)
        self.assertEqual(report["cases"]["U"]["valid"], 2)
        self.assertEqual(report["cases"]["U"]["scoreable"], 1)
        plain = report["exact"]["no_canvas"]
        self.assertEqual(plain["enrollment"]["incomplete_records"], 1)
        self.assertEqual(plain["cases"]["N-S"]["unknown_reasons"], {"collection_failed": 1})
        self.assertEqual(plain["cases"]["N-C"]["observed"], dict(correct=0, wrong=1, unknown=0))
        self.assertEqual(plain["cases"]["U"]["observed"], dict(false_links=1, unknown=1))
        self.assertEqual(plain["cases"]["U"]["false_link_rate"], dict(observed=0.5, conservative=0.5))
        self.assertEqual(plain["cases"]["N-C"]["correct_rate"]["observed"], 0)
        canvas = report["exact"]["with_canvas"]
        self.assertEqual(canvas["cases"]["U"]["observed"], dict(false_links=0, unknown=2))

    def test_only_current_untampered_completed_freeze_can_run(self):
        def refused():
            run = command("pilot")
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, "")
            self.assertNotRegex(run.stderr, r"private-wave|[0-9a-f]{32}|Traceback")
            self.assertIn("refused", run.stderr.lower())
        refused()
        with FieldStudy("private-wave") as field:
            self.finish(field)
        report = self.report()
        self.assertEqual(report["pool_size"], 0)
        self.assertTrue(all(c["status"] == "unmeasured" for c in report["cases"].values()))
        self.assertIsNone(report["exact"]["no_canvas"]["cases"]["U"]["false_link_rate"]["observed"])
        role = self.root / "evaluation.json"
        saved = role.read_bytes()
        role.write_bytes(saved + b" ")
        refused()
        role.write_bytes(saved)
        with FieldStudy("private-wave") as field:
            field.withdraw("P01")
        refused()

    def test_rejects_an_unseen_only_exception_for_an_enrollment(self):
        with FieldStudy("private-wave") as field:
            field.mark("P01-0", "deviation")
            # Simulate an inconsistent coordinator disposition before the export is sealed.
            with closing(sqlite3.connect(self.root / "control.sqlite")) as db, db:
                db.execute("UPDATE visits SET reason='not_new' WHERE visit_id='P01-0'")
            self.finish(field)
        run = command("pilot")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "")
        self.assertNotRegex(run.stderr, "P01|not_new|Traceback")


class SealTests(unittest.TestCase):
    def test_both_predictions_are_immutable_before_any_answers_are_needed(self):
        from study.cli import seal_predictions
        wire = dict(version=1, groups=[dict(status="available", token="a" * 64)] * 5)
        ref, query = "1" * 32, "2" * 32
        scoring = dict(references=[dict(id=ref, observation=wire)],
                       queries=[dict(id=query, observation=wire)])
        sealed = seal_predictions(scoring)
        scoring["queries"][0]["observation"] = None
        for name in ("no_canvas", "with_canvas"):
            self.assertEqual(sealed.decisions[name][query].ref_id, ref)
            with self.assertRaises(TypeError):
                sealed.decisions[name][query] = None
            with self.assertRaises(TypeError):
                sealed.decisions[name] = {}

    def test_rejects_identity_leaks_duplicate_handles_and_extra_fields(self):
        from study.cli import seal_predictions
        wire = dict(version=1, groups=[dict(status="blocked")] * 5)
        ref = dict(id="1" * 32, observation=wire)
        query = dict(id="2" * 32, observation=wire)
        data = dict(references=[ref], queries=[query])
        for bad in ({**data, "label": "private"},
                    {**data, "references": [{**ref, "case": "P-C"}]},
                    {**data, "queries": [{**query, "expected_ref": ref["id"]}]},
                    {**data, "queries": [{**query, "observation": {**wire, "ticket": "private"}}]},
                    {**data, "queries": [{**query, "id": "P01-0"}]},
                    {**data, "queries": [ref]},
                    {**data, "queries": [query, query]}):
            with self.assertRaises(ValueError):
                seal_predictions(bad)
