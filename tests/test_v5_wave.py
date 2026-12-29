"""Two isolated custodians operating on synthetic, real-schema exports."""
from copy import deepcopy
import fcntl
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ops import StudyError
from ops.records import DAY
from ops.v5.protocol import ISSUE, VISIT, schedule, template
from ops.v5.wave import operate
from tests.v5_support import EPOCH, setup, build


REVIEW = {"independent_review": True}
REMOVED = dict(source_removed=True, copies_removed=True, restore_checked=True)
CLEAR = dict(custody=True, reconciled=True, clock=True)


def store(path, value):
    path.write_text(json.dumps(value))
    path.chmod(0o600)


class Wave(TestCase):
    def setUp(self):
        self.directories("challenge")

    def directories(self, name):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)/"coordinator"
        self.vault = Path(tmp.name)/"witness"
        for d in self.home, self.vault:
            d.mkdir(mode=0o700)
        self.guard = self.vault/"guard.json"
        self.statefile = self.home/"wave.json"
        self.intake = self.home/"intake.sqlite"
        self.witness = self.vault/"witness.json"
        self.enterContext(patch.dict(os.environ, FIELDBOOK_V5_HOME=str(self.home),
                                     FIELDBOOK_V5_WITNESS=str(self.vault)))
        self.state, self.final = setup(name)
        # Give tickets a disjoint namespace from fabricated evidence tokens.
        for ticket in self.state["issues"].values():
            ticket["digest"] = "d"+ticket["digest"][1:]
        self.state["collector"] = self.final["collector"] = (
            "7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f"
            if name == "challenge" else
            "46a606ccfaf33b157593e2c6a50dce836c4b94affeae4084579fb5b0bafb7a4b")
        self.registration = {k: self.state[k] for k in template(name, "register")}
        self.start, self.queries = {"issues": {}}, {"issues": {}}
        for p in schedule(name):
            v = p["visit"]
            target = self.start if p["case"] == "anchor" else self.queries
            target["issues"][v] = {k: self.state["issues"][v][k] for k in ISSUE}
        self.first = dict(self.final, visits={k: self.final["visits"][k] for k in self.start["issues"]})

    def request(self, action, packet, when=None):
        current = json.loads(self.guard.read_text()) if self.guard.exists() else {}
        envelope = dict(wave=current.get("wave"), generation=current.get("generation", 0),
                        seal=current.get("seal"), preflight=current.get("preflight"),
                        action=action, packet=packet)
        if action in ("preflight", "close"):
            capture = (100 if action == "preflight" else 800) if when is None else when
            raw = self.intake.read_bytes() if self.intake.is_file() else b""
            envelope["snapshot"] = dict(sha256=hashlib.sha256(raw).hexdigest(), captured_at=EPOCH+capture)
        store(self.witness, envelope)

    def run_op(self, action, body, at=0, witnessed=True):
        if witnessed and action not in ("retire", "withdraw", "pause", "status"):
            self.request(action, body, at)
        with patch("ops.v5.wave.time.time", return_value=EPOCH+at):
            return operate(action, body)

    def enroll(self):
        self.run_op("register", self.registration)
        self.run_op("issue", self.start, 1)
        build(self.intake, self.state, self.final, starts=True)

    def ready(self):
        self.enroll()
        answer = self.run_op("preflight", self.first, 100)
        self.assertTrue(answer["enrollment"]["can_continue"])
        self.assertFalse(self.intake.exists())
        self.run_op("issue", self.queries, 102)
        build(self.intake, self.state, self.final)

    def test_both_plans_end_to_end(self):
        for study in ("challenge", "pilot"):
            with self.subTest(study=study):
                self.directories(study)
                self.ready()
                closed = self.run_op("close", self.final, 800)
                self.assertEqual(closed["phase"], "closed")
                self.assertNotIn("cases", closed)
                self.assertFalse(self.intake.exists())
                result = self.run_op("verify", REVIEW, 810)
                self.assertEqual(result["decision"]["qualification"], "blocked")
                self.assertEqual(result["decision"]["stage"], "review_only")
                self.assertEqual(result["cases"]["U"]["false_links"], 0)
                for case in ("N-S", "N-C", "P-S", "P-C"):
                    self.assertEqual(result["cases"][case]["correct"], 4 if study == "challenge" else 20)
                for value in ("receipt", "device", "profile", "digest", "address_tag",
                              self.state["collector"], self.state["key_scope"]):
                    self.assertNotIn(value, json.dumps(result))
                self.assertFalse(self.witness.exists())
                self.assertEqual(self.guard.stat().st_mode & 0o777, 0o600)
                self.assertEqual(self.statefile.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(StudyError):
                    self.run_op("verify", REVIEW, 820)

    def test_prerequisites_and_alias_conflicts(self):
        with self.assertRaises(StudyError):
            self.run_op("register", dict(self.registration, collector="0"*64))
        for field in ("disjoint", "independent", "encrypted"):
            with self.assertRaises(StudyError):
                self.run_op("register", dict(self.registration, **{field: 1}))
        for field, value in (("device", "1"*64), ("household", "person"), ("matched", False),
                             ("permission", None), ("profile", "0"*15+"1"),
                             ("device", "0"*15+"2"), ("extra", True)):
            reg = deepcopy(self.registration)
            reg["inventory"]["T1A"][field] = value
            with self.assertRaises(StudyError):
                self.run_op("register", reg)
        self.run_op("register", self.registration)
        for action, body in (("issue", self.queries), ("close", self.final), ("verify", REVIEW),
                             ("register", self.registration), ("issue", {"issues": {}})):
            with self.assertRaises(StudyError):
                self.run_op(action, body, 2)

    def test_independent_receipt_required(self):
        with self.assertRaises(StudyError):
            self.run_op("register", self.registration, witnessed=False)
        self.request("register", self.registration)
        changed = deepcopy(self.registration)
        changed["inventory"]["T1C"]["device"] = "a"*16
        with self.assertRaises(StudyError):
            self.run_op("register", changed, witnessed=False)
        self.run_op("register", self.registration)
        self.request("issue", self.start)
        saved = self.witness.read_bytes()
        self.run_op("issue", self.start, 1)
        self.witness.write_bytes(saved)
        self.witness.chmod(0o600)
        with self.assertRaises(StudyError):
            self.run_op("issue", self.start, 2, witnessed=False)
        build(self.intake, self.state, self.final, starts=True)
        self.run_op("preflight", self.first, 100)
        for field, value in (("preflight", None), ("generation", 0), ("wave", "a"*32),
                             ("seal", "a"*64), ("action", "preflight")):
            self.request("issue", self.queries)
            store(self.witness, dict(json.loads(self.witness.read_text()), **{field: value}))
            with self.assertRaises(StudyError):
                self.run_op("issue", self.queries, 102, witnessed=False)
        self.guard.unlink()
        with self.assertRaises(StudyError):
            self.run_op("issue", self.queries, 102)

    def test_reassignment_refused(self):
        self.enroll()
        for body, when in ((self.start, 2), (self.queries, 98)):
            with self.assertRaises(StudyError):
                self.run_op("issue", body, when)
        self.run_op("preflight", self.first, 100)
        with self.assertRaises(StudyError):
            self.run_op("preflight", self.first, 101)
        for when in (98, 100, 900):
            with self.assertRaises(StudyError):
                self.run_op("issue", self.queries, when)
        for first, second in (("T1A-1", "T3A-1"), ("T1C-0", "T2C-0")):
            for field in ("device", "profile", "digest"):
                changes = deepcopy(self.queries)
                parts = changes["issues"]
                parts[first][field], parts[second][field] = parts[second][field], parts[first][field]
                self.request("issue", self.queries)
                with self.assertRaises(StudyError):
                    self.run_op("issue", changes, 102, witnessed=field != "digest")
        self.run_op("issue", self.queries, 102)
        build(self.intake, self.state, self.final)
        for first, second in (("T1A-0", "T1B-0"), ("T1C-0", "T2C-0"), ("T1A-1", "T3A-1")):
            for field in ("receipt", "device", "profile"):
                packet = deepcopy(self.final)
                parts = packet["visits"]
                parts[first][field], parts[second][field] = parts[second][field], parts[first][field]
                with self.assertRaises(StudyError):
                    self.run_op("close", packet, 800)
        for sql in ("UPDATE quality SET received_at=received_at+1",
                    "UPDATE quality SET operator_tag=printf('%064x',8)",
                    "UPDATE evidence SET observation=(SELECT observation FROM evidence ORDER BY receipt LIMIT 1)"):
            build(self.intake, self.state, self.final, alter=lambda db: db.execute(sql))
            with self.assertRaises(StudyError):
                self.run_op("close", self.final, 801)
        build(self.intake, self.state, self.final)
        final = deepcopy(self.final)
        final["visits"]["T1A-0"]["closed"] = True
        with self.assertRaises(StudyError):
            self.run_op("close", final, 801)
        self.assertEqual(self.run_op("close", dict(reversed(self.final.items())), 801)["phase"], "closed")

    def test_provisioning_and_unreleased_queries(self):
        self.directories("pilot")
        self.registration["provisioned"] = {
            k: {f: v[f] for f in ("digest", "valid_from", "valid_until")}
            for k, v in self.state["issues"].items()}
        self.run_op("register", self.registration)
        invalid = deepcopy(self.start)
        invalid["issues"]["P01-0"]["digest"] = "a"*64
        with self.assertRaises(StudyError):
            self.run_op("issue", invalid, 1)
        self.run_op("issue", self.start, 1)
        build(self.intake, self.state, self.final)
        with self.assertRaises(StudyError):
            self.run_op("preflight", self.first, 799)

        def provision(db):
            for v in self.queries["issues"].values():
                db.execute("INSERT INTO tickets VALUES(?,?,?)", (v["digest"], v["valid_from"], v["valid_until"]))
        build(self.intake, self.state, self.final, starts=True, alter=provision)
        self.run_op("preflight", self.first, 100)
        self.run_op("issue", self.queries, 102)
        build(self.intake, self.state, self.final)
        self.run_op("close", self.final, 800)
        self.assertIn("cases", self.run_op("verify", REVIEW, 41*DAY))

    def test_retire_and_withdraw_survive_restore(self):
        self.ready()
        self.run_op("close", self.final, 800)
        self.run_op("verify", REVIEW, 810)
        previous = self.statefile.read_bytes()
        old_guard = json.loads(self.guard.read_bytes())
        self.request("verify", REVIEW)
        build(self.intake, self.state, self.final)
        result = self.run_op("withdraw", {"slot": "T1C"}, 815)
        self.assertTrue(result["pending"])
        self.assertFalse(self.intake.exists() or self.witness.exists())
        words = self.statefile.read_text()+self.guard.read_text()
        for key in ("profile", "household"):
            self.assertNotIn('"'+self.state["inventory"]["T1C"][key]+'"', words)
        for value in (self.state["issues"]["T1C-0"]["digest"], old_guard["seal"],
                      self.final["visits"]["T1C-0"]["receipt"]):
            self.assertNotIn('"'+value+'"', words)
        for action, body in (("verify", REVIEW), ("resume", CLEAR),
                             ("confirm", dict(REMOVED, copies_removed=False))):
            with self.assertRaises(StudyError):
                self.run_op(action, body, 821)
        self.run_op("confirm", REMOVED, 822)
        self.run_op("resume", CLEAR, 823)
        report = self.run_op("verify", REVIEW, 824)
        self.assertEqual(report["cases"]["U"]["eligible"], 3)
        self.assertEqual(report["decision"]["stage"], "incomplete")
        self.statefile.write_bytes(previous)
        with self.assertRaises(StudyError):
            self.run_op("status", {}, 825)
        self.assertTrue(self.run_op("retire", {}, 830)["pending"])
        self.assertFalse(self.statefile.exists() or self.witness.exists())
        self.assertNotIn("seal", json.loads(self.guard.read_text()))
        self.assertFalse(self.run_op("confirm", REMOVED, 840)["pending"])
        self.statefile.write_bytes(previous)
        self.statefile.chmod(0o600)
        with self.assertRaises(StudyError):
            self.run_op("verify", REVIEW, 850)
        self.run_op("retire", {}, 860)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_withdraw_with_broken_input_and_interrupted_cleanup(self):
        self.ready()
        self.statefile.write_bytes(b"{")
        self.witness.write_bytes(b"broken")
        self.witness.chmod(0o600)
        self.run_op("withdraw", {"slot": "T2B"}, 500)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(list(self.vault.iterdir()), [self.guard])
        self.assertEqual(json.loads(self.guard.read_text())["phase"], "retired")

        self.directories("challenge")
        self.ready()
        with patch("ops.v5.storage.remove", side_effect=OSError("simulated power loss")):
            with self.assertRaises(StudyError):
                self.run_op("withdraw", {"slot": "T1C"}, 500)
        self.assertEqual(json.loads(self.guard.read_text())["phase"], "deleting")
        with self.assertRaises(StudyError):
            self.run_op("close", self.final, 800)
        self.assertFalse(self.statefile.exists() or self.intake.exists() or self.witness.exists())
        self.assertTrue(self.run_op("status", {}, 830)["pending"])

    def test_enrolled_withdrawal_ends_wave(self):
        self.ready()
        self.run_op("withdraw", {"slot": "T1A"}, 100)
        current = self.statefile.read_text()
        self.assertNotIn("T1A", json.loads(current)["inventory"])
        for n in range(3):
            self.assertNotIn(self.state["issues"][f"T1A-{n}"]["digest"], current)
        self.run_op("confirm", REMOVED, 805)
        for action, body in (("close", self.final), ("resume", CLEAR), ("verify", REVIEW)):
            with self.assertRaises(StudyError):
                self.run_op(action, body, 810)

    def test_timeouts_and_early_erasure(self):
        self.registration["expires"] = EPOCH+200
        self.run_op("register", self.registration)
        with self.assertRaises(StudyError):
            self.run_op("issue", self.start, 1)
        with self.assertRaises(StudyError):
            self.run_op("issue", self.start, 200)
        self.assertFalse(self.statefile.exists())
        for study, days in (("challenge", 2), ("pilot", 45)):
            self.directories(study)
            self.ready()
            self.run_op("close", self.final, 800)
            with self.assertRaises(StudyError):
                self.run_op("verify", REVIEW, days*DAY)
            self.assertFalse(self.statefile.exists())
            self.assertTrue(self.run_op("status", {}, days*DAY+2)["pending"])
        self.directories("pilot")
        self.ready()
        self.run_op("close", self.final, 800)
        with self.assertRaises(StudyError):
            self.run_op("verify", REVIEW, 42*DAY)

    def test_stale_locks_privacy_and_partial_publication(self):
        self.home.chmod(0o750)
        with self.assertRaises(StudyError):
            self.run_op("register", self.registration)
        self.home.chmod(0o700)
        with patch.dict(os.environ, FIELDBOOK_V5_WITNESS=str(self.home)):
            with self.assertRaises(StudyError):
                self.run_op("register", self.registration, witnessed=False)
        fd = os.open(self.home, os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            with self.assertRaises(StudyError):
                self.run_op("register", self.registration)
        finally:
            os.close(fd)
        self.witness.chmod(0o644)
        with self.assertRaises(StudyError):
            self.run_op("register", self.registration, witnessed=False)
        self.run_op("register", self.registration)
        old_state = self.statefile.read_bytes()
        self.run_op("issue", self.start, 1)
        self.statefile.write_bytes(old_state)
        with self.assertRaises(StudyError):
            self.run_op("status", {}, 2)
        self.directories("challenge")
        self.run_op("register", self.registration)
        (self.home/"wave.next").touch(mode=0o600)
        with self.assertRaises(StudyError):
            self.run_op("issue", self.start, 1)
        self.run_op("retire", {}, 2)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_pause_and_futility_block_releases(self):
        self.enroll()
        self.run_op("pause", {"reason": "delivery"}, 10)
        with self.assertRaises(StudyError):
            self.run_op("preflight", self.first, 100)
        with self.assertRaises(StudyError):
            self.run_op("resume", dict(CLEAR, clock=1), 40)
        with self.assertRaises(StudyError):
            self.run_op("resume", CLEAR, 45)
        self.intake.unlink()  # A new scoped copy is required after a pause.
        self.run_op("resume", CLEAR, 50)
        build(self.intake, self.state, self.final, starts=True,
              alter=lambda db: db.execute("UPDATE evidence SET observation=(SELECT observation FROM evidence LIMIT 1)"))
        result = self.run_op("preflight", self.first, 100)
        self.assertFalse(result["enrollment"]["can_continue"])
        self.assertEqual(result["enrollment"]["all"]["equal_pairs"], 28)
        for action, body in (("issue", self.queries), ("preflight", self.first), ("resume", CLEAR)):
            with self.assertRaises(StudyError):
                self.run_op(action, body, 102)
    def test_withdrawal_has_priority_over_clock_and_damaged_guard(self):
        self.ready()
        with patch("ops.v5.wave.time.time", side_effect=OSError("clock unavailable")):
            self.assertTrue(operate("withdraw", {"slot": "T3A"})["pending"])
        self.assertFalse(self.statefile.exists())
        self.directories("challenge")
        self.ready()
        self.guard.chmod(0o644)
        self.assertTrue(self.run_op("retire", {})["pending"])
        self.assertFalse(self.statefile.exists())
        self.assertEqual(self.guard.stat().st_mode & 0o777, 0o600)

    def test_no_new_releases_after_the_window(self):
        self.enroll()
        self.run_op("preflight", self.first, 100)
        late = deepcopy(self.queries)
        for ticket in late["issues"].values():
            ticket.update(valid_from=EPOCH+1900, valid_until=EPOCH+2600)
        with self.assertRaises(StudyError):
            self.run_op("issue", late, 1901)

    def test_recovery_even_when_the_next_request_is_registration(self):
        self.ready()
        with patch("ops.v5.storage.remove", side_effect=OSError("interrupted delete")):
            with self.assertRaises(StudyError):
                self.run_op("retire", {})
        with self.assertRaises(StudyError):
            self.run_op("register", self.registration, 400)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(json.loads(self.guard.read_text())["phase"], "retired")

    def test_no_scope_read_without_independent_check(self):
        self.enroll()
        with patch("ops.v5.wave.snapshot") as reader, self.assertRaises(StudyError):
            self.run_op("preflight", dict(self.first, scoped=False), 100)
        reader.assert_not_called()
        self.run_op("pause", {"reason": "custody_broken"}, 104)
        with self.assertRaises(StudyError):
            self.run_op("resume", CLEAR, 110)
    def test_lab_consent_cannot_be_extended_by_a_larger_roster(self):
        self.directories("pilot")
        self.registration["collector"] = "7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f"
        self.run_op("register", self.registration)
        self.assertEqual(json.loads(self.statefile.read_text())["expires"], EPOCH+2*DAY)
        long_ticket = deepcopy(self.start)
        for row in long_ticket["issues"].values():
            row.update(valid_until=EPOCH+DAY)
        with self.assertRaises(StudyError):
            self.run_op("issue", long_ticket, 1)

    def test_restored_intake_blocks_confirmation_and_repeat_withdrawal_erases_it(self):
        self.ready()
        self.run_op("close", self.final, 800)
        self.run_op("withdraw", {"slot": "T1C"}, 815)
        build(self.intake, self.state, self.final)
        with self.assertRaises(StudyError):
            self.run_op("confirm", REMOVED, 816)
        self.assertTrue(self.run_op("withdraw", {"slot": "T1C"}, 817)["pending"])
        self.assertFalse(self.intake.exists() or self.witness.exists())
        self.run_op("confirm", REMOVED, 818)
        self.run_op("resume", CLEAR, 819)
        build(self.intake, self.state, self.final)
        with self.assertRaises(StudyError):
            self.run_op("verify", REVIEW, 820)
        self.assertTrue(self.run_op("withdraw", {"slot": "T1C"}, 821)["pending"])
        self.assertFalse(self.intake.exists())
        self.run_op("confirm", REMOVED, 822)
        self.run_op("resume", CLEAR, 823)
        readout = self.run_op("verify", REVIEW, 824)
        self.assertEqual(readout["cases"]["U"]["eligible"], 3)
        self.assertFalse(readout["review_next_stage"])

    def test_unsafe_entry_cannot_prevent_other_removals_or_revive_a_wave(self):
        for broken in ("guard", "witness", "intake"):
            with self.subTest(broken=broken):
                self.directories("challenge")
                self.ready()
                self.run_op("close", self.final, 800)
                old_guard = self.guard.read_bytes()
                old_state = self.statefile.read_bytes()
                build(self.intake, self.state, self.final)
                outside = self.home.parent/"unmanaged"
                outside.write_bytes(b"outside reserved directories")
                damaged = getattr(self, broken)
                damaged.unlink(missing_ok=True)
                damaged.symlink_to(outside)
                with self.assertRaises(StudyError):
                    self.run_op("withdraw", {"slot": "T1C"}, 802)
                self.assertEqual(outside.read_bytes(), b"outside reserved directories")
                self.assertFalse(self.statefile.exists())
                if broken != "intake":
                    self.assertFalse(self.intake.exists())
                damaged.unlink(missing_ok=True)
                for target, raw in ((self.guard, old_guard), (self.statefile, old_state)):
                    target.write_bytes(raw)
                    target.chmod(0o600)
                with self.assertRaises(StudyError):
                    self.run_op("verify", REVIEW, 810)
                self.assertFalse(self.statefile.exists())
                self.assertEqual(self.run_op("status", {}, 811)["phase"], "retired")

    def test_provisioned_rehearsal_is_never_witnessed_evidence(self):
        self.directories("pilot")
        self.ready()
        self.run_op("close", self.final, 800)
        output = self.run_op("verify", REVIEW, 900)
        self.assertEqual(output["source"], "synthetic")
        self.assertFalse(output["review_next_stage"])
        self.assertEqual(output["decision"]["qualification"], "blocked")

    def test_witness_binds_export_even_if_aggregate_and_receipts_are_unchanged(self):
        def transpose(db):
            receipts = [self.final["visits"][v]["receipt"] for v in ("T1A-1", "T3A-1")]
            values = [db.execute("SELECT observation FROM evidence WHERE receipt=?", (r,)).fetchone()[0]
                      for r in receipts]
            db.executemany("UPDATE evidence SET observation=? WHERE receipt=?", zip(values[::-1], receipts))

        for action, change in (
            ("close", transpose),
            ("close", lambda db: db.execute("UPDATE quality SET received_at=received_at+15 "
                                            f"WHERE received_at>{EPOCH+100}")),
            ("preflight", lambda db: db.execute("UPDATE quality SET received_at=received_at+1")),
        ):
            with self.subTest(action=action, change=change):
                self.directories("challenge")
                initial = action == "preflight"
                self.enroll() if initial else self.ready()
                form, when = (self.first, 100) if initial else (self.final, 800)
                self.request(action, form)
                build(self.intake, self.state, self.final, starts=initial, alter=change)
                with self.assertRaises(StudyError):
                    self.run_op(action, form, when, witnessed=False)

    def test_waiting_cannot_turn_an_old_export_into_proof_of_absence(self):
        self.ready()

        def before_redemption(db):
            digest = self.state["issues"]["T1C-0"]["digest"]
            db.execute("PRAGMA foreign_keys=ON")
            receipt = self.final["visits"]["T1C-0"]["receipt"]
            for name in ("evidence", "quality", "consents", "redemptions"):
                db.execute(f"DELETE FROM {name} WHERE receipt=?", (receipt,))
            self.assertEqual(db.execute("SELECT count(*) FROM tickets WHERE digest=?", (digest,)).fetchone()[0], 1)

        build(self.intake, self.state, self.final, alter=before_redemption)
        self.final["visits"]["T1C-0"] = dict(dict.fromkeys(VISIT), outcome="expired")
        self.request("close", self.final)
        for at in (800, 910):
            with self.subTest(at=at), self.assertRaises(StudyError):
                self.run_op("close", self.final, at, witnessed=False)
        self.run_op("close", self.final, 911)
        report = self.run_op("verify", REVIEW, 912)
        self.assertEqual(report["cases"]["U"]["eligible"], 3)
        self.assertFalse(report["review_next_stage"])

    def test_unverified_starts_use_the_planned_denominator(self):
        from contextlib import closing
        import sqlite3
        from ops.v5.intake import MIGRATION
        self.run_op("register", self.registration)
        with closing(sqlite3.connect(self.intake)) as db:
            db.executescript(MIGRATION.read_text())
        self.intake.chmod(0o600)
        packet = dict(self.first, visits={k: dict(dict.fromkeys(VISIT), outcome="no_show")
                                         for k in self.first["visits"]})
        output = self.run_op("preflight", packet, 100)
        gallery = output["enrollment"]["all"]
        self.assertEqual(output["phase"], "stopped")
        self.assertEqual(output["dispositions"], {"no_show": 8})
        self.assertEqual((gallery["planned"], gallery["verified"], gallery["incomplete"]), (8, 0, 8))
        self.assertEqual(gallery["incomplete_rate"], 1.0)
        self.assertIsNone(gallery["ceiling"])
    def test_export_cutoff_precedes_any_receipt_or_follows_the_clock(self):
        self.ready()
        for at in (0, 779, 801):
            self.request("close", self.final, at)
            with self.subTest(at=at), self.assertRaises(StudyError):
                self.run_op("close", self.final, 800, witnessed=False)
        self.request("close", self.final)
        body = json.loads(self.witness.read_bytes())
        del body["snapshot"]
        store(self.witness, body)
        with self.assertRaises(StudyError):
            self.run_op("close", self.final, 800, witnessed=False)
        self.request("close", self.final, 780)
        self.run_op("close", self.final, 800, witnessed=False)
