"""Exercise the two live rehearsal origins with artificial visits only."""

import http.client
import json
import signal
import subprocess
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from tests.test_lifecycle import send

ROOT = Path(__file__).resolve().parents[1]


def request(origin, path, data=None, **headers):
    conn = http.client.HTTPConnection("127.0.0.1", urlsplit(origin).port, timeout=10)
    try:
        if data is None:
            conn.request("GET", path, headers=headers)
        else:
            headers.setdefault("Origin", origin)
            headers.setdefault("Content-Type", "application/json")
            conn.request("POST", path, json.dumps(data), headers)
        response = conn.getresponse()
        return response.status, response.headers, response.read()
    finally:
        conn.close()


class DashboardTests(unittest.TestCase):
    def start(self):
        self.assertTrue((ROOT / "start-study").is_file(), "missing rehearsal launcher")
        process = subprocess.Popen(
            ["./start-study"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop, process)
        operator = process.stdout.readline().strip()
        participant = process.stdout.readline().strip()
        self.assertRegex(operator, r"^Operator: http://127\.0\.0\.1:\d+$")
        self.assertRegex(participant, r"^Participant: http://127\.0\.0\.1:\d+$")
        self.operator = operator.split()[1]
        self.participant = participant.split()[1]
        self.assertNotEqual(self.operator, self.participant)
        return process

    def stop(self, process):
        if process.poll() is None:
            process.terminate()
        out, errors = process.communicate(timeout=20)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(errors, "")
        self.assertNotIn("P01", out)

    def action(self, action, expected=200, **fields):
        status, headers, body = request(self.operator, "/api/" + action, fields)
        self.assertEqual(status, expected, action)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIsNone(headers["Set-Cookie"])
        self.assertIsNone(headers["Access-Control-Allow-Origin"])
        reply = json.loads(body)
        if expected == 200:
            self.assertEqual(reply["participant"], self.participant)
        else:
            self.assertEqual(list(reply), ["error"])
            self.assertNotIn(b"P01", body)
        return reply

    def test_interrupts_stop_both_origins_without_logging_user_data(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(sig=sig):
                process = self.start()
                code = self.action("reveal", visit="P01-0")["code"]
                process.send_signal(sig)
                out, errors = process.communicate(timeout=20)
                self.assertEqual(process.returncode, 0)
                self.assertNotIn(code, out + errors)
                for origin in (self.operator, self.participant):
                    with self.assertRaises(ConnectionRefusedError):
                        request(origin, "/")

    def test_only_operator_origin_can_read_or_change_local_state(self):
        self.start()
        status, headers, _ = request(self.operator, "/")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIsNone(headers["Set-Cookie"])
        self.assertEqual(request(self.participant, "/api/state", {})[0], 404)
        self.assertEqual(request(self.operator, "/v1/visits", {})[0], 404)
        self.assertEqual(request(self.operator, "/api/state")[0], 404)
        for headers in ({"Origin": self.participant}, {"Origin": "null"},
                        {"Host": urlsplit(self.participant).netloc},
                        {"Content-Type": "text/plain"}):
            status, headers, _ = request(
                self.operator, "/api/withdraw", {"slot": "P01", "confirm": True}, **headers,
            )
            self.assertEqual(status, 403)
            self.assertIsNone(headers["Access-Control-Allow-Origin"])
        self.action("withdraw", 409, slot="P01")
        self.action("withdraw", 409, slot="P01", confirm=1)
        state = self.action("state")["state"]
        self.assertEqual(state["counts"], {
            "planned": 140, "pending": 140, "received": 0, "checked": 0,
            "unusable": 0, "withdrawn": 0, "lost": 0, "attempted": 0,
        })
        self.assertEqual(len(state["slots"]), 60)

    def test_receipt_alone_cannot_finalize_or_reveal_another_code(self):
        self.start()
        self.action("reveal", 409, visit="P01-1")
        ticket = self.action("reveal", visit="P01-0")["code"]
        self.assertNotIn(ticket, json.dumps(self.action("state")))
        status, receipt = send(self.participant, ticket)
        self.assertEqual(status, 201)
        # Refresh is read-only. An explicit sync is the reconciliation step.
        self.assertEqual(self.action("state")["state"]["counts"]["received"], 0)
        state = self.action("sync")["state"]
        self.assertEqual(state["counts"]["received"], 1)
        self.assertEqual(state["slots"][0]["visits"][0]["receipt"], receipt)
        self.assertNotIn(ticket, json.dumps(state))
        self.assertNotIn("observation", json.dumps(state))
        self.action("reveal", 409, visit="P01-0")
        review = dict(visit="P01-0", receipt=receipt, matched=True,
                      checks={"device": True, "mode": True, "profile": True})
        for invalid in ({"matched": False}, {"receipt": "0" * 32}, {"notes": "unused"},
                        {"checks": {"device": False, "mode": True, "profile": True}}):
            self.action("review", 409, **(review | invalid))
        self.assertEqual(self.action("review", **review)["state"]["counts"]["checked"], 1)
        self.action("review", 409, **review)
        self.action("mark", 409, visit="P01-0", reason="wrong_mode", receipt=receipt)

    def test_stale_pending_decision_cannot_destroy_a_receipt(self):
        self.start()
        ticket = self.action("reveal", visit="P01-0")["code"]
        status, receipt = send(self.participant, ticket)
        self.assertEqual(status, 201)
        self.action("mark", 409, visit="P01-0", reason="interrupted", receipt=None)
        state = self.action("state")["state"]
        self.assertEqual(state["counts"]["received"], 1)
        state = self.action("mark", visit="P01-0", reason="wrong_mode", receipt=receipt)["state"]
        visit = state["slots"][0]["visits"][0]
        self.assertEqual((visit["status"], visit["reason"]), ("deviation", "wrong_mode"))
        self.assertEqual(state["counts"]["unusable"], 1)
        ticket = self.action("reveal", visit="P01-1")["code"]
        for _ in range(2):
            state = self.action("withdraw", slot="P01", confirm=True)["state"]
            self.assertEqual(state["counts"]["withdrawn"], 3)
            self.assertEqual(state["counts"]["unusable"], 0)
            self.assertEqual(state["counts"]["attempted"], 0)
            self.assertNotIn(receipt, json.dumps(state))
            self.assertNotIn(ticket, json.dumps(state))
        self.assertNotEqual(send(self.participant, ticket)[0], 201)
