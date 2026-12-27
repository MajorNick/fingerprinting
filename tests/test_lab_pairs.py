"""Check the operator's shipped pair query against synthetic in-memory visits."""

from itertools import product
import json
from pathlib import Path
import sqlite3
import unittest


ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("available", "absent", "skipped", "blocked", "unsupported", "unstable", "error", "timeout")
MARKERS = ("fresh", "present", "unverified")
ADDRESS = {"same": "1" * 64, "diff": "2" * 64, "unverified": None}


def observation(drawing_status, changed):
    # Skip applies only to the optional drawing. The other groups always
    # include a known agreement, difference and unavailable comparison.
    groups = [{"status": "available", "token": "4" * 64},
              {"status": "available", "token": ("6" if changed else "5") * 64},
              {"status": "timeout"}, {"status": "available", "token": "7" * 64}]
    drawing = {"status": drawing_status}
    if drawing_status == "available":
        drawing["token"] = ("9" if changed else "8") * 64
    return json.dumps({"version": 1, "groups": [*groups, drawing]})


class LabPairTests(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript((ROOT / "worker/migrations/0001.sql").read_text())
        self.pair = (ROOT / "ops/lab-codes/pair.sql").read_text()

    def visit(self, key, status, changed, seconds, marker, address, operator="3" * 64):
        receipt = key * 32
        self.db.execute("INSERT INTO tickets VALUES(?,0,3600)", (key * 64,))
        self.db.execute("INSERT INTO redemptions VALUES(?,?)", (key * 64, receipt))
        self.db.execute("INSERT INTO evidence VALUES(?,?)", (receipt, observation(status, changed)))
        # The Worker omits both tags if the address cannot be verified.
        self.db.execute("INSERT INTO quality VALUES(?,?,?,?,?)",
                        (receipt, seconds, marker, address, operator if address is not None else None))
        self.db.execute("INSERT INTO consents VALUES(?, 'study-v1', ?)", (receipt, status != "skipped"))

    def compare(self, first, second):
        sql = self.pair.replace("FIRST_DIGEST", first * 64).replace("SECOND_DIGEST", second * 64)
        return self.db.execute(sql).fetchall()

    def test_unknown_start_address_leaves_both_network_relations_unverified(self):
        self.visit("a", "available", False, 100, "fresh", None)
        self.visit("b", "available", False, 400, "fresh", ADDRESS["same"])
        self.assertEqual(self.compare("a", "b")[0][2:4], ("unverified", "unverified"))

    def test_verified_address_can_have_a_missing_or_different_operator(self):
        self.visit("a", "available", False, 100, "fresh", ADDRESS["same"])
        self.visit("b", "available", False, 400, "fresh", ADDRESS["diff"], operator=None)
        self.visit("c", "available", False, 400, "fresh", ADDRESS["same"], operator="d" * 64)
        self.assertEqual(self.compare("a", "b")[0][2:4], ("diff", "unverified"))
        self.assertEqual(self.compare("a", "c")[0][2:4], ("same", "diff"))

    def test_sql_compares_tags_independently_even_for_a_malformed_row(self):
        self.visit("a", "available", False, 100, "fresh", ADDRESS["same"])
        self.visit("b", "available", False, 400, "fresh", ADDRESS["same"])
        # Deliberately break the Worker invariant in this in-memory database only.
        self.db.execute("UPDATE quality SET address_tag = NULL WHERE receipt = ?", ("b" * 32,))
        self.assertEqual(self.compare("a", "b")[0][2:4], ("unverified", "same"))

    def test_drawing_statuses_and_visit_controls(self):
        cases = product(STATUSES, STATUSES, (False, True), ADDRESS.items(), MARKERS)
        for left, right, changed, (edge, address), marker in cases:
            with self.subTest(left=left, right=right, changed=changed, edge=edge, marker=marker):
                self.visit("a", left, False, 100, "fresh", ADDRESS["same"])
                self.visit("b", right, changed, 400, marker, address)
                different = "diff" if changed else "same"
                drawing = different if left == right == "available" else "unpaired"
                operator = "unverified" if edge == "unverified" else "same"
                expected = (300, marker, edge, operator, "same", different, "unpaired", "same", drawing)
                self.assertEqual(self.compare("a", "b"), [expected])
                self.assertEqual(self.compare("b", "a"), [])
                self.assertEqual(self.compare("a", "a"), [])
                self.db.execute("DELETE FROM consents WHERE receipt=?", ("b" * 32,))
                self.assertEqual(self.compare("a", "b"), [])
                self.db.execute("DELETE FROM tickets")
                for table in ("redemptions", "evidence", "quality", "consents"):
                    self.assertIsNone(self.db.execute(f"SELECT 1 FROM {table}").fetchone())
