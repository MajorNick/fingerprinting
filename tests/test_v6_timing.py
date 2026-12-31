"""Local synthetic handoffs. Only the signed acceptance time decides the return band."""
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import mock_open, patch

from ops.v6.console import form
from ops.v6.demo import Demo


class PanelDeadline(unittest.TestCase):
    def test_direct_refusal_at_deadline_survives_one_second_rollback(self):
        for action, packet in (("begin", {}), ("checkpoint", dict(verified=True)),
                               ("close", dict(incomplete=True)), ("evaluate", {})):
            with self.subTest(action=action), TemporaryDirectory() as tmp, closing(Demo(Path(tmp))) as demo:
                deadline = demo.prepare()["deadline"]
                if action == "checkpoint":
                    for _ in range(2):
                        demo.booking()
                        demo.cleanup()
                if action == "evaluate":
                    demo.op("close", incomplete=True)
                # No status call between the first refusal and the retry.
                for demo.now in (deadline, deadline-1):
                    with self.assertRaises(ValueError):
                        if action == "begin":
                            demo.begin()
                        else:
                            demo.op(action, **packet)
                status = demo.op("status")
                self.assertTrue(status["expired"])
                self.assertFalse(status["checkpoint_due"])
                self.assertEqual(status["retention_remaining_seconds"], 0)
                self.assertFalse((demo.home/"analysis.json").exists())
                demo.op("retire")
                demo.cleanup()
                self.assertTrue(demo.op("status")["retired"])


