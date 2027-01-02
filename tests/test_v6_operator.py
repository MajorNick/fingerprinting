"""Disposable local operator lifecycle. Never contact a provider or retain credentials."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch



class Walkthrough(unittest.TestCase):
    def test_crash_after_durable_import_reopens_for_cleanup(self):
        result = subprocess.run([sys.executable, "-m", "ops.v6", "walkthrough"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["source"], "synthetic")
        self.assertEqual(output["recovered_after_import"], True)
        self.assertEqual(output["zero"], [0, 0, 0, 0, 0])
        self.assertEqual(output["retired"], True)
        self.assertEqual(output["positions"], 48)
        self.assertFalse(output["serving_enabled"])
        self.assertNotRegex(result.stdout, r"[0-9a-f]{32}")

    def test_cli_never_repeats_invalid_private_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            for args in (["prepare"], ["issue", "private-canary"]):
                result = subprocess.run([sys.executable, "-m", "ops.v6", *args],
                    input='{"secret":"private-canary","secret":"second"}', text=True, capture_output=True,
                    env=dict(os.environ,FIELDBOOK_V6_HOME=tmp))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("private-canary", result.stdout+result.stderr)
                self.assertNotIn("Traceback", result.stderr)


class Operator(unittest.TestCase):
    def setUp(self):
        from ops.v6.demo import Demo
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.demo = Demo(self.home)
        self.addCleanup(self.demo.close)
        self.run_op = self.demo.op
        self.sql = self.demo.sql
        self.db = self.demo.db
        self.demo.prepare()

    def read(self):
        return json.loads((self.home/"ledger.json").read_text())

    def assertBlocked(self, func, *args, **kwargs):
        with self.assertRaises((ValueError, OSError)):
            func(*args, **kwargs)

    def other_intake(self):
        other = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(other.close)
        other.execute("PRAGMA foreign_keys=ON")
        migration = Path(__file__).resolve().parents[1]/"worker/v6/migrations/0001.sql"
        other.executescript(migration.read_text())
        other.create_function("unixepoch", 0, lambda: self.demo.now)
        return other

    def elsewhere(self, connection, kind):
        self.run_op("sql", kind=kind)
        result = connection.execute((self.home/"operation.sql").read_text())
        if kind == "audit":
            return json.loads(result.fetchone()[0])

    def test_wrong_empty_database_cannot_clear_a_booking_or_retire_the_wave(self):
        other = self.other_intake()
        self.demo.booking()
        self.elsewhere(other, "cleanup")
        foreign = self.elsewhere(other, "audit")
        self.assertEqual(foreign["counts"], [0]*5)
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=foreign)
        self.assertEqual(self.run_op("status")["phase"], "cleanup")
        self.assertBlocked(self.demo.begin)
        self.assertEqual(self.demo.snapshot()["counts"], [3]*5)
        self.demo.cleanup()
        self.assertEqual(self.run_op("status")["next"], "B05-S")
        self.run_op("retire")
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=self.elsewhere(other, "audit"))
        self.demo.cleanup()
        self.assertTrue(self.run_op("status")["retired"])

    def test_first_intake_check_requires_an_empty_source_and_never_rebinds(self):
        from ops.v6.demo import Demo
        from contextlib import closing
        with tempfile.TemporaryDirectory() as root, closing(Demo(Path(root))) as demo:
            demo.prepare(verify=False)
            self.assertTrue(demo.op("status")["blocked"])
            self.assertBlocked(demo.begin)
            self.demo.begin()
            self.demo.issue()
            self.db.backup(demo.db)
            self.assertBlocked(demo.op, "verify-intake", snapshot=demo.snapshot())
            self.other_intake().backup(demo.db)
            empty = demo.snapshot()
            for bad in (None, "", "bad", True):
                self.assertBlocked(demo.op, "verify-intake", snapshot=dict(empty, installation=bad))
            demo.op("verify-intake", snapshot=empty)
            self.assertBlocked(demo.op, "verify-intake", snapshot=demo.snapshot())
            demo.begin()
            demo.issue()

    def test_aborted_preparation_never_requires_a_database_cleanup(self):
        from ops.v6.demo import Demo
        from contextlib import closing
        with tempfile.TemporaryDirectory() as root, closing(Demo(Path(root))) as demo:
            demo.prepare(verify=False)
            self.assertBlocked(demo.sql, "cleanup")
            self.assertTrue(demo.op("retire")["retired"])
            self.assertFalse((Path(root)/"ledger.json").exists())

    def test_wrong_intake_cannot_issue_revoke_or_delete_even_matching_tickets(self):
        other = self.other_intake()
        self.demo.begin()
        self.run_op("issue")
        self.elsewhere(other, "issue")
        self.assertEqual(other.execute("SELECT count(*) FROM tickets").fetchone()[0], 0)
        self.sql("issue")
        original = self.db.execute("SELECT * FROM tickets").fetchone()
        other.execute("INSERT INTO tickets VALUES(?,?,?,?,?,?,?,?,?,?)", original)
        self.assertBlocked(self.run_op, "verify-issue", snapshot=self.elsewhere(other, "audit"))
        self.run_op("verify-issue", snapshot=self.demo.snapshot())
        self.elsewhere(other, "revoke")
        self.assertTrue(other.execute("SELECT * FROM tickets").fetchone() == original)
        self.run_op("retire")
        self.elsewhere(other, "cleanup")
        self.assertTrue(other.execute("SELECT * FROM tickets").fetchone() == original)
        self.demo.cleanup()

    def test_pre_revoke_proof_cannot_enable_a_revoked_issue(self):
        self.demo.begin()
        self.run_op("issue")
        self.sql("issue")
        stale = self.demo.snapshot()
        self.sql("revoke")
        self.assertBlocked(self.run_op, "verify-issue", snapshot=stale)
        self.assertBlocked(self.sql, "issue")
        self.assertBlocked(self.run_op, "reveal")
        self.sql("revoke")
        self.run_op("reconcile", status="cancelled", snapshot=self.demo.snapshot())
        self.assertEqual(self.run_op("status")["next"], "B01-R")

    def test_revocation_hides_code_immediately_but_preserves_a_winning_receipt(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.run_op("sql", kind="revoke")
        self.assertTrue(self.run_op("status")["blocked"])
        self.assertIsNone(self.read()["code"])
        self.assertBlocked(self.run_op, "reveal")
        self.sql("revoke")
        self.demo.accept()
        self.assertEqual(self.run_op("status")["next"], "B01-R")

    def test_old_console_statements_cannot_resurrect_a_cleared_ticket(self):
        self.demo.begin()
        self.run_op("issue")
        self.sql("issue")
        stale = (self.home/"operation.sql").read_text()
        self.db.execute(stale)
        self.run_op("verify-issue", snapshot=self.demo.snapshot())
        self.demo.submit()
        self.demo.accept()
        for _ in range(2):
            self.demo.issue()
            self.demo.submit()
            self.demo.accept()
        self.demo.import_booking()
        self.demo.cleanup()
        self.db.execute(stale)
        self.assertEqual(self.db.execute("SELECT count(*) FROM tickets").fetchone()[0], 0)
        self.demo.begin()
        self.demo.issue()

    def test_old_empty_copy_of_same_intake_cannot_stand_in_for_import_cleanup(self):
        clone = self.other_intake()
        self.db.backup(clone)
        self.demo.booking()
        self.elsewhere(clone, "cleanup")
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=self.elsewhere(clone, "audit"))
        self.assertEqual(self.demo.snapshot()["counts"], [3]*5)
        self.demo.cleanup()

    def test_mismatched_displayed_receipt_cannot_be_relabelled_as_lost(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        wrong = "0"*32 if self.demo.receipt != "0"*32 else "1"*32
        self.assertBlocked(self.demo.accept, receipt=wrong)
        self.assertTrue(self.run_op("status")["blocked"])
        self.run_op("uncertain")
        self.assertBlocked(self.demo.accept, delivery="lost")
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "reveal")
        self.demo.accept()
        self.assertEqual(self.run_op("status")["next"], "B01-R")
        self.assertNotRegex(json.dumps(self.run_op("status")), r"[a-f0-9]{32}")

    def checkpoint_pair(self):
        for _ in range(2):
            self.demo.booking()
            self.demo.cleanup()
        return self.run_op("status")

    def assertAvailability(self, status, bookings, core, enhanced, maximum, possible, finalized=6):
        self.assertEqual(status["availability"], "ready")
        self.assertEqual(status["checkpoint_bookings"], bookings)
        self.assertEqual(status["finalized_positions"], finalized)
        self.assertEqual(status["strict_core_comparable"], core)
        self.assertEqual(status["strict_enhanced_comparable"], enhanced)
        self.assertEqual(status["max_possible_enhanced"], maximum)
        self.assertIs(status["primary_still_possible"], possible)
        self.assertEqual(status["planned"], 48)
        self.assertEqual(status["qualification"], "blocked")
        self.assertIs(status["serving_enabled"], False)

    def assertPending(self, status):
        self.assertEqual(status["availability"], "pending")
        for field in ("checkpoint_bookings", "finalized_positions", "strict_core_comparable",
                      "strict_enhanced_comparable", "max_possible_enhanced", "primary_still_possible"):
            self.assertIsNone(status[field])
        self.assertFalse(status["checkpoint_due"])

    def test_checkpoint_blocked_majors_require_explicit_diagnostics_only(self):
        from ops.v6.console import form
        for row in self.demo.rows.values():
            row["observation"]["fields"]["androidMajor"] = dict(status="blocked")
        status = self.checkpoint_pair()
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.assertAvailability(status, 2, 6, 0, 42, False)
        self.assertIn("diagnostics", " ".join(status["recovery"]))
        self.assertBlocked(self.run_op, "checkpoint", diagnostics_only=True)
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=1)
        self.assertBlocked(self.demo.begin)
        replies = iter(["yes", "no"])
        packet = form(self.home, "checkpoint", lambda label: next(replies))
        self.assertBlocked(self.run_op, "checkpoint", **packet)
        self.assertFalse(self.run_op("status")["diagnostics_only"])
        packet = form(self.home, "checkpoint", lambda label: "yes")
        self.assertEqual(packet, dict(verified=True, diagnostics_only=True))
        self.run_op("checkpoint", **packet)
        self.assertTrue(self.run_op("status")["diagnostics_only"])
        self.demo.booking()
        self.demo.cleanup()
        self.assertFalse(self.run_op("status")["checkpoint_due"])
        self.assertFalse((self.home/"analysis.json").exists())

    def test_checkpoint_single_decline_preserves_core_coverage(self):
        from ops.v6.ledger import _status
        row = self.demo.rows["B05-P"]
        row["consent"]["androidMajor"] = False
        row["observation"]["fields"]["androidMajor"] = dict(status="skipped")
        status = self.checkpoint_pair()
        self.assertAvailability(status, 2, 6, 5, 47, False)
        state = self.read()
        row = state["records"]["B05-P"]
        row["consent"]["androidMajor"] = True
        row["observation"]["fields"]["androidMajor"] = dict(status="blocked")
        self.assertEqual(_status(state, self.demo.now), status)
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.run_op("checkpoint", verified=True, diagnostics_only=True)
        self.assertEqual(self.run_op("status")["next"], "B02-S")

    def test_checkpoint_limited_private_visit_is_operational_only(self):
        self.demo.rows["B05-P"]["quality"]["storage"]["cache"] = "unavailable"
        self.assertAvailability(self.checkpoint_pair(), 2, 5, 5, 47, False)

    def test_checkpoint_missing_reload_keeps_partial_return(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.begin()
        for step in "SRP":
            if step == "R":
                self.run_op("skip", status="not_attempted")
            else:
                self.demo.issue()
                self.demo.submit()
                self.demo.accept()
        self.demo.import_booking()
        self.demo.cleanup()
        self.assertAvailability(self.run_op("status"), 1, 5, 5, 47, False)

    def test_two_cleared_starts_without_returns_cannot_open_booking_three(self):
        for _ in range(2):
            self.demo.begin()
            self.demo.issue()
            self.demo.submit()
            self.demo.accept()
            self.run_op("skip", status="not_attempted")
            self.demo.now += 601
            self.assertBlocked(self.run_op, "skip", status="missed_window")
            self.run_op("check-window", snapshot=self.demo.snapshot())
            self.run_op("skip", status="missed_window")
            self.demo.import_booking()
            self.demo.cleanup()

        status = self.run_op("status")
        self.assertEqual(status["outstanding"], 0)
        self.assertAvailability(status, 0, 2, 2, 44, False)
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        self.assertBlocked(self.demo.begin)

    def test_checkpoint_late_return_and_reversed_or_tied_clocks(self):
        from ops.v6.ledger import _status
        self.checkpoint_pair()
        for position, reference, delta, bookings, comparable in (
            ("B05-P", "B05-S", 601, 1, 5),
            ("B05-P", "B05-R", 0, 1, 5),
            ("B05-R", "B05-S", -1, 1, 4),
            ("B05-S", "B01-P", 0, 2, 6),
            ("B05-S", "B01-P", -1, 2, 6),
        ):
            with self.subTest(position=position, delta=delta):
                state = self.read()
                rows = state["records"]
                rows[position]["at"] = rows[reference]["at"] + delta
                status = _status(state, self.demo.now)
                self.assertAvailability(status, bookings, comparable, comparable, 42+comparable, False)

    def test_checkpoint_is_blind_to_values_and_class_frequencies(self):
        from ops.v6.ledger import _status
        from secrets import token_hex
        with patch("study.v6.evaluate.seal", side_effect=AssertionError), \
                patch("study.v6.evaluate.exact", side_effect=AssertionError):
            status = self.checkpoint_pair()
            self.assertAvailability(status, 2, 6, 6, 48, True)
            state = self.read()
            del state["classes"]
            for row in state["records"].values():
                for field in row["observation"]["fields"].values():
                    if field["status"] == "available":
                        field["token"] = token_hex(32)
            self.assertEqual(_status(state, self.demo.now), status)
        self.assertNotRegex(json.dumps(status), r"B01|B05|[0-9a-f]{32}|selected|score|androidMajor|opted|declined")

    def test_checkpoint_waits_for_both_cleared_bookings(self):
        self.assertPending(self.run_op("status"))
        self.demo.booking()
        self.demo.cleanup()
        self.assertPending(self.run_op("status"))
        self.demo.booking(imported=False)
        self.assertPending(self.run_op("status"))
        self.demo.import_booking()
        self.assertPending(self.run_op("status"))
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        self.sql("cleanup")
        self.assertPending(self.run_op("status"))
        self.run_op("verify-cleanup", snapshot=self.demo.snapshot())
        self.assertAvailability(self.run_op("status"), 2, 6, 6, 48, True)

    def test_first_loss_after_review_requires_one_later_diagnostic_decision(self):
        from ops.v6.console import form
        self.checkpoint_pair()
        self.run_op("checkpoint", verified=True)
        original = self.read()["checkpoint"]
        self.demo.rows["B02-S"]["observation"]["fields"]["touch"] = dict(status="blocked")
        self.demo.booking()
        self.assertPending(self.run_op("status"))
        self.demo.cleanup()
        status = self.run_op("status")
        self.assertAvailability(status, 2, 8, 8, 47, False, finalized=9)
        self.assertTrue(status["checkpoint_due"])
        self.assertTrue(status["blocked"])
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "unavailable", slot="B25", actual=None, catalog=True, reason="launch_failed")
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        replies = iter(["yes"])
        packet = form(self.home, "checkpoint", lambda label: next(replies))
        self.assertEqual(packet, dict(diagnostics_only=True))
        self.run_op("checkpoint", **packet)
        self.assertFalse(self.run_op("status")["blocked"])
        self.assertTrue(self.run_op("status")["diagnostics_only"])
        self.assertEqual(self.read()["checkpoint"]["at"], original["at"])
        self.assertEqual(self.read()["checkpoint"]["bookings"], original["bookings"])
        self.demo.begin()

    def test_checkpoint_recovery_cannot_restore_feasibility_after_zero_audit(self):
        self.checkpoint_pair()
        self.assertPending(self.run_op("recover"))
        self.demo.cleanup()
        status = self.run_op("status")
        self.assertEqual(status["availability"], "stopped")
        self.assertIs(status["primary_still_possible"], False)
        self.assertIsNone(status["checkpoint_bookings"])
        self.assertFalse(status["checkpoint_due"])
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)

    def test_checkpoint_stops_on_expiry_and_policy_change(self):
        self.checkpoint_pair()
        with patch("ops.v6.ledger.adjudicate", side_effect=AssertionError):
            with patch("ops.v6.ledger.policy", return_value="changed"):
                self.assertTrue(self.run_op("status")["blocked"])
                self.assertFalse(self.run_op("status")["checkpoint_due"])
                self.assertBlocked(self.run_op, "checkpoint", verified=True)
            self.demo.now = self.read()["deadline"]
            expired = self.run_op("status")
            self.assertIsNone(expired["next"])
            self.assertIs(expired["primary_still_possible"], False)
            self.assertFalse(expired["checkpoint_due"])
            self.assertBlocked(self.run_op, "checkpoint", verified=True)
            self.run_op("retire")
            self.demo.cleanup()
            self.assertTrue(self.run_op("status")["retired"])

    def test_checkpoint_cleanup_commits_once_with_an_unavailable_or_malformed_policy(self):
        from contextlib import closing
        from ops.v6.demo import Demo
        for schedule in (None, "{", "{}", '{"android":null}'):
            with self.subTest(schedule=schedule), tempfile.TemporaryDirectory() as root, \
                    tempfile.TemporaryDirectory() as folder, closing(Demo(Path(folder))) as demo:
                demo.prepare()
                demo.booking()
                demo.cleanup()
                demo.booking()
                self.assertEqual(demo.op("status")["finished_bookings"], 1)
                path = Path(root)/"configs/v6/schedule.json"
                if schedule is not None:
                    path.parent.mkdir(parents=True)
                    path.write_text(schedule)
                with patch("ops.v6.protocol.ROOT", Path(root)), \
                        patch("ops.v6.ledger.adjudicate", side_effect=AssertionError):
                    demo.sql("cleanup")
                    zero = demo.snapshot()
                    self.assertEqual(zero["counts"], [0]*5)
                    status = demo.op("verify-cleanup", snapshot=zero)
                    self.assertEqual(status["finished_bookings"], 2)
                    self.assertEqual(status["availability"], "policy_changed")
                    self.assertTrue(status["blocked"])
                    self.assertFalse(status["checkpoint_due"])
                    self.assertIsNone(status["next"])
                    self.assertBlocked(demo.op, "verify-cleanup", snapshot=zero)
                    self.assertBlocked(demo.op, "checkpoint", verified=True)
                    self.assertBlocked(demo.begin)
                    self.assertEqual(demo.snapshot()["counts"], [0]*5)
                    self.assertEqual(demo.op("status"), status)

    def test_checkpoint_cannot_attest_to_a_flow_that_never_ran(self):
        for slot in ("B01", "B05"):
            self.run_op("unavailable", slot=slot, actual=None, catalog=True, reason="launch_failed")
        self.assertAvailability(self.run_op("status"), 0, 0, 0, 42, False)
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        self.assertBlocked(self.demo.begin)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])

    def test_one_completed_control_checks_the_flow_without_replacing_a_missing_slot(self):
        self.run_op("unavailable", slot="B01", actual=None, catalog=True, reason="unavailable_configuration")
        self.demo.booking()
        self.demo.cleanup()
        self.assertAvailability(self.run_op("status"), 1, 3, 3, 45, False)
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.run_op("checkpoint", verified=True, diagnostics_only=True)
        self.demo.begin()
        self.assertEqual(self.run_op("status")["next"], "B02-S")
        self.assertEqual(self.read()["records"]["B01-S"]["status"], "unavailable_configuration")

    def test_one_at_a_time_and_lost_delivery(self):
        self.assertBlocked(self.run_op, "evaluate")
        self.demo.begin()
        self.assertBlocked(self.demo.begin)
        self.demo.issue()
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "import-booking", **self.demo.end())
        self.demo.submit()
        self.run_op("uncertain")
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "skip", status="declined")
        self.assertBlocked(self.sql, "cleanup")
        self.assertBlocked(self.demo.accept, delivery="unused", status="declined")
        self.demo.accept(delivery="lost")
        self.assertEqual(self.read()["issues"][-1]["delivery"], "lost")
        self.assertIsNone(self.read()["code"])
        self.assertEqual(self.run_op("status")["next"], "B01-R")
        self.assertEqual(self.run_op("status")["phase"], "booking")

    def test_expired_untouched_ticket_requires_direct_fresh_non_use_proof(self):
        self.demo.begin()
        self.demo.issue()
        old = self.demo.snapshot()
        self.demo.now += 901
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "reconcile", snapshot=old, status="expired_unused", not_started=True)
        self.sql("revoke")
        self.assertBlocked(self.run_op, "reconcile", snapshot=self.demo.snapshot(),
                           status="expired_unused", not_started=False)
        self.run_op("reconcile", snapshot=self.demo.snapshot(), status="expired_unused", not_started=True)
        self.demo.issue()
        self.assertEqual(len(self.read()["issues"]), 2)
        self.assertEqual(self.read()["issues"][0]["state"], "expired_unused")
        self.assertEqual(self.db.execute("SELECT count(*) FROM tickets").fetchone()[0], 2)
        self.assertEqual(self.run_op("status")["next"], "B01-S")
        self.sql("revoke")
        self.run_op("reconcile", snapshot=self.demo.snapshot(), status="storage_rejected")
        self.assertEqual(self.run_op("status")["next"], "B01-R")
        self.assertBlocked(self.run_op, "issue")

    def test_foreign_omitted_duplicate_and_damaged_evidence(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        original = self.demo.snapshot()
        for field in ("receipt", "digest", "at", "binding", "signature", "build", "observation",
                      "storage", "marker", "accepted", "revision", "nonce"):
            bad = deepcopy(original)
            bad["rows"][0][field] = "private-canary"
            with self.subTest(field=field):
                self.assertBlocked(self.demo.accept, snapshot=bad)
        self.assertBlocked(self.demo.accept, snapshot=dict(original, rows=[]))
        self.assertBlocked(self.demo.accept, snapshot=dict(original, rows=original["rows"]*2))
        self.assertBlocked(self.demo.accept, snapshot=dict(original, extra=True))
        self.demo.accept()
        self.demo.issue()
        self.demo.submit()
        other = self.demo.snapshot()
        other["rows"][0]["receipt"] = other["rows"][1]["receipt"]
        self.assertBlocked(self.demo.accept, snapshot=other)
        self.demo.accept()
        self.demo.issue()
        self.demo.submit()
        self.demo.accept()
        self.db.execute("""INSERT INTO tickets SELECT lower(hex(randomblob(32))), nonce, build,
                         binding,valid_from,valid_until,marker,android,limited,revoked_at FROM tickets LIMIT 1""")
        self.assertBlocked(self.demo.import_booking)
        self.assertBlocked(self.sql, "cleanup")

    def test_swap_preserving_totals_and_receipts_blocks_import(self):
        self.demo.booking(imported=False)
        snapshot = self.demo.snapshot()
        a = next(r for r in snapshot["rows"] if r["control"] == "reload")
        b = next(r for r in snapshot["rows"] if r["control"] == "fresh")
        self.assertNotEqual(a["observation"], b["observation"])
        a["observation"], b["observation"] = b["observation"], a["observation"]
        self.assertBlocked(self.demo.import_booking, snapshot=snapshot)
        self.assertBlocked(self.sql, "cleanup")
        self.demo.import_booking()
        self.assertEqual(self.run_op("status")["phase"], "cleanup")
        stored = self.read()
        values = stored["records"]["B01-S"]["observation"]["fields"]
        live = json.loads(self.db.execute("SELECT observation FROM evidence LIMIT 1").fetchone()[0])
        self.assertNotEqual(values["platform"], live["fields"]["platform"])
        self.assertEqual(values["platform"], stored["records"]["B01-R"]["observation"]["fields"]["platform"])
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=self.demo.snapshot())
        self.assertBlocked(self.demo.begin)
        self.sql("cleanup")
        self.sql("cleanup")
        self.run_op("verify-cleanup", snapshot=self.demo.snapshot())
        self.assertEqual(self.run_op("status")["next"], "B05-S")

    def test_stale_ledger_lock_and_unsafe_local_copies(self):
        from ops.v6.storage import locked
        original = (self.home/"ledger.json").read_bytes()
        self.demo.begin()
        with locked(self.home):
            self.assertBlocked(self.run_op, "status")
        self.assertEqual((self.home/"ledger.json").stat().st_mode & 0o777, 0o600)
        self.home.chmod(0o755)
        self.assertBlocked(self.run_op, "status")
        self.home.chmod(0o700)
        (self.home/"ledger.json").write_bytes(original)
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "status")

    def test_prior_withdrawal_cannot_delete_another_bookings_unresolved_receipt(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.run_op("uncertain")
        state = self.run_op("withdraw", slot="B01")
        self.assertEqual(self.read()["records"]["B01-S"], dict(status="withdrawn"))
        self.assertBlocked(self.run_op, "sql", kind="cleanup")
        self.assertEqual(state["phase"], "uncertain")
        self.assertTrue(state["paused"])
        self.assertEqual(state["outstanding"], 1)
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.demo.accept(delivery="lost")
        self.assertBlocked(self.run_op, "issue")
        self.assertBlocked(self.run_op, "sql", kind="cleanup")
        for _ in range(2):
            self.run_op("skip", status="not_attempted")
        self.demo.import_booking()
        self.assertIn("observation", self.read()["records"]["B05-S"])
        self.demo.cleanup()
        self.assertBlocked(self.run_op, "resume", resolved=True)
        self.assertBlocked(self.demo.begin)
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertTrue(report["booking_review"]["B05"]["cleared"])
        self.assertEqual(report["positions"]["B05-S"]["status"], "accepted")
        self.assertEqual(report["coverage"]["dispositions"]["withdrawn"], 3)
        self.assertFalse(report["complete"])

    def test_withdrawal_of_active_booking_still_erases_its_own_pending_delivery(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.run_op("uncertain")
        state = self.run_op("withdraw", slot="B01")
        self.assertEqual(state["phase"], "withdrawing")
        self.assertIsNone(self.read()["code"])
        self.demo.cleanup()
        self.assertEqual(self.db.execute("SELECT count(*) FROM tickets").fetchone()[0], 0)
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.run_op("browser-cleanup", marker_cleanup="removed", contexts_closed=True, catalog=True)
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["coverage"]["dispositions"]["withdrawn"], 3)
        self.assertEqual(report["coverage"]["eligible"], 0)
        self.assertEqual(report["coverage"]["issued"], 0)
        self.assertEqual(report["coverage"]["attempted"], 0)
        self.assertEqual(report["coverage"]["attempts_unknown"], 0)
        self.assertIsNone(report["positions"]["B01-S"]["issued"])
        self.assertIsNone(report["positions"]["B01-S"]["attempted"])

    def test_withdrawal_after_delivery_needs_separate_browser_proof_even_after_restore(self):
        from ops.v6.console import form
        self.demo.booking()
        self.demo.cleanup()
        self.demo.booking(imported=False)
        self.run_op("withdraw", slot="B05")
        state = self.read()
        self.assertEqual(state["bookings"]["B05"], {"withdrawn": True})
        for step in "SRP":
            self.assertEqual(state["records"]["B05-"+step], {"status": "withdrawn"})
        self.assertNotIn(self.demo.receipt, json.dumps(state))
        premature = self.demo.snapshot()
        self.assertEqual(premature["counts"], [3]*5)
        self.assertFalse(premature["rows"], "A deletion audit must not retransmit withdrawn evidence")
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=premature)
        self.demo.cleanup()
        self.assertEqual(self.demo.snapshot()["counts"], [0]*5)
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.assertBlocked(self.run_op, "evaluate")
        self.assertFalse((self.home/"analysis.json").exists())
        restarted = subprocess.run([sys.executable, "-m", "ops.v6", "status"],
                                   env=dict(os.environ, FIELDBOOK_V6_HOME=str(self.home)),
                                   capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(restarted.stdout)["withdrawal_cleanup"], "pending")
        self.run_op("recover")
        self.demo.cleanup()
        self.run_op("withdraw", slot="B05")
        self.demo.cleanup()
        status = self.run_op("status")
        self.assertIn("browser-cleanup", " ".join(status["recovery"]))
        self.assertNotIn("Close incomplete", " ".join(status["recovery"]))
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.assertBlocked(self.run_op, "evaluate")
        self.assertFalse((self.home/"analysis.json").exists())
        answers = iter(("closed", "yes", "yes"))
        confirmation = form(self.home, "browser-cleanup", lambda prompt: next(answers))
        for change in (dict(slot="B05"), dict(contexts_closed=False), dict(catalog=False),
                       dict(catalog=1), dict(marker_cleanup="unknown")):
            self.assertBlocked(self.run_op, "browser-cleanup", **dict(confirmation, **change))
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.run_op("browser-cleanup", **confirmation)
        self.assertBlocked(self.run_op, "browser-cleanup", **dict(confirmation, marker_cleanup="removed"))
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "resume", resolved=True)
        self.assertBlocked(self.run_op, "close", incomplete=False)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["withdrawal_cleanup"], "closed")
        self.assertEqual(report["coverage"]["eligible"], 3)
        self.assertEqual(report["coverage"]["dispositions"]["withdrawn"], 3)

    def test_uncertain_withdrawal_can_record_removal_before_scoped_deletion(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.run_op("uncertain")
        self.run_op("withdraw", slot="B05")
        self.assertEqual(self.run_op("status")["withdrawal_cleanup"], "pending")
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.run_op("browser-cleanup", marker_cleanup="removed", contexts_closed=True, catalog=True)
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["withdrawal_cleanup"], "removed")
        self.assertEqual(report["coverage"]["eligible"], 3)

    def test_withdrawal_after_revocation_distinguishes_unknown_attempt_from_non_attempt(self):
        from contextlib import closing
        from ops.v6.demo import Demo
        for attempted in (None, True, False):
            with self.subTest(attempted=attempted), tempfile.TemporaryDirectory() as tmp, closing(Demo(Path(tmp))) as d:
                d.prepare()
                d.booking()
                d.cleanup()
                d.begin()
                d.issue()
                d.op("uncertain")
                d.sql("revoke")
                d.op("reconcile", status="interrupted", attempted=attempted, snapshot=d.snapshot())
                d.op("withdraw", slot="B05")
                d.cleanup()
                pending = attempted is not False
                self.assertEqual(d.op("status")["withdrawal_cleanup"], "pending" if pending else "not_required")
                if pending:
                    self.assertBlocked(d.op, "close", incomplete=True)
                    self.assertBlocked(d.op, "evaluate")
                    self.assertFalse((d.home/"analysis.json").exists())
                    d.op("browser-cleanup", marker_cleanup="closed", contexts_closed=True, catalog=True)
                d.op("close", incomplete=True)
                self.assertFalse(d.op("evaluate")["complete"])

    def test_unverified_preimport_withdrawal_cannot_be_upgraded(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.begin()
        self.demo.issue()
        self.run_op("withdraw", slot="B05")
        self.demo.cleanup()
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.run_op("browser-cleanup", marker_cleanup="unverified", contexts_closed=False, catalog=False)
        self.assertBlocked(self.run_op, "browser-cleanup", marker_cleanup="removed",
                           contexts_closed=True, catalog=True)
        self.run_op("recover")
        self.demo.cleanup()
        self.assertMarkerStop(self.run_op("status"))
        self.run_op("retire")
        self.demo.cleanup()
        self.assertTrue(self.run_op("status")["retired"])

    def test_withdrawal_before_issue_needs_no_marker_proof(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.begin()
        self.run_op("withdraw", slot="B05")
        self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "browser-cleanup", marker_cleanup="removed",
                           contexts_closed=True, catalog=True)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["coverage"]["eligible"], 3)
        self.assertEqual(report["withdrawal_cleanup"], "not_required")

    def test_prior_withdrawal_preserves_current_import_barrier_at_each_handoff(self):
        from contextlib import closing
        from ops.v6.demo import Demo
        for phase in ("booking", "issued", "ready", "cleanup"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as root, closing(Demo(Path(root))) as demo:
                demo.prepare()
                demo.booking()
                demo.cleanup()
                if phase == "cleanup":
                    demo.booking()
                else:
                    demo.begin()
                    if phase == "issued":
                        demo.op("issue")
                    if phase == "ready":
                        demo.issue()
                for _ in range(2):
                    state = demo.op("withdraw", slot="B01")
                    self.assertEqual(state["phase"], phase)
                    self.assertTrue(state["paused"])
                    self.assertBlocked(demo.op, "issue")
                    self.assertBlocked(demo.op, "reveal")
                if phase != "cleanup":
                    self.assertBlocked(demo.sql, "cleanup")
                    if phase in ("issued", "ready"):
                        demo.sql("revoke")
                        stage = dict(attempted=None) if phase == "ready" else {}
                        demo.op("reconcile", status="interrupted", snapshot=demo.snapshot(), **stage)
                    while demo.op("status")["next"]:
                        demo.op("skip", status="not_attempted")
                    demo.import_booking()
                demo.cleanup()
                self.assertBlocked(demo.begin)
                self.assertBlocked(demo.op, "resume", resolved=True)
                demo.op("close", incomplete=True)
                self.assertFalse(demo.op("evaluate")["complete"])

    def test_freeze_required_before_withheld_and_withdrawal_invalidates_analysis(self):
        self.assertBlocked(self.run_op, "freeze-gallery")
        for i in range(15):
            if i == 2:
                self.run_op("checkpoint", verified=True)
            self.demo.booking()
            self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.run_op("freeze-gallery")
        self.assertEqual(len(self.read()["gallery"]["members"]), 15)
        for _ in range(3):
            self.demo.booking()
            self.demo.cleanup()
        self.run_op("close", incomplete=False)
        result = self.run_op("evaluate")
        self.assertEqual(result["recommendation"], "simulation_only")
        self.assertTrue((self.home/"analysis.json").exists())
        self.run_op("withdraw", slot="B05")
        self.assertFalse((self.home/"analysis.json").exists())
        self.assertBlocked(self.run_op, "evaluate")
        self.assertEqual(self.read()["records"]["B05-S"], dict(status="withdrawn"))
        self.demo.cleanup()
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["coverage"]["dispositions"]["withdrawn"], 3)
        self.assertFalse(report["complete"])
        self.assertFalse(report["serving_enabled"])

    def test_expiry_stops_use_and_retirement_blocks_a_restored_ledger(self):
        self.demo.begin()
        self.demo.issue()
        raw = (self.home/"ledger.json").read_bytes()
        self.demo.now += 48*3600
        self.assertTrue(self.run_op("status")["expired"])
        for action in ("issue", "begin", "evaluate", "freeze-gallery"):
            self.assertBlocked(self.run_op, action)
        self.run_op("retire")
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=self.demo.snapshot())
        self.demo.cleanup()
        self.assertEqual({f.name for f in self.home.iterdir()}, {"guard.json"})
        (self.home/"ledger.json").write_bytes(raw)
        (self.home/"ledger.json").chmod(0o600)
        self.assertBlocked(self.run_op, "issue")
        self.run_op("retire")
        self.assertEqual({f.name for f in self.home.iterdir()}, {"guard.json"})

    def test_reveal_uses_controlling_terminal_and_restores_it_without_stdout(self):
        import fcntl
        import pty
        import termios
        master, slave = pty.openpty()
        self.addCleanup(os.close, slave)
        self.addCleanup(os.close, master)
        def terminal():
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
        self.demo.begin()
        self.demo.issue()
        code = self.read()["code"].encode()
        with subprocess.Popen([sys.executable, "-m", "ops.v6", "reveal"],
                              env=dict(os.environ, FIELDBOOK_V6_HOME=str(self.home)),
                              pass_fds=(slave,), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, preexec_fn=terminal) as child:
            os.write(master, b"\n")
            stdout, stderr = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 0, "reveal needs to work on a real non-seekable TTY")
            self.assertFalse(code in stdout+stderr)
            display = os.read(master, 4096)
            self.assertTrue(code in display and display.endswith(b"\x1b[?1049l"))

    def test_repeated_private_restriction_pauses_without_replacement(self):
        for slot in ("B01", "B05"):
            self.run_op("unavailable", slot=slot, actual=None, catalog=True, reason="private_unavailable")
        self.assertTrue(self.run_op("status")["paused"])
        self.assertBlocked(self.demo.begin)
        self.run_op("resume", resolved=True)
        self.assertEqual(self.run_op("status")["next"], "B02-S")
        self.assertEqual(self.read()["records"]["B01-S"]["status"], "private_unavailable")

    def test_restore_counts_all_scoped_tickets_and_never_resumes_collection(self):
        self.demo.booking()
        clone = sqlite3.connect(":memory:")
        self.addCleanup(clone.close)
        self.db.backup(clone)
        self.demo.cleanup()
        clone.backup(self.db)
        self.run_op("recover")
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=self.demo.snapshot())
        self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])

    def test_walkthrough_reopens_sqlite_and_ledger_after_actual_process_exit(self):
        from ops.v6.demo import walkthrough
        result = walkthrough()
        self.assertEqual(result["interrupted_process"], 86)
        self.assertEqual(result["accepted"], 3)
        self.assertEqual(result["zero"], [0]*5)

    def test_mid_booking_pause_allows_delivery_reconciliation_and_cleanup_only(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.run_op("pause", reason="infrastructure")
        self.assertBlocked(self.run_op, "resume", resolved=True)
        self.run_op("uncertain")
        state = self.run_op("status")
        self.assertTrue(state["blocked"])
        self.assertIn("reconcile", " ".join(state["recovery"]))
        self.demo.accept(delivery="lost")
        self.assertBlocked(self.demo.issue)
        self.run_op("skip", status="interrupted")
        self.run_op("skip", status="not_attempted")
        self.demo.import_booking()
        self.assertIn("verify-cleanup", " ".join(self.run_op("status")["recovery"]))
        self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.run_op("resume", resolved=True)
        self.assertEqual(self.run_op("status")["next"], "B05-S")

    def test_unverified_marker_blocks_progress_even_with_remote_zero(self):
        self.demo.booking(imported=False)
        self.demo.import_booking(marker_cleanup="unverified")
        self.demo.cleanup()
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.assertBlocked(self.run_op, "resume", resolved=True)
        state = self.run_op("status")
        self.assertTrue(state["blocked"])
        self.assertIn("marker", " ".join(state["recovery"]))
        self.run_op("retire")
        self.demo.cleanup()
        self.assertTrue(self.run_op("status")["retired"])

    def withdraw_after_unverified_cleanup(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.booking(imported=False)
        self.demo.import_booking(marker_cleanup="unverified")
        self.assertPending(self.run_op("status"))
        self.demo.cleanup()
        self.assertEqual(self.demo.snapshot()["counts"], [0]*5)
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        with self.subTest(stage="before withdrawal"):
            self.assertMarkerStop(self.run_op("status"))
        self.run_op("withdraw", slot="B05")
        state = self.read()
        self.assertEqual(state["bookings"]["B05"], dict(withdrawn=True))
        for step in "SRP":
            self.assertEqual(state["records"]["B05-"+step], dict(status="withdrawn"))
        self.assertIn("observation", state["records"]["B01-S"])
        self.demo.cleanup()

    def assertMarkerStop(self, status):
        self.assertBlocked(self.run_op, "close", incomplete=True)
        self.assertBlocked(self.run_op, "evaluate")
        self.assertFalse((self.home/"analysis.json").exists())
        self.assertTrue(status["blocked"])
        self.assertFalse(status["checkpoint_due"])
        self.assertEqual(status["availability"], "stopped")
        self.assertIs(status["primary_still_possible"], False)
        self.assertIsNone(status["checkpoint_bookings"])
        self.assertIsNone(status["strict_enhanced_comparable"])
        self.assertIsNone(status["next"])
        guidance = " ".join(status["recovery"])
        self.assertIn("marker", guidance)
        self.assertIn("retire", guidance)
        self.assertNotRegex(guidance, r"checkpoint|resume|[Cc]lose incomplete")

    def test_withdrawal_cannot_clear_an_unverified_marker_for_survivors(self):
        self.withdraw_after_unverified_cleanup()
        self.assertMarkerStop(self.run_op("status"))
        stale = self.demo.snapshot()
        retiring = self.run_op("retire")
        self.assertIn("verify-cleanup", " ".join(retiring["recovery"]))
        self.assertBlocked(self.run_op, "verify-cleanup", snapshot=stale)
        self.demo.cleanup()
        self.assertTrue(self.run_op("status")["retired"])
        self.assertEqual({f.name for f in self.home.iterdir()}, {"guard.json"})

    def test_unverified_marker_survives_restart_and_recovery_after_withdrawal(self):
        self.withdraw_after_unverified_cleanup()
        restarted = subprocess.run([sys.executable, "-m", "ops.v6", "status"],
                                   env=dict(os.environ, FIELDBOOK_V6_HOME=str(self.home)),
                                   capture_output=True, text=True, check=True)
        self.assertMarkerStop(json.loads(restarted.stdout))
        self.run_op("recover")
        self.demo.cleanup()
        self.assertMarkerStop(self.run_op("status"))

    def test_withdrawal_after_confirmed_closure_permits_incomplete_review(self):
        self.demo.booking()
        self.demo.cleanup()
        self.demo.booking(imported=False)
        self.demo.import_booking(marker_cleanup="closed")
        self.demo.cleanup()
        self.assertEqual(self.read()["bookings"]["B05"]["marker_cleanup"], "closed")
        self.assertPending(self.run_op("withdraw", slot="B05"))
        self.demo.cleanup()
        status = self.run_op("status")
        self.assertIs(status["primary_still_possible"], False)
        self.assertFalse(status["checkpoint_due"])
        self.assertIsNone(status["strict_enhanced_comparable"])
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["booking_review"]["B01"]["marker_cleanup"], "removed")
        self.assertEqual(report["coverage"]["dispositions"]["withdrawn"], 3)
        self.assertEqual(report["positions"]["B01-S"]["status"], "accepted")

    def test_sealed_unverified_marker_independently_blocks_evaluation(self):
        from ops.v6.ledger import _report, _seal
        self.demo.booking()
        self.demo.cleanup()
        self.run_op("close", incomplete=True)
        state = self.read()
        state["marker_cleanup_unverified"] = True
        self.assertNotEqual(_seal(state), state["closed"])
        state["closed"] = _seal(state)
        self.assertBlocked(_report, self.home, state)
        self.assertFalse((self.home/"analysis.json").exists())

    def test_checkpoint_before_third_booking_verifies_first_two_without_scoring(self):
        from ops.v6.console import form
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        for _ in range(2):
            self.demo.booking()
            self.demo.cleanup()
        state = self.run_op("status")
        self.assertTrue(state["checkpoint_due"])
        self.assertAvailability(state, 2, 6, 6, 48, True)
        self.assertBlocked(self.run_op, "checkpoint", verified=True, diagnostics_only=True)
        self.assertBlocked(self.demo.begin)
        self.assertBlocked(self.run_op, "evaluate")
        self.assertBlocked(self.run_op, "checkpoint", verified=False)
        replies = iter(["yes"])
        packet = form(self.home, "checkpoint", lambda label: next(replies))
        self.assertEqual(packet, dict(verified=True))
        self.run_op("checkpoint", **packet)
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.demo.begin()
        self.assertEqual(self.run_op("status")["next"], "B02-S")
        self.assertEqual(len(self.read()["records"]), 6)
        self.assertFalse((self.home/"analysis.json").exists())

    def test_lost_start_or_teardown_cannot_be_used_to_continue_another_context(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.submit()
        self.demo.accept(context=dict(self.demo.context, mode="unverified"))
        self.assertBlocked(self.run_op, "issue")
        self.run_op("skip", status="continuity_lost")
        self.assertBlocked(self.run_op, "issue")

    def test_private_mode_failure_twice_during_measured_bookings_also_pauses(self):
        for _ in range(2):
            self.demo.begin()
            self.demo.issue()
            self.demo.submit()
            self.demo.accept()
            self.run_op("skip", status="not_attempted")
            self.run_op("skip", status="private_unavailable")
            self.demo.import_booking()
            self.demo.cleanup()
        self.assertTrue(self.run_op("status")["paused"])
        self.assertBlocked(self.run_op, "checkpoint", verified=True)
        self.assertBlocked(self.demo.begin)
        self.run_op("close", incomplete=True)
        self.assertFalse(self.run_op("evaluate")["complete"])

    def test_guided_console_reconciles_plain_audit_cell_without_identity_reentry(self):
        from ops.v6.console import form
        def answer(action, *values):
            replies = iter(values)
            packet = form(self.home, action, lambda label, hidden=False: next(replies))
            self.assertEqual(list(replies), [])
            return packet

        self.demo.begin()
        self.run_op("issue")
        self.sql("issue")
        verified = answer("verify-issue", json.dumps(self.demo.snapshot()))
        self.run_op("verify-issue", **verified)
        self.demo.submit()
        packet = answer("reconcile", "accepted", "confirmed", self.demo.receipt,
                        "normal", "yes", "yes", json.dumps(self.demo.snapshot()))
        self.assertEqual(packet["context"], self.demo.context)
        self.run_op("reconcile", **packet)
        self.assertEqual(self.run_op("status")["next"], "B01-R")
        self.assertBlocked(answer, "verify-issue", '{"rows":[],"rows":[]}')
        self.assertBlocked(answer, "checkpoint", "maybe")

    def test_hidden_terminal_input_preserves_a_large_snapshot_and_restores_echo(self):
        import pty
        import select
        import termios
        master, slave = pty.openpty()
        self.addCleanup(os.close, slave)
        self.addCleanup(os.close, master)
        original = termios.tcgetattr(slave)
        script = ("from ops.v6.console import question; "
                  "s=question('Snapshot', True); print(len(s))")
        with subprocess.Popen([sys.executable, "-c", script], stdin=slave, stdout=subprocess.PIPE,
                              stderr=slave, cwd=Path(__file__).resolve().parents[1]) as child:
            try:
                self.assertTrue(select.select([master], [], [], 5)[0])
                prompt = os.read(master, 1024)
                self.assertIn(b"Snapshot", prompt)
                self.assertFalse(termios.tcgetattr(slave)[3] & termios.ECHO)
                data = b"private-canary-" * 1000
                os.write(master, data+b"\n")
                stdout, _ = child.communicate(timeout=5)
                self.assertEqual(child.returncode, 0)
                self.assertEqual(stdout, str(len(data)).encode()+b"\n")
                self.assertEqual(termios.tcgetattr(slave), original)
                if select.select([master], [], [], 0.1)[0]:
                    self.assertNotIn(b"private-canary", os.read(master, 4096))
            finally:
                if child.poll() is None:
                    child.kill()

    def test_android_booking_preserves_major_only_device_info_through_review(self):
        from ops.v6.console import form
        replies = iter(["B01", "Samsung Galaxy S25", "Chrome", "15", ""] + ["yes"]*6)
        booking = form(self.home, "begin", lambda label: next(replies))
        for bad in ("14", "16.0", "15.", "15.0.0.1", "Android 15", "15 beta", 15, "15."+"1"*78):
            with self.subTest(version=bad):
                self.assertBlocked(self.run_op, "begin", **dict(booking, version=bad))
        self.run_op("begin", **booking)
        for _ in "SRP":
            self.demo.issue()
            self.demo.submit()
            self.demo.accept(context=dict(self.demo.context, version="15"))
        self.demo.import_booking()
        self.demo.cleanup()
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        data = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(data["booking_review"]["B01"]["actual_version"], "15")
        for step in "SRP":
            self.assertEqual(data["positions"]["B01-"+step]["status"], "accepted")

    def test_separate_safari_panels_preserve_version_and_cleanup_without_private_tags(self):
        from ops.v6.demo import Demo
        for panel in ("safari-normal", "safari-private"):
            with self.subTest(panel=panel), tempfile.TemporaryDirectory() as root:
                demo = Demo(Path(root), panel=panel)
                try:
                    demo.prepare()
                    self.assertBlocked(demo.op, "begin", slot=demo.op("status")["next"].split("-")[0],
                                       model="iPhone 13", browser="Safari", version="16", launch_failures=[],
                                       no_sim=True, persistence_off=True, sharing_off=True, native=True,
                                       private_closed=True, origin_verified=True)
                    for _ in range(6):
                        demo.booking()
                        demo.cleanup()
                        self.assertFalse(demo.op("status")["checkpoint_due"])
                    demo.op("close", incomplete=False)
                    demo.op("evaluate")
                    text = (Path(root)/"analysis.json").read_text()
                    data = json.loads(text)
                    self.assertTrue(data["complete"])
                    self.assertEqual(data["coverage"]["planned"], 18)
                    self.assertEqual(len(data["booking_review"]), 6)
                    for entry in data["booking_review"].values():
                        self.assertIn(entry["actual_version"], ("16.0","17.0","18.0"))
                        self.assertEqual(entry["marker_cleanup"], "removed")
                        self.assertTrue(entry["cleared"])
                    self.assertNotRegex(text, r"[a-f0-9]{32}|C4M|FS4")
                    self.assertEqual(data["recommendation"], "exploratory_only")
                    demo.op("retire")
                    demo.cleanup()
                finally:
                    demo.close()

    def test_private_prepare_requires_matching_module_schema_and_separate_authorization(self):
        from hashlib import sha256
        from ops.v6.ledger import operate
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as folder:
            home = Path(directory)
            root = Path(folder)
            fake_host = "v6-unit-test.placeholder.workers.dev"
            module = root/"dist-v6/module/worker.mjs"
            schema = root/"worker/v6/migrations/0001.sql"
            module.parent.mkdir(parents=True)
            schema.parent.mkdir(parents=True)
            schema.write_bytes(b"synthetic schema")
            schema_id = sha256(schema.read_bytes()).hexdigest()
            raw = fake_host.encode() + b" FIELDBOOK_V6_RELEASE_ID"
            stamp = sha256(raw+b"\n"+schema_id.encode()).hexdigest()
            module.write_bytes(raw.replace(b"FIELDBOOK_V6_RELEASE_ID", stamp.encode()))
            meta = dict(host=fake_host, schema=schema_id, build=stamp, sha256=sha256(module.read_bytes()).hexdigest())
            (root/"dist-v6/release.json").write_text(json.dumps(meta))
            packet = dict(authorized=True, dedicated=True, encrypted=True, origin="https://"+fake_host,
                          panel="android", deadline=None, operation="manual", choices="fresh")
            with patch("ops.v6.ledger.ROOT", root):
                legacy = {k:v for k,v in packet.items() if k not in ("operation", "choices")}
                self.assertBlocked(operate, home, "prepare", legacy)
                for changes in (dict(authorized=False), dict(dedicated=False), dict(encrypted=False),
                                dict(operation="synthetic"), dict(choices="standing"), dict(choices="synthetic"),
                                dict(operation="custom"), dict(choices="unspecified"), dict(run_label="user input"),
                                dict(origin="https://fieldbook-v6.example.workers.dev"),
                                dict(origin="https://fieldbook-q7.nika-tchighladze.workers.dev"),
                                dict(origin="https://other.example.workers.dev"), dict(deadline=self.demo.now+172801)):
                    self.assertBlocked(operate, home, "prepare", dict(packet, **changes), now=self.demo.now)
                schema.write_bytes(b"changed")
                self.assertBlocked(operate, home, "prepare", packet)
                schema.write_bytes(b"synthetic schema")
                original = module.read_bytes()
                module.write_bytes(original+b"changed")
                self.assertBlocked(operate, home, "prepare", packet)
                module.write_bytes(original)
                state = operate(home, "prepare", packet)
                self.assertEqual(state["planned"], 48)
                self.assertEqual(state["procedure"]["operation"], "manual")
                self.assertEqual(state["procedure"]["choices"], "fresh")
                self.assertTrue(state["blocked"])
                self.assertBlocked(operate, home, "issue", {})
                self.assertFalse(state["serving_enabled"])

    def test_expired_ready_status_is_blocked_and_does_not_offer_a_code(self):
        self.demo.begin()
        self.demo.issue()
        self.demo.now += 172800
        status = self.run_op("status")
        self.assertTrue(status["blocked"])
        self.assertNotIn("reveal", " ".join(status["recovery"]))
        self.assertBlocked(self.run_op, "reveal")

    def test_pause_before_issue_transfer_can_cancel_without_ever_enabling_a_ticket(self):
        self.demo.begin()
        self.run_op("issue")
        self.run_op("pause", reason="interruption")
        self.assertBlocked(self.sql, "issue")
        self.sql("revoke")
        self.sql("revoke")
        self.assertEqual(self.db.execute("SELECT count(*) FROM tickets WHERE revoked_at IS NULL").fetchone()[0], 0)
        self.run_op("reconcile", status="interrupted", snapshot=self.demo.snapshot())
        self.run_op("skip", status="not_attempted")
        self.run_op("skip", status="not_attempted")
        self.demo.import_booking()
        self.demo.cleanup()
        self.assertEqual(self.run_op("status")["phase"], "idle")

    def test_an_omitted_verified_ticket_cannot_be_recreated_by_revocation(self):
        self.demo.begin()
        self.demo.issue()
        self.run_op("uncertain")
        key = self.read()["issues"][-1]["ticket"]["digest"]
        self.db.execute("DELETE FROM tickets WHERE digest=?", (key,))
        self.sql("revoke")
        self.assertBlocked(self.run_op, "reconcile", status="interrupted", attempted=None,
                           snapshot=self.demo.snapshot())
        self.assertEqual(self.run_op("status")["phase"], "uncertain")
        self.assertBlocked(self.run_op, "issue")

    def test_preflight_rejection_retains_only_safe_operator_categories(self):
        self.demo.begin()
        self.demo.issue()
        self.sql("revoke")
        snapshot = self.demo.snapshot()
        for detail in (dict(reason="unexpected", checks=["private-canary"]),
                       dict(reason="unexpected", checks=["local"], content="private-canary"),
                       dict(reason="unavailable", checks=["cache","cache"]),
                       dict(reason="other", checks=["cookies"])):
            self.assertBlocked(self.run_op, "reconcile", status="storage_rejected", snapshot=snapshot,
                               storage_stop=detail)
        detail = dict(reason="unavailable", checks=["indexedDB"])
        self.run_op("reconcile", status="storage_rejected", snapshot=snapshot, storage_stop=detail)
        self.run_op("skip", status="not_attempted")
        self.run_op("skip", status="not_attempted")
        self.demo.import_booking()
        self.demo.cleanup()
        self.run_op("close", incomplete=True)
        self.run_op("evaluate")
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["booking_review"]["B01"]["storage_stops"], {"B01-S": detail})
        self.assertEqual(report["positions"]["B01-S"]["status"], "storage_rejected")
        self.assertIs(report["positions"]["B01-S"]["attempted"], True)
        self.assertEqual(report["coverage"]["issued"], 1)
        self.assertEqual(report["coverage"]["attempted"], 1)
        self.assertNotIn("private-canary", json.dumps(report))
        self.assertEqual(report["coverage"]["eligible"], 0)
