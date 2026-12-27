"""Private study boundary tests. All inputs are artificial."""

import http.client
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from ops import StudyError
from ops.coordinator import LocalStudy
from ops.field import FieldStudy
from ops.intake import BRIDGE, NodeQueue
from ops.records import join_receipts
from ops.roster import TEMPLATE, pilot_manifest
from ops.transfer import freeze, load_labels, load_scoring
from study.manifest import Slot
from study.types import parse_observation


def inventory():
    return {f"P{i:02}": {"device_id": f"d{i}", "profile_id": f"u{i}", "household_id": f"h{i}"}
            for i in range(1, 61)}


class ScheduleTests(unittest.TestCase):
    def test_identifiers_cannot_split_households_by_padding(self):
        labels = dict(visit_id="v", unit_id="u", device_id="d", household_id="h")
        for key in labels:
            for value in (" leading", "trailing\t"):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    Slot(**{**labels, key: value}, split="pilot", platform="iOS Safari", role="normal")

    def test_uses_canonical_order_without_substituting_template_for_inventory(self):
        manifest = pilot_manifest()
        self.assertEqual(Counter(row.case for row in manifest.rows),
                         {None: 40, "N-S": 20, "P-S": 20, "N-C": 20, "P-C": 20, "U": 20})
        self.assertEqual(manifest.rows[0].unit_id, "P01")
        field = pilot_manifest(inventory())
        self.assertEqual([row.visit_id for row in field.rows[:3]], ["P01-0", "P01-1", "P01-2"])
        self.assertEqual([row.unit_id for row in field.rows[:3]], ["u1"] * 3)
        self.assertEqual(field.rows[24].role, "unseen")
        self.assertEqual(field.rows[24].device_id, "d9")
        self.assertEqual(field.rows[24].household_id, "h9")

    def test_incomplete_or_reused_inventory_cannot_establish_newness(self):
        for change in ({"device_id": "d1"}, {"profile_id": "u1"}, {"household_id": " h1"},
                       {"household_id": ""}, {"device_id": None}, {"name": "extra"}):
            assigned = inventory()
            assigned["P09"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                pilot_manifest(assigned)
        with self.assertRaises(ValueError):
            pilot_manifest({})


def send(origin, code):
    """Exercise real participant-only HTTP, without a proxy or a follow-up."""
    client = http.client.HTTPConnection("127.0.0.1", urlsplit(origin).port, timeout=5)
    try:
        client.request("POST", "/v1/visits", body=json.dumps({
            "ticket": code, "consent": {"revision": "study-v1", "accepted": True, "canvas": False},
            "freshness": "fresh", "observation": observation(),
        }), headers={"Origin": origin, "Content-Type": "application/json"})
        response = client.getresponse()
        return response.status, json.loads(response.read()).get("receipt")
    finally:
        client.close()


def observation():
    return {"version": 1, "groups": [{"status": "blocked"}] * 4 + [{"status": "skipped"}]}


class BridgeTests(unittest.TestCase):
    def test_real_worker_refuses_reuse_after_verified_purge(self):
        now = int(time.time())
        digest = sha256(b"2" * 32).hexdigest()
        other = sha256(b"3" * 32).hexdigest()
        queue = NodeQueue("1" * 64, [
            dict(digest=d, valid_from=now, valid_until=now + 60) for d in (digest, other)
        ])
        try:
            origin = queue.url
            self.assertRegex(origin, r"^http://127\.0\.0\.1:\d+$")
            status, receipt = send(origin, "2" * 32)
            self.assertEqual(status, 201)
            self.assertEqual(send(origin, "2" * 32)[0], 409)
            self.assertFalse(queue.revoke_unused(digest))
            self.assertTrue(queue.revoke_unused(other))
            self.assertEqual(send(origin, "3" * 32)[0], 403)
            packet = queue.snapshot()
            self.assertTrue(packet["joins"] == [{"receipt": receipt, "digest": digest}])
            self.assertIsNone(packet["quality"][0]["address_tag"])
            self.assertEqual(queue.expire(), [])
            queue.purge([digest])
            self.assertEqual(sum(map(len, queue.snapshot().values())), 0)
            self.assertEqual(send(origin, "2" * 32)[0], 403)
        finally:
            queue.close()
        with self.assertRaises(OSError):
            send(origin, "2" * 32)

    def test_child_rejects_untyped_commands_and_stops_on_eof_or_signals(self):
        for stop in (None, signal.SIGINT, signal.SIGTERM, "invalid"):
            with self.subTest(stop=stop), subprocess.Popen(
                ["node", str(BRIDGE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, start_new_session=True
            ) as proc:
                try:
                    before = set(Path("/dev/shm").glob("fieldbook-??????"))
                    start = dict(op="start", key="1" * 64, tickets=[
                        dict(digest="f" * 64, valid_from=1, valid_until=2),
                    ])
                    proc.stdin.write(json.dumps(start) + "\n")
                    proc.stdin.flush()
                    origin = json.loads(proc.stdout.readline())["result"]["url"]
                    created = set(Path("/dev/shm").glob("fieldbook-??????")) - before
                    if stop == "invalid":
                        proc.stdin.write('{"op":"snapshot","extra":"secret-test"}\n')
                        proc.stdin.flush()
                        self.assertEqual(proc.stdout.readline().strip(), '{"error":"unavailable"}')
                    elif stop is None:
                        proc.stdin.close()
                    else:
                        proc.send_signal(stop)
                    proc.wait(timeout=10)
                    self.assertFalse(any(path.exists() for path in created))
                    self.assertEqual(proc.returncode, 1 if stop == "invalid" else 0)
                    self.assertFalse(proc.stderr.read())
                    with self.assertRaises(OSError):
                        send(origin, "2" * 32)
                finally:
                    if proc.poll() is None:
                        proc.kill()


def visit(state, number=1, index=0):
    return state["slots"][number - 1]["visits"][index]


NORMAL = dict(device=True, profile=True, mode=True)
PRIVATE = dict(**NORMAL, teardown=True)
UNSEEN = dict(**PRIVATE, newness=True)


class OperatorTests(unittest.TestCase):
    def setUp(self):
        self.study = LocalStudy()
        self.addCleanup(self.study.close)

    def submit(self, target):
        status, receipt = send(self.study.url, self.study.reveal(target))
        self.assertEqual(status, 201)
        return receipt

    def test_all_planned_no_material_in_snapshot_and_no_implicit_attempts(self):
        state = self.study.snapshot()
        self.assertIs(state["rehearsal"], True)
        self.assertEqual(len(state["slots"]), 60)
        self.assertEqual(state["counts"], dict(planned=140, pending=140, attempted=0,
                                               received=0, checked=0, unusable=0, withdrawn=0, lost=0))
        self.assertEqual(visit(state)["kind"], "anchor")
        self.assertEqual(visit(state, 9)["kind"], "unseen")
        self.assertEqual(visit(state, 2, 1)["network"], "changed")
        self.assertEqual(visit(state, 1, 1)["mode"], "private")
        self.assertFalse(visit(state, 1, 1)["can_reveal"])
        with self.assertRaises(StudyError):
            self.study.reveal("P01-1")
        code = self.study.reveal("P01-0")
        self.assertTrue(len(code) == 32 and code == self.study.reveal("P01-0"))
        self.assertFalse(code in str(self.study.snapshot()))
        with self.assertRaises(StudyError):
            self.study.review("P01-0", NORMAL)
        for key, disposition in (("P01-0", "declined"), ("P02-0", "no_show")):
            state = self.study.mark(key, disposition)
        self.assertEqual(state["counts"]["attempted"], 0)
        self.assertEqual(send(self.study.url, code)[0], 403)
        state = self.study.mark("P09-0", "interrupted")
        self.assertEqual(visit(state, 9)["status"], "unverified")
        self.assertEqual(state["counts"]["attempted"], 1)
        self.assertEqual(state["counts"]["unusable"], 3)

    def test_mark_rechecks_expected_receipt_after_sync(self):
        receipt = self.submit("P01-0")
        with self.assertRaises(StudyError):
            self.study.mark("P01-0", "interrupted", expected_receipt=None)
        self.assertEqual(visit(self.study.snapshot())["receipt"], receipt)
        with self.assertRaises(StudyError):
            self.study.mark("P01-0", "wrong_mode", expected_receipt="0" * 32)
        state = self.study.mark("P01-0", "wrong_mode", expected_receipt=receipt)
        self.assertEqual(visit(state)["status"], "deviation")
        state = self.study.mark("P01-1", "declined", expected_receipt=None)
        self.assertEqual(visit(state, 1, 1)["status"], "declined")

    def test_receipt_never_establishes_identity_or_newness(self):
        receipt = self.submit("P09-0")
        with self.assertRaises(StudyError):
            self.study.mark("P09-0", "no_show")
        with self.assertRaises(StudyError):
            self.study.reveal("P09-0")
        state = self.study.sync()
        unseen = visit(state, 9)
        self.assertEqual(unseen["status"], "received")
        self.assertTrue(unseen["receipt"] == receipt)
        self.assertEqual(unseen["required"], list(UNSEEN))
        self.assertIsNone(unseen["actual"])
        self.assertFalse(any(term in str(state) for term in (
            "tag", "secret", "address", "received_at", "observation", "digest", "groups", "ticket",
            "profile_id", "device_id", "household_id", "token", "code",
        )))
        for checks in (PRIVATE, {**UNSEEN, "teardown": False}, {**UNSEEN, "mode": 1},
                       {**UNSEEN, "notes": "invalid"}, [], None):
            with self.assertRaises(StudyError):
                self.study.review("P09-0", checks)
        reviewed = self.study.review("P09-0", UNSEEN)
        self.assertEqual(visit(reviewed, 9)["status"], "checked")
        self.assertEqual(visit(self.study.sync(), 9)["checks"], UNSEEN)
        self.assertEqual(reviewed["counts"]["checked"], 1)
        with self.assertRaises(StudyError):
            self.study.mark("P09-0", "not_new")

    def test_rehearsal_never_claims_network_change_or_allows_retry(self):
        self.submit("P02-0")
        self.study.sync()
        self.study.review("P02-0", NORMAL)
        self.submit("P02-1")
        state = self.study.sync()
        self.assertEqual(visit(state, 2, 1)["actual"], "unverified")
        reviewed = self.study.review("P02-1", PRIVATE)
        self.assertIn(visit(reviewed, 2, 1)["status"], {"unverified", "deviation"})
        self.assertEqual(reviewed["counts"]["attempted"], 2)
        with self.assertRaises(StudyError):
            self.study.review("P02-1", PRIVATE)
        self.submit("P02-2")
        reviewed = self.study.mark("P02-2", "profile_mismatch")
        self.assertEqual(visit(reviewed, 2, 2)["status"], "deviation")
        self.assertEqual(visit(reviewed, 2, 2)["reason"], "profile_mismatch")

    def test_withdrawal_before_sync_removes_receipts_and_all_unused_codes(self):
        self.submit("P05-0")
        self.study.sync()
        self.study.review("P05-0", PRIVATE)
        code = self.study.reveal("P05-1")
        self.assertEqual(send(self.study.url, code)[0], 201)
        first = self.study.withdraw("P05")
        self.assertEqual(send(self.study.url, code)[0], 403)
        self.assertTrue(first == self.study.withdraw("P05"))
        self.assertEqual(first["counts"]["withdrawn"], 3)
        self.assertEqual(first["counts"]["attempted"], 0)
        for row in self.study.sync()["slots"][4]["visits"]:
            self.assertIsNone(row["receipt"])
            self.assertFalse(row["checks"])
            self.assertFalse(row["can_reveal"])
            with self.assertRaises(StudyError):
                self.study.reveal(row["id"])
        with self.assertRaises(StudyError):
            self.study.withdraw("P05 ")
        self.submit("P06-0")


def synthetic_packet():
    receipts = ["a" * 32, "b" * 32]
    return {
        "joins": [dict(receipt=r, digest=r * 2) for r in receipts],
        "evidence": [dict(receipt=r, observation=observation()) for r in reversed(receipts)],
        "quality": [dict(receipt=r, received_at=i, freshness="fresh", address_tag=None, operator_tag=None)
                    for i, r in enumerate(receipts, 1)],
        "consents": [dict(receipt=r, canvas=False, revision="study-v1") for r in reversed(receipts)],
    }


class ChannelTests(unittest.TestCase):
    def test_receipt_join_is_independent_of_order_and_quality(self):
        packet = synthetic_packet()
        packet["evidence"][0]["observation"]["groups"][0] = {"status": "timeout"}
        first = join_receipts(packet)
        self.assertEqual(first["a" * 64]["observation"]["groups"][0], {"status": "blocked"})
        self.assertEqual(first["b" * 64]["observation"]["groups"][0], {"status": "timeout"})
        packet["quality"][1].update(freshness="present", address_tag="f" * 64)
        self.assertEqual(first["b" * 64]["observation"], join_receipts(packet)["b" * 64]["observation"])

    def test_duplicate_missing_or_contaminated_channel_aborts_export(self):
        for channel in ("joins", "quality", "evidence", "consents"):
            for kind in ("missing", "duplicate", "extra"):
                packet = synthetic_packet()
                rows = packet[channel]
                if kind == "missing":
                    rows.pop()
                elif kind == "duplicate":
                    rows[1] = rows[0]
                else:
                    rows[0].update(label="unexpected")
                with self.subTest(channel=channel, kind=kind), self.assertRaises(ValueError):
                    join_receipts(packet)
        for channel, change in (
            ("quality", {"received_at": True}), ("quality", {"freshness": "wrong"}),
            ("quality", {"address_tag": "invalid"}), ("quality", {"operator_tag": 123}),
            ("consents", {"revision": "wrong"}), ("consents", {"canvas": 1}),
            ("joins", {"digest": "b" * 64}), ("joins", {"receipt": "c" * 32}),
            ("evidence", {"observation": {**observation(), "slot": "extra"}}),
            ("evidence", {"observation": {"version": 1, "groups": [{"status": "blocked"}] * 5}}),
        ):
            packet = synthetic_packet()
            packet[channel][0].update(change)
            with self.subTest(channel=channel), self.assertRaises(ValueError):
                join_receipts(packet)


class FieldTests(unittest.TestCase):
    """Exercise a controlled SQLite copy using the real Worker migration."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/dev/shm")))
        self.enterContext(patch.dict(os.environ, FIELDBOOK_HOME=str(self.home)))
        self.root = self.home / "trial"
        self.started = int(time.time()) - 3600
        with patch("time.time", return_value=self.started):
            FieldStudy.create("trial", inventory(), encrypted_storage=True)

    def _db(self, filename):
        return closing(sqlite3.connect(self.root / filename))

    def submit(self, target, second=0, address="a", freshness="fresh", evidence=True):
        """Only this fixture simulates a field intake. The bridge exercises real D1."""
        with self._db("control.sqlite") as control:
            code = control.execute("SELECT code FROM visits WHERE visit_id=?", (target,)).fetchone()[0]
        digest = sha256(code.encode("ascii")).hexdigest()
        receipt = digest[:32]
        with self._db("intake.sqlite") as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("INSERT INTO redemptions VALUES(?,?)", (digest, receipt))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?)",
                       (receipt, self.started + second, freshness, address * 64 if address else None, None))
            db.execute("INSERT INTO consents VALUES(?,'study-v1',0)", (receipt,))
            if evidence:
                db.execute("INSERT INTO evidence VALUES(?,?)", (receipt, json.dumps(observation())))
        return receipt

    def command(self, module, *args):
        return subprocess.run([sys.executable, "-m", "ops." + module, *args],
                              capture_output=True, timeout=10)

    def test_only_operator_owned_private_storage_and_independent_inventory(self):
        with self.assertRaises(StudyError):
            FieldStudy.create("other", None, encrypted_storage=True)
        with self.assertRaises(StudyError):
            FieldStudy.create("other", inventory(), encrypted_storage=False)
        with self.assertRaises(StudyError):
            FieldStudy.create("trial", inventory(), encrypted_storage=True)
        for name in ("../trial", ".", "/absolute", "", "trial ", None):
            with self.subTest(name=name), self.assertRaises(StudyError):
                FieldStudy(name)
        for path in self.root.rglob("*"):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.home.chmod(0o755)
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        self.home.chmod(0o700)
        (self.home / "alias").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(StudyError):
            FieldStudy("alias")
        with self._db("control.sqlite") as db:
            codes = [row[0] for row in db.execute("SELECT code FROM visits")]
            self.assertTrue(len(set(codes)) == 140 and all(len(code) == 32 for code in codes))
        with self._db("intake.sqlite") as db:
            self.assertEqual([column[1] for column in db.execute("PRAGMA table_info(tickets)")],
                             ["digest", "valid_from", "valid_until"])
            issued = {row[0] for row in db.execute("SELECT digest FROM tickets")}
            self.assertTrue(issued == {sha256(code.encode("ascii")).hexdigest() for code in codes})

    def test_no_partial_transfer_and_no_private_diagnostics(self):
        receipt = self.submit("P01-0")
        self.submit("P09-0", evidence=False)
        result = self.command("transfer", "--wave", "trial", "--verify")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(receipt.encode() in result.stderr + result.stdout)
        self.assertFalse(b"Traceback" in result.stderr)
        with self._db("control.sqlite") as control, self._db("intake.sqlite") as queue:
            self.assertEqual(control.execute("SELECT count(*) FROM evidence").fetchone()[0], 0)
            self.assertEqual(queue.execute("SELECT count(*) FROM redemptions").fetchone()[0], 2)
            with queue:
                queue.execute("INSERT INTO evidence SELECT receipt,? FROM redemptions WHERE receipt<>?",
                              (json.dumps(observation()), receipt))
        result = self.command("transfer", "--wave", "trial", "--verify")
        self.assertEqual(result.returncode, 0)
        self.assertFalse(receipt.encode() in result.stderr + result.stdout)
        with self._db("intake.sqlite") as queue:
            self.assertEqual(queue.execute("SELECT count(*) FROM tickets").fetchone()[0], 138)
            for table in ("redemptions", "evidence", "quality", "consents"):
                self.assertEqual(queue.execute("SELECT count(*) FROM " + table).fetchone()[0], 0)
            self.assertIsNone(queue.execute("PRAGMA foreign_key_check").fetchone())
        with FieldStudy("trial") as field:
            self.assertTrue(visit(field.snapshot())["receipt"] == receipt)
            with self.assertRaises(StudyError):
                field.reveal("P01-0")

    def test_exception_cannot_downgrade_a_prior_marker_when_identity_is_unproven(self):
        with FieldStudy("trial") as field:
            for number, reason in enumerate(("unverified", "interrupted", "deviation", "wrong_mode"), 5):
                with self.subTest(reason=reason):
                    target = f"P{number:02}-0"
                    receipt = self.submit(target, freshness="present")
                    with self.assertRaises(StudyError):
                        field.mark(target, "no_show")
                    result = field.mark(target, reason, expected_receipt=receipt)
                    saved = visit(result, number)
                    self.assertEqual((saved["status"], saved["reason"]), ("deviation", "marker_present"))
                    self.assertEqual(saved["checks"], {})
                    self.assertTrue(saved["receipt"] == receipt)
            self.assertEqual(result["counts"]["attempted"], 4)
            self.assertEqual(result["counts"]["unusable"], 4)
            self.assertEqual(result["counts"]["checked"], 0)

    def test_label_uses_timing_edge_and_manual_checks_without_retries(self):
        for slot in ("P01", "P02", "P03", "P04", "P05"):
            self.submit(slot + "-0")
        self.submit("P01-1", 300)
        self.submit("P01-2", 1800, "b")
        self.submit("P02-1", 320)  # planned changed, observed same
        self.submit("P02-2", 330, freshness="present")
        self.submit("P03-1", 299)
        self.submit("P03-2", 1801, "b")
        self.submit("P04-1", 600, address=None)
        self.submit("P05-1", 601, freshness="unverified")
        self.submit("P09-0", 602)
        with FieldStudy("trial") as field:
            field.sync()
            for slot in ("P01", "P02", "P03", "P04", "P05"):
                field.review(slot + "-0", PRIVATE if slot == "P05" else NORMAL)
            for target, expected, reason in (
                ("P01-1", "valid", None), ("P01-2", "valid", None),
                ("P02-1", "deviation", "network_mismatch"), ("P02-2", "deviation", "marker_present"),
                ("P03-1", "deviation", "outside_window"), ("P03-2", "deviation", "outside_window"),
                ("P04-1", "unverified", "network_unverified"), ("P05-1", "valid", "marker_unverified"),
            ):
                with self.subTest(target=target):
                    result = field.review(target, PRIVATE)
                    actual = visit(result, int(target[1:3]), int(target[-1]))
                    self.assertEqual((actual["status"], actual["reason"]), (expected, reason))
            with self.assertRaises(StudyError):
                field.review("P09-0", PRIVATE)
            self.assertEqual(visit(field.mark("P09-0", "not_new"), 9)["status"], "deviation")
        with self._db("control.sqlite") as db:
            tags = db.execute("""SELECT count(address_tag) FROM quality JOIN visits USING(record_id)
                                 WHERE slot IN ('P01','P02','P03','P09')""").fetchone()
            self.assertEqual(tags[0], 0)

    def test_expiry(self):
        self.submit("P01-0", evidence=False)
        with FieldStudy("trial") as field:
            with self.assertRaises(StudyError):
                field.sync()
        with patch("time.time", return_value=self.started + 172800):
            with FieldStudy("trial") as field:
                field.maintenance()
                state = field.snapshot()
                self.assertEqual(visit(state)["reason"], "lost_intake")
                self.assertEqual(visit(state, 2)["status"], "expired")
                self.assertEqual(state["counts"]["attempted"], 1)
                self.assertEqual(state["counts"]["lost"], 1)
            with self._db("intake.sqlite") as queue:
                self.assertEqual(queue.execute("SELECT count(*) FROM tickets").fetchone()[0], 0)
        FieldStudy.create("other", inventory(), encrypted_storage=True)
        backup = self.home / "copy"
        shutil.copytree(self.root, backup)
        with patch("time.time", return_value=self.started + 45 * 86400):
            with self.assertRaises(StudyError):
                FieldStudy("trial")
        self.assertFalse(self.root.exists())
        shutil.copytree(backup, self.root)
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        self.assertFalse(self.root.exists())
        with FieldStudy("other") as field:
            self.assertEqual(field.snapshot()["counts"]["pending"], 140)

    def test_withdrawal_cascades(self):
        self.submit("P01-0")
        self.submit("P01-1", 301)
        self.submit("P02-0")
        backup = self.home / "copy"
        shutil.copytree(self.root, backup)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
        self.submit("P01-2", 602, "b")
        (self.root / "models" / "candidate").write_text("derived")
        for _ in range(2):
            erased = self.command("erase", "--wave", "trial", "--slot", "P01", "--verify")
            self.assertEqual(erased.returncode, 0)
        self.assertFalse((self.root / "models").exists())
        with self._db("control.sqlite") as control, self._db("intake.sqlite") as queue:
            for table in ("quality", "evidence", "consents"):
                self.assertEqual(control.execute("SELECT count(*) FROM " + table).fetchone()[0], 1)
                self.assertEqual(queue.execute("SELECT count(*) FROM " + table).fetchone()[0], 0)
            self.assertEqual(control.execute("SELECT count(*) FROM inventory").fetchone()[0], 59)
            self.assertEqual(control.execute("SELECT count(*) FROM visits").fetchone()[0], 137)
            self.assertEqual(queue.execute("SELECT count(*) FROM tickets").fetchone()[0], 136)
        # Restore stale coordinator + queue. Both withdrawals and consumed tickets survive.
        shutil.copytree(backup, self.root, dirs_exist_ok=True)
        with FieldStudy("trial") as field:
            state = field.sync()
            self.assertEqual(state["counts"]["withdrawn"], 3)
            self.assertEqual(visit(state, 2)["reason"], "lost_intake")
            for target in ("P01-0", "P01-1", "P01-2", "P02-0"):
                with self.assertRaises(StudyError):
                    field.reveal(target)

    def test_restored_intake_never_adds_a_second_anchor(self):
        receipt = self.submit("P01-0")
        backup = self.home / "original.sqlite"
        shutil.copyfile(self.root / "intake.sqlite", backup)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
        shutil.copyfile(backup, self.root / "intake.sqlite")
        with FieldStudy("trial") as field:
            state = field.sync()
            self.assertEqual(visit(state)["status"], "valid")
            self.assertTrue(visit(state)["receipt"] == receipt)
        with self._db("control.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM evidence").fetchone()[0], 1)

    def finish_remaining(self, field):
        for slot in field.snapshot()["slots"]:
            for item in slot["visits"]:
                if item["status"] == "pending":
                    field.mark(item["id"], "no_show")

    def test_proof_required_for_verified_failure(self):
        self.submit("P01-0")
        proof = dict(attempted_at=self.started + 650, revision="study-v1",
                     canvas=False, address_tag="a" * 64)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            for invalid in (None, {}, {**proof, "revision": "other"}, {**proof, "canvas": 0},
                            {**proof, "attempted_at": True}, {**proof, "network": "same"}):
                with self.assertRaises(StudyError):
                    field.record_failure("P01-1", PRIVATE, invalid)
            with self.assertRaises(StudyError):
                field.record_failure("P09-0", PRIVATE, proof)
            with self.assertRaises(StudyError):
                field.record_failure("P01-0", PRIVATE, proof)
            self.assertEqual(visit(field.record_failure("P01-1", PRIVATE, proof), 1, 1)["status"],
                             "collection_failed")
            unproved = field.record_failure("P01-2", PRIVATE, {**proof, "attempted_at": self.started + 670,
                                                               "address_tag": None})
            self.assertEqual(visit(unproved, 1, 2)["status"], "unverified")

    def test_frozen_scoring_and_answers_separate_failures_from_missing_groups(self):
        self.submit("P01-0")
        self.submit("P01-1", 301)
        self.submit("P09-0", 700)
        with self.assertRaises(StudyError):
            load_scoring("trial")
        early = self.command("transfer", "--wave", "trial", "--verify", "--freeze")
        self.assertNotEqual(early.returncode, 0)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            field.review("P01-1", PRIVATE)
            field.review("P09-0", UNSEEN)
            field.mark("P10-0", "declined")
            field.mark("P11-0", "interrupted")
            field.withdraw("P12")
            proof = dict(attempted_at=self.started + 600, revision="study-v1",
                         canvas=False, address_tag="b" * 64)
            field.record_failure("P01-2", PRIVATE, proof)
            field.record_failure("P02-0", PRIVATE, {**proof, "attempted_at": self.started + 10})
            self.finish_remaining(field)
        result = self.command("transfer", "--wave", "trial", "--verify", "--freeze")
        self.assertEqual(result.returncode, 0)
        scoring = load_scoring("trial")
        self.assertEqual(set(scoring), {"references", "queries"})
        self.assertEqual(len(scoring["references"]), 2)
        self.assertEqual(len(scoring["queries"]), 3)
        with self._db("control.sqlite") as db:
            receipts = {row[0] for row in db.execute("SELECT receipt FROM visits WHERE receipt IS NOT NULL")}
        for record in scoring["references"] + scoring["queries"]:
            self.assertEqual(set(record), {"id", "observation"})
            self.assertTrue(len(record["id"]) == 32 and record["id"] not in receipts)
            if record["observation"] is not None:
                parse_observation(record["observation"])
        labels = load_labels("trial")
        self.assertEqual(len(labels), 140)
        self.assertTrue(all(set(label) == {"id", "case", "platform", "status", "reason",
                                          "attempted", "expected_ref"} for label in labels))
        by_id = {r["id"]: r for r in labels if r["id"]}
        self.assertEqual(len(by_id), 5)
        anchor = next(r for r in labels if r["case"] is None and r["status"] == "valid")
        for record in scoring["queries"]:
            label = by_id[record["id"]]
            if label["case"] == "U":
                self.assertIsNone(label["expected_ref"])
            else:
                self.assertTrue(label["expected_ref"] == anchor["id"])
            if label["case"] == "N-C":
                self.assertEqual(label["status"], "collection_failed")
                self.assertIsNone(record["observation"])
            else:
                self.assertEqual(label["status"], "valid")
                self.assertEqual(record["observation"], observation())
        for status, attempted in (("withdrawn", False), ("declined", False), ("unverified", True)):
            label = next(r for r in labels if r["status"] == status)
            self.assertEqual(label["attempted"], attempted)
            self.assertIsNone(label["id"])
        self.assertTrue(scoring == load_scoring("trial"))
        with patch("time.time", return_value=self.started + 42 * 86400 + 1):
            with self.assertRaises(StudyError):
                load_scoring("trial")
        (self.root / "scoring.json").write_text('{"queries":[],"references":[]}')
        with self.assertRaises(StudyError):
            load_scoring("trial")
        self.assertEqual(self.command("erase", "--wave", "trial", "--slot", "P01",
                                      "--verify").returncode, 0)
        self.assertFalse((self.root / "evaluation.json").exists())
        with self.assertRaises(StudyError):
            load_labels("trial")

    def test_future_anchor_invalidates_earlier_query(self):
        self.submit("P01-0")
        self.submit("P01-1", 320)
        self.submit("P02-0", 400)
        self.submit("P09-0", 150)
        with FieldStudy("trial") as field:
            field.sync()
            for target, checks in (("P01-0", NORMAL), ("P01-1", PRIVATE),
                                   ("P02-0", NORMAL), ("P09-0", UNSEEN)):
                field.review(target, checks)
            self.finish_remaining(field)
            freeze(field)
        labels = load_labels("trial")
        self.assertEqual(sum(row["reason"] == "future_anchor" for row in labels), 2)
        self.assertFalse(any(row["id"] for row in labels if row["case"]))

    def test_cross_wave_queue_confusion_refuses_without_modifying_either(self):
        FieldStudy.create("other", inventory(), encrypted_storage=True)
        shutil.copyfile(self.home / "other" / "intake.sqlite", self.root / "intake.sqlite")
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        with self._db("intake.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM tickets").fetchone()[0], 140)

    def test_operator_setup_does_not_echo_inventory_or_command_inputs(self):
        data = inventory()
        data["P01"]["device_id"] = "private-test-alias"
        for extra, success in (([], False), (["--encrypted-storage"], True)):
            result = subprocess.run(
                [sys.executable, "-m", "ops.roster", "--wave", "external", "--create", *extra],
                input=json.dumps(data).encode(), capture_output=True, timeout=10)
            self.assertIs(result.returncode == 0, success)
            self.assertFalse(b"private-test-alias" in result.stderr + result.stdout)
        with FieldStudy("external") as field:
            self.assertFalse(field.snapshot()["rehearsal"])
        invalid = self.command("transfer", "--wave", "external", "--verify", "private-test-alias")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertFalse(b"private-test-alias" in invalid.stderr + invalid.stdout)

    def test_expiry_only_removes_authenticated_wave_files(self):
        # An extra file in an otherwise valid wave is not a managed artifact.
        neighbor = self.root / "unmanaged"
        neighbor.write_text("preserve")
        with patch("time.time", return_value=self.started + 45 * 86400):
            with self.assertRaises(StudyError):
                FieldStudy("trial")
        self.assertTrue(neighbor.is_file())
        self.assertFalse((self.root / "control.sqlite").exists())
        # Another actual wave can be put at the retired name by mistake.
        FieldStudy.create("another", inventory(), encrypted_storage=True)
        shutil.copytree(self.home / "another", self.root, dirs_exist_ok=True)
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        self.assertTrue((self.root / "control.sqlite").is_file())
        self.assertTrue(neighbor.is_file())

    def test_new_folder_at_retired_name_is_never_removed(self):
        with patch("time.time", return_value=self.started + 45 * 86400):
            with self.assertRaises(StudyError):
                FieldStudy("trial")
        self.root.mkdir(mode=0o700)
        (self.root / "intake.sqlite").write_bytes(b"unrelated")
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        self.assertTrue((self.root / "intake.sqlite").exists())

    def test_active_operator_context_enforces_deadline(self):
        with FieldStudy("trial") as field:
            with patch("time.time", return_value=self.started + 45 * 86400):
                with self.assertRaises(StudyError):
                    field.maintenance()
            with self.assertRaises(StudyError):
                field.snapshot()
        self.assertFalse(self.root.exists())

    def test_changed_record_aborts_verification_and_keeps_recoverable_intake(self):
        self.submit("P01-0")
        with self._db("control.sqlite") as db, db:
            db.execute("""CREATE TRIGGER damage AFTER INSERT ON quality
                         BEGIN UPDATE quality SET freshness='present'; END""")
        result = self.command("transfer", "--wave", "trial", "--verify")
        self.assertNotEqual(result.returncode, 0)
        with self._db("control.sqlite") as db, db:
            db.execute("DROP TRIGGER damage")
        with FieldStudy("trial") as field:
            with self._db("intake.sqlite") as queue:
                self.assertEqual(queue.execute("SELECT count(*) FROM redemptions").fetchone()[0], 1)
            state = field.sync()
            self.assertEqual(visit(state)["freshness"], "fresh")

    def test_opaque_receipt_replay_with_different_code_is_refused(self):
        first = self.submit("P01-0")
        with FieldStudy("trial") as field:
            field.sync()
        self.submit("P09-0")
        with self._db("intake.sqlite") as db, db:
            for name in ("redemptions", "quality", "evidence", "consents"):
                db.execute("UPDATE " + name + " SET receipt=?", (first,))
        with FieldStudy("trial") as field:
            with self.assertRaises(StudyError):
                field.sync()
            self.assertEqual(field.snapshot()["counts"]["received"], 1)
        with self._db("intake.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM redemptions").fetchone()[0], 1)

    def test_missing_schedule_rows_are_not_silent_withdrawals(self):
        with self._db("control.sqlite") as db, db:
            db.execute("DELETE FROM visits WHERE visit_id='P09-0'")
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        with self._db("intake.sqlite") as queue:
            self.assertEqual(queue.execute("SELECT count(*) FROM tickets").fetchone()[0], 140)

    def test_balanced_template_swap_cannot_relabel_a_reopened_wave(self):
        self.submit("P01-0")
        self.submit("P01-1", 310)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
        changed = self.home / "changed.csv"
        changed.write_text(TEMPLATE.read_text().replace("P01,iOS Safari", "P01,Android Chrome")
                           .replace("P13,Android Chrome", "P13,iOS Safari"))
        with patch("ops.roster.TEMPLATE", changed):
            self.assertEqual(pilot_manifest().rows[0].platform, "Android Chrome")
            with FieldStudy("trial") as field:
                self.assertEqual(field.snapshot()["slots"][0]["platform"], "iOS Safari")
                field.review("P01-1", PRIVATE)
                field.withdraw("P13")
            with patch("time.time", return_value=self.started + 172800), FieldStudy("trial") as field:
                freeze(field)
            labels = load_labels("trial")
        self.assertEqual(Counter((r["status"], r["platform"]) for r in labels
                                 if r["status"] != "expired"),
                         {("valid", "iOS Safari"): 2, ("withdrawn", "Android Chrome"): 3})

    def test_damaged_blank_schedule_cannot_change_withdrawn_counts(self):
        with FieldStudy("trial") as field:
            field.withdraw("P01")
        with self._db("control.sqlite") as db, db:
            db.execute("ALTER TABLE schedule RENAME TO original")
            db.execute("CREATE TABLE schedule AS SELECT * FROM original WHERE visit_id != 'P01-2'")
        with self.assertRaises(StudyError):
            with FieldStudy("trial"):
                pass
        with self._db("control.sqlite") as db, db:
            db.execute("INSERT INTO schedule SELECT * FROM original WHERE visit_id IN ('P01-1','P01-2')")
        with self.assertRaises(StudyError):
            with FieldStudy("trial"):
                pass

    def test_freeze_rechecks_receipt_cannot_replace_independent_review(self):
        self.submit("P09-0")
        with FieldStudy("trial") as field:
            field.sync()
            self.finish_remaining(field)
            with self._db("control.sqlite") as db, db:
                db.execute("UPDATE visits SET status='valid' WHERE visit_id='P09-0'")
            with self.assertRaises(StudyError):
                freeze(field)
        self.assertFalse((self.root / "scoring.json").exists())

    def test_unavailable_teardown_remains_independent_for_a_normal_anchor(self):
        self.submit("P01-0", freshness="unverified")
        with FieldStudy("trial") as field:
            state = field.sync()
            self.assertIn("teardown", visit(state)["required"])
            with self.assertRaises(StudyError):
                field.review("P01-0", NORMAL)
            self.assertEqual(visit(field.review("P01-0", PRIVATE))["reason"], "marker_unverified")

    def test_tag_retirement_when_the_last_pending_return_expires(self):
        self.submit("P01-0")
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            with patch("time.time", return_value=self.started + 172800):
                field.maintenance()
        with self._db("control.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(address_tag) FROM quality").fetchone()[0], 0)

    def test_ambiguous_duplicate_inventory_keys_refused_without_echo(self):
        duplicate = '{"P01": {"name":"invalid"},' + json.dumps(inventory())[1:]
        result = subprocess.run(
            [sys.executable, "-m", "ops.roster", "--wave", "external", "--create", "--encrypted-storage"],
            input=duplicate.encode(), capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(b"invalid" in result.stderr + result.stdout)

    def test_early_review_preserves_the_same_return_for_later_decision(self):
        self.submit("P01-0")
        receipt = self.submit("P01-1", 360)
        with FieldStudy("trial") as field:
            field.sync()
            with self.assertRaises(StudyError):
                field.review("P01-1", PRIVATE)
            pending = visit(field.snapshot(), 1, 1)
            self.assertEqual(pending["status"], "received")
            self.assertTrue(pending["receipt"] == receipt)
            field.review("P01-0", NORMAL)
            approved = visit(field.review("P01-1", PRIVATE), 1, 1)
            self.assertEqual(approved["status"], "valid")
            self.assertTrue(approved["receipt"] == receipt)

    def test_early_witnessed_failure_does_not_revoke_code(self):
        self.submit("P01-0")
        proof = dict(attempted_at=self.started + 360, revision="study-v1", canvas=False, address_tag="a" * 64)
        with FieldStudy("trial") as field:
            code = field.reveal("P01-1")
            with self.assertRaises(StudyError):
                field.record_failure("P01-1", PRIVATE, proof)
            self.assertTrue(field.reveal("P01-1") == code)
            field.review("P01-0", NORMAL)
            state = field.record_failure("P01-1", PRIVATE, proof)
            self.assertEqual(visit(state, 1, 1)["status"], "collection_failed")

    def test_second_return_waits_for_first_return_timestamp(self):
        self.submit("P01-0")
        self.submit("P01-2", 600, "b")
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            with self.assertRaises(StudyError):
                field.review("P01-2", PRIVATE)
            self.submit("P01-1", 360)
            field.sync()
            self.assertEqual(visit(field.review("P01-2", PRIVATE), 1, 2)["status"], "valid")
            self.assertEqual(visit(field.review("P01-1", PRIVATE), 1, 1)["status"], "valid")

    def test_restore_only_derivatives_removes_stale_copies_and_preserves_refreeze(self):
        self.submit("P01-0")
        self.submit("P02-0")
        backup = self.home / "backup"
        backup.mkdir(mode=0o700)
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            field.review("P02-0", NORMAL)
            self.finish_remaining(field)
            freeze(field)
            original = field.model_directory() / "candidate"
            original.write_text("old")
            (self.root / "models" / "candidate").write_text("old")
            shutil.copytree(self.root / "models", backup / "models")
            for name in ("scoring.json", "evaluation.json"):
                shutil.copy2(self.root / name, backup / name)
            field.withdraw("P01")
        shutil.copytree(backup, self.root, dirs_exist_ok=True)
        with FieldStudy("trial") as field:
            for name in ("scoring.json", "evaluation.json", "models"):
                self.assertFalse((self.root / name).exists())
            freeze(field)
            rebuilt = field.model_directory() / "candidate"
            rebuilt.write_text("new")
        self.assertEqual(len(load_scoring("trial")["references"]), 1)
        self.assertEqual(sum(row["status"] == "withdrawn" for row in load_labels("trial")), 3)
        # A repeated withdrawal must leave the newly frozen, compliant files in service.
        with FieldStudy("trial") as field:
            field.withdraw("P01")
        self.assertEqual(len(load_scoring("trial")["references"]), 1)
        # A later partial restore cannot revive a pre-withdrawal model.
        shutil.copytree(backup / "models", self.root / "models", dirs_exist_ok=True)
        self.assertEqual(len(load_scoring("trial")["references"]), 1)
        self.assertFalse((self.root / "models" / "candidate").exists())
        self.assertFalse(original.exists())
        self.assertEqual(rebuilt.read_text(), "new")
        shutil.copy2(backup / "scoring.json", self.root / "scoring.json")
        with self.assertRaises(StudyError):
            load_scoring("trial")
        self.assertFalse((self.root / "scoring.json").exists())
        self.assertFalse(rebuilt.exists())

    def test_damaged_restore_cannot_block_derivative_purge_or_withdrawal(self):
        for damage in ("permissions", "seal"):
            FieldStudy.create(damage, inventory(), encrypted_storage=True)
            with self.subTest(damage=damage), FieldStudy(damage) as field:
                field.withdraw("P01")
                self.finish_remaining(field)
                freeze(field)
                stale = field.root / "evaluation.json"
                stale.write_text("old")
                if damage == "permissions":
                    stale.chmod(0o644)
                else:
                    with closing(sqlite3.connect(field.root / "control.sqlite")) as db, db:
                        db.execute("UPDATE study SET seal='incomplete'")
                field.maintenance()
                self.assertFalse(stale.exists())
                self.assertFalse((field.root / "scoring.json").exists())
                self.assertEqual(field.withdraw("P02")["counts"]["withdrawn"], 6)

    def test_write_only_restored_role_cannot_block_reopening(self):
        self.submit("P01-0")
        role = self.root / "scoring.json"
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            self.finish_remaining(field)
            freeze(field)
            prior = role.read_bytes()
            field.withdraw("P01")
            freeze(field)
        role.write_bytes(prior)
        role.chmod(0o200)
        with FieldStudy("trial") as field:
            self.assertFalse(role.exists())
            self.assertFalse((self.root / "evaluation.json").exists())
            self.assertEqual(field.withdraw("P02")["counts"]["withdrawn"], 6)

    def test_failed_model_marker_write_leaves_replacement_unpublished(self):
        with FieldStudy("trial") as field:
            field.withdraw("P01")
            self.finish_remaining(field)
            freeze(field)
            before = set(self.root.iterdir())
            # Fail after the marker file is created, before its contents are written.
            with patch.object(Path, "write_text", side_effect=OSError("interrupted")):
                with self.assertRaises(StudyError):
                    field.model_directory()
            self.assertEqual(set(self.root.iterdir()), before)
        with FieldStudy("trial") as field:
            candidate = field.model_directory() / "candidate"
            candidate.write_text("new")
        with FieldStudy("trial") as field:
            self.assertEqual(candidate.read_text(), "new")
            self.assertEqual(field.withdraw("P02")["counts"]["withdrawn"], 6)
            self.assertFalse(candidate.exists())

    def test_foreign_model_tree_stays_untouched_after_withdrawal(self):
        FieldStudy.create("neighbor", inventory(), encrypted_storage=True)
        with FieldStudy("trial") as field:
            field.withdraw("P01")
            self.finish_remaining(field)
            freeze(field)
        models = self.root / "models"
        shutil.copytree(self.home / "neighbor" / "models", models)
        foreign = models / "candidate"
        foreign.write_text("preserve")
        with self.assertRaises(StudyError):
            FieldStudy("trial")
        self.assertEqual(foreign.read_text(), "preserve")

    def test_interrupted_expiry_still_allows_loss_reporting_and_withdrawal(self):
        self.submit("P01-0", evidence=False)
        with FieldStudy("trial") as field:
            with self._db("control.sqlite") as db, db:
                db.execute("""CREATE TRIGGER fail_expiry BEFORE UPDATE ON visits
                              WHEN NEW.reason='lost_intake'
                              BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with patch("time.time", return_value=self.started + 172800):
                with self.assertRaises(StudyError):
                    field.maintenance()
        with self._db("control.sqlite") as db, db:
            db.execute("DROP TRIGGER fail_expiry")
        with patch("time.time", return_value=self.started + 172800):
            with FieldStudy("trial") as field:
                state = field.snapshot()
                self.assertEqual(state["counts"]["lost"], 1)
                self.assertEqual(state["counts"]["attempted"], 1)
                self.assertEqual(state["counts"]["pending"], 0)
                self.assertEqual(field.withdraw("P01")["counts"]["withdrawn"], 3)

    def test_interrupted_revocation_never_counts_decline_as_attempt(self):
        with FieldStudy("trial") as field:
            with self._db("control.sqlite") as db, db:
                db.execute("""CREATE TRIGGER fail_mark BEFORE UPDATE ON visits
                              WHEN NEW.status='declined'
                              BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with self.assertRaises(StudyError):
                field.mark("P09-0", "declined")
        with self._db("control.sqlite") as db, db:
            db.execute("DROP TRIGGER fail_mark")
        with FieldStudy("trial") as field:
            self.assertEqual(field.snapshot()["counts"]["attempted"], 0)
            with self.assertRaises(StudyError):
                field.reveal("P09-0")
            self.assertEqual(field.withdraw("P09")["counts"]["withdrawn"], 1)

    def test_missing_queue_digest_without_intent_is_quarantined(self):
        with self._db("intake.sqlite") as queue, self._db("control.sqlite") as db, queue:
            digest = db.execute("SELECT digest FROM visits WHERE visit_id='P09-0'").fetchone()[0]
            queue.execute("DELETE FROM tickets WHERE digest=?", (digest,))
        with FieldStudy("trial") as field:
            state = field.snapshot()
            self.assertEqual(state["counts"]["lost"], 1)
            self.assertEqual(state["counts"]["attempted"], 0)
            with self.assertRaises(StudyError):
                field.reveal("P09-0")
            self.assertEqual(field.withdraw("P09")["counts"]["withdrawn"], 1)

    def test_failed_provisioning_leaves_no_partial_wave_or_guard(self):
        from ops.field import MIGRATION
        broken = self.home / "broken.sql"
        broken.write_text(MIGRATION.read_text() + """
            CREATE TRIGGER stop BEFORE INSERT ON tickets BEGIN SELECT RAISE(ABORT, 'stop'); END;
        """)
        before = set(self.home.iterdir())
        with patch("ops.field.MIGRATION", broken):
            with self.assertRaises(StudyError):
                FieldStudy.create("interrupted", inventory(), encrypted_storage=True)
        self.assertTrue(set(self.home.iterdir()) == before)
        FieldStudy.create("interrupted", inventory(), encrypted_storage=True)
        with FieldStudy("interrupted") as field:
            self.assertEqual(field.snapshot()["counts"]["pending"], 140)
        with FieldStudy("trial") as field:
            self.assertEqual(field.snapshot()["counts"]["pending"], 140)

    def test_interrupted_expiry_retires_tags_after_the_last_comparison(self):
        self.submit("P01-0")
        with FieldStudy("trial") as field:
            field.sync()
            field.review("P01-0", NORMAL)
            with self._db("control.sqlite") as db, db:
                db.execute("""CREATE TRIGGER fail_expiry BEFORE UPDATE ON visits
                              WHEN NEW.status='expired'
                              BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with patch("time.time", return_value=self.started + 172800), self.assertRaises(StudyError):
                field.maintenance()
        with self._db("control.sqlite") as db, db:
            db.execute("DROP TRIGGER fail_expiry")
        with FieldStudy("trial") as field:
            self.assertEqual(field.snapshot()["counts"]["pending"], 0)
        with self._db("control.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(address_tag) FROM quality").fetchone()[0], 0)

    def test_verified_transfer_waits_for_restore_guard_before_purge(self):
        receipt = self.submit("P01-0")
        guard = self.home / ".trial.retention.sqlite"
        with FieldStudy("trial") as field:
            with closing(sqlite3.connect(guard)) as db, db:
                db.execute("""CREATE TRIGGER fail_close BEFORE INSERT ON closed
                              WHEN NEW.visit_id='P01-0'
                              BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with self.assertRaises(StudyError):
                field.sync()
        with self._db("intake.sqlite") as queue:
            self.assertEqual(queue.execute("SELECT count(*) FROM redemptions").fetchone()[0], 1)
        with closing(sqlite3.connect(guard)) as db, db:
            db.execute("DROP TRIGGER fail_close")
        with FieldStudy("trial") as field:
            self.assertTrue(visit(field.sync())["receipt"] == receipt)
        with self._db("intake.sqlite") as queue:
            self.assertEqual(queue.execute("SELECT count(*) FROM redemptions").fetchone()[0], 0)

    def test_maintenance_applies_withdrawal_after_interruption_in_open_wave(self):
        self.submit("P01-0")
        with FieldStudy("trial") as field:
            field.sync()
            with self._db("control.sqlite") as db, db:
                db.execute("""CREATE TRIGGER fail_removal BEFORE DELETE ON inventory
                              BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with self.assertRaises(StudyError):
                field.withdraw("P01")
            with self._db("control.sqlite") as db, db:
                db.execute("DROP TRIGGER fail_removal")
            field.maintenance()
            state = field.snapshot()
            self.assertEqual(state["counts"]["withdrawn"], 3)
            self.assertIsNone(visit(state)["receipt"])

    def test_maintenance_removes_derivatives_restored_in_open_wave(self):
        (self.root / "models" / "candidate").write_text("old")
        backup = self.home / "backup"
        shutil.copytree(self.root / "models", backup)
        with FieldStudy("trial") as field:
            field.withdraw("P01")
            shutil.copytree(backup, self.root / "models")
            (self.root / "evaluation.json").write_text("old")
            field.maintenance()
            self.assertFalse((self.root / "models").exists())
            self.assertFalse((self.root / "evaluation.json").exists())