class ReturnWindow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.demo = Demo(self.home)
        self.demo.now -= 100
        self.addCleanup(self.demo.close)
        self.op = self.demo.op
        self.demo.prepare()
        self.demo.begin()

    def read(self):
        return json.loads((self.home/"ledger.json").read_text())

    def start(self, *, reload=True):
        self.demo.issue()
        self.demo.submit()
        self.started = self.demo.now
        self.demo.accept()
        if reload:
            self.demo.issue()
            self.demo.submit()
            self.demo.accept()

    def after(self, seconds):
        self.demo.now = self.started + seconds
        return self.op("status")

    def finish(self):
        self.demo.import_booking()
        self.demo.cleanup()
        self.op("close", incomplete=True)
        self.op("evaluate")
        return json.loads((self.home/"analysis.json").read_text())["positions"]["B01-P"]

    def test_no_invitation_at_615_and_no_missed_position_without_verified_clock(self):
        self.start()
        status = self.after(615)
        self.assertTrue(status["blocked"])
        self.assertIn("check-window", " ".join(status["recovery"]))
        with self.assertRaises(ValueError):
            self.op("issue")
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        self.assertEqual(self.op("status")["next"], "B01-P")
        snapshot = self.demo.snapshot()

        def answer(label, hidden=False):
            self.assertTrue(hidden)
            return json.dumps(snapshot)

        status = self.op("check-window", **form(self.home, "check-window", answer))
        self.assertTrue(status["blocked"])
        self.assertIn("missed_window", " ".join(status["recovery"]))
        self.assertIn("cleanup", " ".join(status["recovery"]))
        with self.assertRaises(ValueError):
            self.op("issue")
        self.op("skip", status="missed_window")
        self.assertEqual(len(self.read()["issues"]), 2)
        self.assertIsNone(self.op("status")["return_window"])
        visit = self.finish()
        self.assertEqual(visit["status"], "missed_window")
        self.assertIs(visit["issued"], False)
        self.assertFalse(visit["attempted"])

    def test_handoff_estimates_and_three_independent_clocks(self):
        issued = self.op("issue")
        self.assertIsNone(issued["return_window"])
        self.assertEqual(issued["ticket_remaining_seconds"], 900)
        self.assertEqual(issued["retention_remaining_seconds"], 172800)
        self.demo.sql("issue")
        self.op("verify-issue", snapshot=self.demo.snapshot())
        self.demo.submit()
        self.started = self.demo.now
        self.demo.now += 5
        snapshot = self.demo.snapshot()
        self.demo.now += 7
        self.demo.accept(snapshot=snapshot)
        status = self.op("status")
        self.assertEqual(status["next"], "B01-R")
        self.assertIsNone(status["ticket_remaining_seconds"])
        self.assertEqual(status["return_window"]["estimated_remaining_seconds"], 588)
        self.assertEqual(status["return_window"]["verified_elapsed_seconds"], 5)
        self.demo.issue()
        status = self.after(17)
        self.assertEqual(status["ticket_remaining_seconds"], 895)
        self.assertEqual(status["retention_remaining_seconds"], 172800-15-17)
        self.assertEqual(status["return_window"]["estimated_remaining_seconds"], 583)
        self.assertNotIn(str(self.started), json.dumps(status))
        self.assertNotRegex(json.dumps(status), r"[a-f0-9]{32}|signature|receipt_id|observation")
        self.assertEqual(status["qualification"], "blocked")
        self.assertFalse(status["serving_enabled"])

    def test_estimates_include_the_last_second_and_warn_before_it(self):
        self.start()
        for elapsed, expected in ((29, "early"), (30, "open"), (299, "open"), (300, "open"),
                                  (540, "closing_soon"), (600, "closing_soon"), (601, "check_required")):
            with self.subTest(elapsed=elapsed):
                status = self.after(elapsed)
                window = status["return_window"]
                self.assertEqual(window["state"], expected)
                self.assertEqual(window["estimated_remaining_seconds"], max(0, 600-elapsed))
                self.assertEqual(window["estimated_wait_seconds"], max(0, 30-elapsed))
                self.assertEqual(status["blocked"], elapsed > 600)
                if 540 <= elapsed <= 600:
                    self.assertIn("closing", " ".join(status["recovery"]))

    def test_local_clock_ahead_does_not_prove_a_miss(self):
        self.start()
        self.after(599)
        snapshot = self.demo.snapshot()
        self.after(615)
        status = self.op("check-window", snapshot=snapshot)
        self.assertTrue(status["blocked"])
        self.assertEqual(status["return_window"]["state"], "check_required")
        self.assertEqual(status["return_window"]["verified_elapsed_seconds"], 599)
        self.assertNotIn("missed_window", " ".join(status["recovery"]))
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        with self.assertRaises(ValueError):
            self.op("issue")
        self.assertEqual(self.after(614)["return_window"]["state"], "clock_conflict")

    def test_rollback_never_extends_a_start_ticket_or_retention(self):
        self.demo.issue()
        self.demo.now -= 1
        status = self.op("status")
        self.assertTrue(status["blocked"])
        self.assertNotIn("reveal", " ".join(status["recovery"]))
        self.assertLessEqual(status["ticket_remaining_seconds"], 900)
        self.assertLessEqual(status["retention_remaining_seconds"], 172800)
        with self.assertRaises(ValueError):
            self.op("reveal")

    def test_rollback_between_status_calls_cannot_reopen_or_extend_a_ready_ticket(self):
        self.start()
        self.after(30)
        self.demo.issue()
        # A delayed transfer can still have won before the operator saw the hold.
        self.demo.submit()
        self.after(585)
        snapshot = self.demo.snapshot()
        statement = (self.home/"operation.sql").read_bytes()
        held = self.after(601)
        status = self.after(590)
        self.assertTrue(status["blocked"])
        self.assertEqual(status["return_window"]["state"], "clock_conflict")
        for field in ("ticket_remaining_seconds", "retention_remaining_seconds"):
            self.assertEqual(status[field], held[field])
        self.assertTrue((self.home/"operation.sql").read_bytes() == statement)
        with patch("ops.v6.ledger._display") as display, self.assertRaises(ValueError):
            self.op("reveal")
        display.assert_not_called()
        # The saved snapshot predates the status calls and remains valid.
        self.demo.accept(snapshot=snapshot)
        self.assertFalse("last_observed" in self.read())
        self.assertEqual(self.finish()["status"], "accepted")

    def test_rollback_with_a_verified_late_audit_allows_only_the_missed_return(self):
        self.start()
        held = self.after(630)
        self.after(615)
        status = self.op("check-window", snapshot=self.demo.snapshot())
        self.assertTrue(status["blocked"])
        self.assertEqual(status["retention_remaining_seconds"], held["retention_remaining_seconds"])
        self.assertEqual(status["return_window"]["state"], "closed")
        self.assertIn("missed_window", " ".join(status["recovery"]))
        with self.assertRaises(ValueError):
            self.op("issue")
        self.op("skip", status="missed_window")
        self.assertFalse(self.finish()["attempted"])

    def test_rollback_cannot_reopen_an_expired_panel_even_after_withdrawal(self):
        self.start()
        self.demo.now = self.read()["deadline"]
        self.assertTrue(self.op("status")["expired"])
        self.assertTrue(self.after(590)["expired"])
        with self.assertRaises(ValueError):
            self.op("skip", status="not_attempted")
        with self.assertRaises(ValueError):
            self.op("check-window", snapshot=self.demo.snapshot())
        self.op("withdraw", slot="B01")
        self.demo.cleanup()
        status = self.op("status")
        self.assertTrue(status["expired"])
        self.assertEqual(status["retention_remaining_seconds"], 0)
        with self.assertRaises(ValueError):
            self.op("close", incomplete=True)
        self.op("retire")
        self.demo.cleanup()
        self.assertTrue(self.op("status")["retired"])

    def terminal_after_clock_correction(self, action, **packet):
        self.start()
        self.demo.now = self.started+599
        audit = self.demo.snapshot()
        self.demo.now = self.started+615
        held = self.op("check-window", snapshot=audit)
        proof = self.read()["proof"]
        self.demo.now = self.started+599
        for command, args in (("issue", {}), ("skip", dict(status="not_attempted")),
                              ("check-window", dict(snapshot=audit))):
            with self.assertRaises(ValueError):
                self.op(command, **args)
        stopped = self.op(action, **packet)
        self.assertIsNone(stopped["return_window"])
        self.assertEqual(stopped["retention_remaining_seconds"], held["retention_remaining_seconds"])
        self.assertIsNone(self.read()["code"])
        self.demo.sql("cleanup")
        fresh = self.demo.snapshot()
        self.assertEqual(fresh["counts"], [0]*5)
        for change in (dict(proof=proof), dict(cycle=audit["cycle"]), dict(at=self.demo.now-1),
                       dict(at=self.demo.now+1)):
            with self.assertRaises(ValueError):
                self.op("verify-cleanup", snapshot=dict(fresh, **change))
        return self.op("verify-cleanup", snapshot=fresh)

    def test_rollback_after_committed_clock_allows_immediate_retirement(self):
        self.assertTrue(self.terminal_after_clock_correction("retire")["retired"])
        self.assertFalse((self.home/"ledger.json").exists())
        with self.assertRaises(ValueError):
            self.op("issue")

    def test_rollback_after_committed_clock_allows_immediate_withdrawal(self):
        status = self.terminal_after_clock_correction("withdraw", slot="B01")
        self.assertEqual(status["phase"], "idle")
        for step in "SRP":
            self.assertEqual(self.read()["records"]["B01-"+step], dict(status="withdrawn"))
        for command in (self.demo.begin, self.demo.issue, self.demo.accept):
            with self.assertRaises(ValueError):
                command()
        self.demo.now = self.started+615
        self.op("retire")
        self.assertFalse("retention_floor" in self.read())
        self.demo.cleanup()

    def test_rollback_floor_is_redundant_after_panel_expiry(self):
        self.terminal_after_clock_correction("withdraw", slot="B01")
        self.demo.now = self.read()["deadline"]
        self.assertTrue(self.op("status")["expired"])
        self.assertFalse("retention_floor" in self.read())
        self.demo.now -= 1
        self.assertTrue(self.op("status")["expired"])
        self.op("retire")
        self.demo.cleanup()

    def test_rollback_after_withdrawal_at_deadline_cannot_revive_analysis(self):
        self.start()
        self.demo.now = self.read()["deadline"]
        self.op("withdraw", slot="B01")
        self.demo.now -= 1
        self.op("withdraw", slot="B01")
        self.demo.cleanup()
        self.assertTrue(self.op("status")["expired"])
        with self.assertRaises(ValueError):
            self.op("close", incomplete=True)
        self.op("retire")
        self.demo.cleanup()

    def test_rollback_before_issue_keeps_audit_and_withdrawal_available(self):
        self.start()
        self.after(601)
        self.demo.now = self.started+590
        with self.assertRaises(ValueError):
            self.op("issue")
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        status = self.op("check-window", snapshot=self.demo.snapshot())
        self.assertTrue(status["blocked"])
        self.assertEqual(status["return_window"]["verified_elapsed_seconds"], 590)
        self.op("withdraw", slot="B01")
        self.assertFalse("last_observed" in self.read())
        self.demo.cleanup()

    def test_rollback_from_reveal_and_sql_status_is_also_detected(self):
        self.start()
        self.after(30)
        self.demo.issue()
        self.demo.now = self.started + 150
        with patch("ops.v6.ledger._display"):
            revealed = self.op("reveal")
        status = self.after(140)
        self.assertTrue(status["blocked"])
        self.assertEqual(status["ticket_remaining_seconds"], revealed["ticket_remaining_seconds"])
        self.demo.now = self.started + 601
        self.op("sql", kind="audit")
        status = self.after(590)
        self.assertTrue(status["blocked"])
        self.op("retire")
        self.assertFalse("last_observed" in self.read())
        self.demo.cleanup()

    def test_reload_used_the_last_second_requires_later_authoritative_proof(self):
        self.start(reload=False)
        self.after(585)
        self.demo.issue()
        self.demo.submit()
        self.demo.accept()
        status = self.op("status")
        self.assertEqual(status["return_window"]["verified_elapsed_seconds"], 600)
        self.assertEqual(status["return_window"]["state"], "check_required")
        self.assertIsNone(status["return_window"]["estimated_wait_seconds"])
        self.assertTrue(status["blocked"])
        self.assertIn("check-window", " ".join(status["recovery"]))
        self.assertIn("reload", " ".join(status["recovery"]))
        with self.assertRaises(ValueError):
            self.op("issue")
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        self.after(601)
        self.op("check-window", snapshot=self.demo.snapshot())
        self.op("skip", status="missed_window")
        self.assertFalse(self.finish()["attempted"])

    def test_same_second_as_reload_is_too_early_but_second_600_remains_available(self):
        self.start(reload=False)
        self.after(584)
        self.demo.issue()
        self.demo.submit()
        self.demo.accept()
        self.demo.issue()
        status = self.op("status")
        self.assertEqual(status["return_window"]["estimated_wait_seconds"], 1)
        self.assertTrue(status["blocked"])
        with patch("ops.v6.ledger._display") as display:
            with self.assertRaises(ValueError):
                self.op("reveal")
            self.assertFalse(self.after(600)["blocked"])
            self.op("reveal")
            display.assert_called_once()

    def test_audit_refresh_requires_a_current_complete_snapshot(self):
        self.start()
        self.after(601)
        snapshot = self.demo.snapshot()
        for key, bad in (("at", self.demo.now+1), ("at", self.demo.now-301), ("rows", []),
                         ("proof", ""), ("cycle", ""), ("installation", ""), ("counts", [0]*5)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.op("check-window", snapshot=dict(snapshot, **{key: bad}))
        snapshot["rows"][0]["signature"] = "0"*64
        with self.assertRaises(ValueError):
            self.op("check-window", snapshot=snapshot)
        self.assertEqual(self.op("status")["return_window"]["state"], "check_required")
        snapshot = self.demo.snapshot()
        self.op("check-window", snapshot=snapshot)
        with self.assertRaises(ValueError):
            self.op("check-window", snapshot=snapshot)

    def test_missing_reload_allows_a_timely_partial_return_at_600(self):
        self.start(reload=False)
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        self.op("skip", status="not_attempted")
        self.after(555)
        self.demo.issue()
        self.demo.submit()
        self.assertEqual(self.demo.now, self.started+600)
        self.after(615)
        self.demo.accept()
        visit = self.finish()
        self.assertEqual(visit["status"], "accepted")
        self.assertEqual(visit["band"], "300–600")

    def test_late_winning_receipt_survives_a_timely_issue_and_revocation(self):
        self.start()
        self.after(600)
        self.demo.issue()
        self.assertEqual(self.op("status")["ticket_remaining_seconds"], 900)
        self.demo.submit()
        self.op("uncertain")
        status = self.op("status")
        self.assertEqual(status["ticket_remaining_seconds"], 855)
        self.assertTrue(status["blocked"])
        self.assertNotIn("missed_window", " ".join(status["recovery"]))
        self.demo.sql("revoke")
        self.demo.accept(delivery="lost")
        visit = self.finish()
        self.assertEqual(visit["status"], "off_window")
        self.assertTrue(visit["attempted"])

    def test_hold_after_issue_and_again_at_reveal_without_dropping_the_ticket(self):
        self.start()
        self.after(599)
        self.op("issue")
        self.demo.sql("issue")
        self.after(601)
        with self.assertRaises(ValueError):
            self.op("sql", kind="issue")
        status = self.op("verify-issue", snapshot=self.demo.snapshot())
        self.assertTrue(status["blocked"])
        self.assertEqual(status["return_window"]["state"], "closed")
        guidance = " ".join(status["recovery"])
        self.assertNotIn("missed_window", guidance)
        self.assertNotIn("reveal", guidance)
        self.assertIn("revoke", guidance)
        with patch("ops.v6.ledger._display") as display, self.assertRaises(ValueError):
            self.op("reveal")
        display.assert_not_called()
        with self.assertRaises(ValueError):
            self.op("skip", status="missed_window")
        self.demo.sql("revoke")
        with self.assertRaises(ValueError):
            self.op("reconcile", snapshot=self.demo.snapshot(), status="missed_window")
        self.op("reconcile", snapshot=self.demo.snapshot(), status="cancelled", attempted=False)
        self.assertEqual(self.finish()["status"], "cancelled")

    def test_ticket_expires_mid_visit_without_erasing_a_signed_return(self):
        self.start()
        self.after(40)
        self.demo.issue()
        self.demo.submit()
        status = self.after(940)
        self.assertEqual(status["ticket_remaining_seconds"], 0)
        self.assertTrue(status["blocked"])
        self.assertFalse(status["expired"])
        self.assertIn("Expired ticket", " ".join(status["recovery"]))
        self.demo.accept()
        self.assertEqual(self.finish()["status"], "accepted")

    def test_restart_and_early_reveal(self):
        self.start()
        self.after(29)
        self.demo.issue()
        with patch("ops.v6.ledger._display") as display:
            with self.assertRaises(ValueError):
                self.op("reveal")
            display.assert_not_called()
            self.after(30)
            self.op("reveal")
            display.assert_called_once()
        result = subprocess.run([sys.executable, "-m", "ops.v6", "status"], capture_output=True,
                                env=dict(os.environ, FIELDBOOK_V6_HOME=str(self.home)), check=True)
        status = json.loads(result.stdout)
        self.assertEqual(status["return_window"]["state"], "open")
        self.assertEqual(status["return_window"]["verified_elapsed_seconds"], 29)
        self.assertNotIn(str(self.started), result.stdout.decode())

    def test_verified_late_reload_audit_already_proves_the_miss(self):
        self.start(reload=False)
        self.demo.issue()
        self.demo.submit()
        self.after(601)
        self.demo.accept()
        status = self.op("status")
        self.assertEqual(status["return_window"]["state"], "closed")
        self.assertTrue(status["blocked"])
        with self.assertRaises(ValueError):
            self.op("issue")
        self.op("skip", status="missed_window")
        self.assertFalse(self.finish()["attempted"])

    def test_display_includes_only_the_remaining_fraction_of_second_600(self):
        self.start()
        self.after(590)
        self.demo.issue()
        self.after(600)
        from ops.v6.ledger import operate
        now = self.demo.now
        with patch("ops.v6.ledger.open", mock_open()), \
                patch("ops.v6.ledger.time.time", side_effect=[now, now+0.75, now+1]), \
                patch("ops.v6.ledger.select.select", return_value=([], [], [])) as wait:
            status = operate(self.home, "reveal", {})
            self.assertEqual(wait.call_args.args[-1], 0.25)
            self.assertTrue(status["blocked"])
        self.assertTrue(self.after(600)["blocked"])
        with patch("ops.v6.ledger._display") as display, self.assertRaises(ValueError):
            self.op("reveal")
        display.assert_not_called()

    def test_expired_unused_private_ticket_has_no_replacement(self):
        self.start()
        self.after(30)
        self.demo.issue()
        self.after(930)
        self.demo.sql("revoke")
        status = self.op("reconcile", snapshot=self.demo.snapshot(), status="expired_unused", not_started=True)
        self.assertIsNone(status["next"])
        self.assertIsNone(status["return_window"])
        self.assertEqual(self.read()["issues"][-1]["state"], "expired_unused")
        with self.assertRaises(ValueError):
            self.op("issue")
        visit = self.finish()
        self.assertEqual(visit["status"], "expired")
        self.assertIs(visit["issued"], True)
        self.assertFalse(visit["attempted"])

    def test_expired_ticket_is_not_transferred(self):
        self.op("issue")
        self.demo.now += 900
        with self.assertRaises(ValueError):
            self.op("sql", kind="issue")
        self.demo.sql("revoke")
        self.op("reconcile", snapshot=self.demo.snapshot(), status="expired_unused", not_started=True)
        self.demo.issue()

    def test_expired_start_ticket_not_offered_at_the_terminal(self):
        self.demo.issue()
        self.demo.now += 900
        with patch("ops.v6.ledger._display") as display, self.assertRaises(ValueError):
            self.op("reveal")
        display.assert_not_called()

    def test_timing_state_erased_on_withdrawal(self):
        self.start()
        self.assertTrue("return_clock" in self.read())
        self.assertIsNone(self.op("withdraw", slot="B01")["return_window"])
        self.assertFalse("return_clock" in self.read())

    def test_timing_state_erased_on_retirement(self):
        self.start()
        self.assertIsNone(self.op("retire")["return_window"])
        self.assertFalse("return_clock" in self.read())
