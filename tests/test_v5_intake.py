from copy import deepcopy
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from ops.v5.adjudicate import adjudicate
from ops.v5.intake import snapshot
from ops.v5.protocol import VISIT
from tests.v5_support import EPOCH, setup, build


class IntakeTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"intake.sqlite"
        self.state, self.packet = setup()
        self.now = EPOCH+910
        build(self.path, self.state, self.packet)

    def read(self):
        return snapshot(self.path, self.state["issues"], self.now)

    def test_full_scope_reconciliation(self):
        before = self.path.read_bytes()
        records = self.read()
        self.assertEqual(len(records), 28)
        self.assertEqual(records["T1A-0"]["received_at"], EPOCH+20)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        for sql in (
            "INSERT INTO tickets VALUES(printf('%064x',1),12,120)",
            "UPDATE tickets SET valid_until=valid_until+1",
            "DELETE FROM tickets WHERE digest=(SELECT min(digest) FROM tickets)",
            "DELETE FROM quality WHERE receipt=(SELECT min(receipt) FROM quality)",
            "UPDATE consents SET canvas=1",
            "UPDATE evidence SET observation=json_set(observation,'$.displayParts',1)",
            "UPDATE evidence SET observation=json_set(observation,'$.groups[4].status','error')",
            "UPDATE evidence SET observation=json_set(observation,'$.groups[1].status','other')",
            "UPDATE quality SET received_at=0",
            "UPDATE quality SET address_tag=NULL,operator_tag=printf('%064x',1)",
            "CREATE TABLE other(content TEXT)",
        ):
            with self.subTest(sql=sql):
                build(self.path, self.state, self.packet, alter=lambda d: d.execute(sql))
                with self.assertRaises(ValueError):
                    self.read()

    def test_wrong_consent_version_rejected_at_both_boundaries(self):
        invalid = "UPDATE consents SET revision='unknown'"
        with self.assertRaises(sqlite3.IntegrityError):
            build(self.path, self.state, self.packet, alter=lambda db: db.execute(invalid))

        def damaged_fixture(db):
            db.execute("PRAGMA ignore_check_constraints=ON")
            db.execute(invalid)

        build(self.path, self.state, self.packet, alter=damaged_fixture)
        with self.assertRaises(ValueError):
            self.read()

    def test_scope_does_not_allow_future_aged_or_unreleased_measurements(self):
        for self.now in (EPOCH+19, EPOCH+20+48*3600):
            with self.assertRaises(ValueError):
                self.read()
        self.now = EPOCH+800
        for invalid in (None, EPOCH+21):
            self.state["issues"]["T1A-0"]["released"] = invalid
            with self.assertRaises(ValueError):
                self.read()

    def test_file_protections(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.read()
        self.path.chmod(0o600)
        link = self.path.with_suffix(".copy")
        os.link(self.path, link)
        with self.assertRaises(ValueError):
            self.read()
        link.unlink()
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            snapshot(link, self.state["issues"], self.now)
        self.path.with_name("intake.sqlite-wal").touch()
        with self.assertRaises(ValueError):
            self.read()

    def test_missing_u_cannot_be_absent_or_failed(self):
        for outcome in ("no_show", "expired", "declined", "collection_failed", "withdrawn"):
            data = deepcopy(self.packet)
            data["visits"]["T1C-0"] = dict.fromkeys(VISIT)
            data["visits"]["T1C-0"].update(outcome=outcome)
            with self.subTest(outcome=outcome), self.assertRaises(ValueError):
                adjudicate(self.state, data, self.read(), self.now)
        data = deepcopy(self.packet)
        data["visits"]["T1C-0"].update(outcome="collection_failed", receipt=None,
                                      marker="fresh", at=EPOCH+780)
        records = self.read()
        with self.assertRaises(ValueError):
            adjudicate(self.state, data, records, self.now)
        del records["T1C-0"]
        result = adjudicate(self.state, data, records, self.now)
        self.assertEqual(result[-4]["status"], "collection_failed")
        with self.assertRaises(ValueError):
            adjudicate(self.state, data, records, EPOCH+899)

    def test_clock_and_mode_boundaries(self):
        records = self.read()
        def observed(key):
            rows = adjudicate(self.state, self.packet, records, EPOCH+2000)
            return next(x for x in rows if x["visit"] == key)
        for key, gap, expected in [("T1A-1", 299, "outside_window"), ("T1A-1", 300, None),
                                   ("T1A-2", 1800, None), ("T1A-2", 1801, "outside_window")]:
            records = self.read()
            records[key]["received_at"] = EPOCH+20+gap
            self.assertEqual(observed(key)["reason"], expected)
        records = self.read()
        records["T1A-2"]["received_at"] = EPOCH+380
        self.assertEqual(observed("T1A-2")["reason"], "out_of_order")
        records = self.read()
        records["T1C-0"]["received_at"] = EPOCH+640
        self.assertEqual(observed("T1C-0")["reason"], "out_of_order")
        records = self.read()
        self.state["preflight"]["at"] = EPOCH+380
        with self.assertRaises(ValueError):
            observed("T1A-1")
        self.state["preflight"]["at"] = EPOCH+100
        for field, value, reason in [("closed", False, "closure_failed"), ("mode", "normal", "mode_mismatch"),
                                     ("connection", "cellular", "transport_mismatch"), ("closed", None, "closure_unverified")]:
            self.state, self.packet = setup()
            self.packet["visits"]["T1A-1"][field] = value
            self.assertEqual(observed("T1A-1")["reason"], reason)
        self.state, self.packet = setup()
        records["T1A-1"]["freshness"] = "present"
        self.assertEqual(observed("T1A-1")["reason"], "marker_present")
        records["T1A-1"]["freshness"] = "unverified"
        self.assertEqual(observed("T1A-1")["status"], "valid")
        self.assertEqual(observed("T1A-1")["reason"], "marker_unverified")
        records["T1A-1"]["freshness"] = "fresh"
        records["T1A-1"]["address_tag"] = "7"*64
        self.assertEqual(observed("T1A-1")["reason"], "edge_mismatch")
        records["T1A-1"]["address_tag"] = None
        self.assertEqual(observed("T1A-1")["reason"], "edge_unverified")

    def test_unconfirmed_provenance_and_custody(self):
        for field, value in (("collector", "0"*64), ("key_scope", "1"*16), ("scoped", False)):
            data = dict(self.packet)
            data[field] = value
            with self.assertRaises(ValueError):
                adjudicate(self.state, data, self.read(), self.now)
        for k, x in (("receipt", "3"*32), ("device", "1"*16), ("profile", "3"*16),
                     ("consent", False), ("continuity", False), ("consent", 1)):
            data = deepcopy(self.packet)
            data["visits"]["T1B-2"][k] = x
            with self.subTest(k=k), self.assertRaises(ValueError):
                adjudicate(self.state, data, self.read(), self.now)
