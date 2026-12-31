"""Count planned positions independently of ticket replacements and dispositions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ops.v6.console import form
from ops.v6.demo import Demo


class AttemptStages(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.demo = Demo(self.home)
        self.addCleanup(self.demo.close)
        self.op = self.demo.op
        self.demo.prepare()
        self.demo.begin()

    def read(self):
        return json.loads((self.home/"ledger.json").read_text())

    def finish(self):
        while self.op("status")["next"]:
            self.op("skip", status="not_attempted")
        self.demo.import_booking()
        self.demo.cleanup()
        self.op("close", incomplete=True)
        self.op("evaluate")
        return json.loads((self.home/"analysis.json").read_text())

    def test_three_unissued_skips_count_zero_attempts_across_48_positions(self):
        for _ in "SRP":
            self.op("skip", status="continuity_lost")
        self.assertEqual(len(self.read()["issues"]), 0)
        report = self.finish()
        coverage = report["coverage"]
        self.assertEqual(coverage["attempted"], 0)
        self.assertEqual(coverage["issued"], 0)
        self.assertEqual(coverage["attempts_unknown"], 0)
        self.assertEqual(coverage["dispositions"], {"continuity_lost": 3, "not_attempted": 45})
        self.assertEqual(len(report["positions"]), 48)
        for row in report["positions"].values():
            self.assertIs(row["issued"], False)
            self.assertIs(row["attempted"], False)
        for view in report["views"].values():
            for method in view["methods"].values():
                self.assertEqual(method["issued"], 0)
                self.assertEqual(method["attempted"], 0)
                self.assertIsNone(method["selected_per_attempt"])

    def test_unverified_ticket_and_skip_cannot_claim_activity(self):
        for status in ("storage_rejected", "collection_failed"):
            with self.assertRaises(ValueError):
                self.op("skip", status=status)
        with self.assertRaises(ValueError):
            self.op("skip", status="cancelled", attempted=True)
        self.op("issue")
        self.demo.sql("revoke")
        snapshot = self.demo.snapshot()
        for packet in (dict(status="storage_rejected"), dict(status="collection_failed"),
                       dict(status="cancelled", attempted=True), dict(status="interrupted", attempted=None)):
            with self.assertRaises(ValueError):
                self.op("reconcile", snapshot=snapshot, **packet)
        self.op("reconcile", status="cancelled", snapshot=snapshot)
        self.assertEqual(self.read()["records"]["B01-S"],
                         dict(status="cancelled", issued=True, attempted=False))

    def test_guided_cancellation_before_checks_and_during_collection(self):
        self.demo.issue()
        self.demo.submit()
        self.demo.accept()
        for reply, expected in (("no", False), ("yes", True)):
            self.demo.issue()
            self.demo.sql("revoke")
            snapshot = self.demo.snapshot()
            for extra in ({}, {"attempted": 0}, {"attempted": "no"}, {"attempted": False, "issued": True}):
                with self.assertRaises(ValueError):
                    self.op("reconcile", status="cancelled", snapshot=snapshot, **extra)
            answers = iter(["cancelled", reply, json.dumps(snapshot)])
            packet = form(self.home, "reconcile", lambda label, hidden=False: next(answers))
            self.assertIs(packet["attempted"], expected)
            self.op("reconcile", **packet)
        report = self.finish()
        self.assertEqual(report["coverage"]["issued"], 3)
        self.assertEqual(report["coverage"]["attempted"], 2)
        self.assertIs(report["positions"]["B01-R"]["attempted"], False)
        self.assertIs(report["positions"]["B01-P"]["attempted"], True)
        self.assertEqual(report["views"]["full"]["methods"]["C4"]["selected_per_attempt"], 0)

    def test_guided_uncertain_interruption_stays_unknown_after_import(self):
        self.demo.issue()
        self.op("uncertain")
        self.demo.sql("revoke")
        answers = iter(["interrupted", "unknown", json.dumps(self.demo.snapshot())])
        packet = form(self.home, "reconcile", lambda label, hidden=False: next(answers))
        self.assertIsNone(packet["attempted"])
        self.op("reconcile", **packet)
        report = self.finish()
        self.assertIsNone(report["positions"]["B01-S"]["attempted"])
        self.assertEqual(report["coverage"]["issued"], 1)
        self.assertEqual(report["coverage"]["attempted"], 0)
        self.assertEqual(report["coverage"]["attempts_unknown"], 1)

    def test_expiry_during_checks_is_terminal_and_requires_proof(self):
        self.demo.issue()
        self.demo.sql("revoke")
        with self.assertRaises(ValueError):
            self.op("reconcile", snapshot=self.demo.snapshot(), status="expired", attempted=True)
        self.demo.now += 900
        snapshot = self.demo.snapshot()
        with self.assertRaises(ValueError):
            self.op("reconcile", snapshot=snapshot, status="expired")
        self.op("reconcile", snapshot=snapshot, status="expired", attempted=True)
        self.assertEqual(self.op("status")["next"], "B01-R")
        self.assertEqual(self.finish()["coverage"]["attempted"], 1)

    def expire(self):
        self.demo.issue()
        self.demo.now += 900
        self.demo.sql("revoke")
        self.op("reconcile", status="expired_unused", not_started=True, snapshot=self.demo.snapshot())

    def test_skip_after_unused_expiry_keeps_issue(self):
        self.expire()
        self.op("skip", status="continuity_lost")
        report = self.finish()
        self.assertEqual(report["coverage"]["attempted"], 0)
        self.assertEqual(report["coverage"]["issued"], 1)
        self.assertIs(report["positions"]["B01-S"]["issued"], True)

    def test_two_unused_expiries_and_delivery_count_one_position(self):
        self.expire()
        self.expire()
        self.demo.issue()
        self.demo.submit()
        self.demo.accept()
        report = self.finish()
        self.assertEqual([entry["state"] for entry in self.read()["issues"]],
                         ["expired_unused", "expired_unused", "accepted"])
        self.assertEqual(report["coverage"]["issued"], 1)
        self.assertEqual(report["coverage"]["attempted"], 1)
        self.assertEqual(report["coverage"]["attempts_unknown"], 0)
