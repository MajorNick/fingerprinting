"""Check the actual release schedule independently of the synthetic report fixtures."""

import csv
import hashlib
from pathlib import Path
import unittest


DOCS = Path(__file__).resolve().parents[1] / "docs"
SCHEDULE = DOCS / "study/cloud-pilot/schedule.csv"
ROSTER = DOCS / "research/pilot-roster.csv"
ORIGINAL = "25b6b0efe10534ab6e54b8f74d2a6baa37ae01f0f00b859d476dbe9d59be2ae7"


class CloudScheduleTests(unittest.TestCase):
    def test_precollection_schedule_unchanged(self):
        # Two exchanges can preserve all marginal totals yet change both assignments.
        content = SCHEDULE.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(content).hexdigest(), ORIGINAL)

    def test_every_cloud_assignment_corresponds_to_its_field_slot(self):
        with SCHEDULE.open(encoding="utf-8", newline="") as source:
            bookings = list(csv.DictReader(source))
        with ROSTER.open(encoding="utf-8", newline="") as source:
            slots = list(csv.DictReader(source))
        self.assertEqual(len(bookings), 60)
        self.assertEqual(len(slots), 60)
        for booking, slot in zip(bookings, slots, strict=True):
            with self.subTest(case=booking["case"]):
                self.assertEqual(slot["slot"], "P" + booking["case"][1:])
                self.assertEqual(booking["platform"], slot["platform"])
                if booking["platform"] == "Desktop Firefox":
                    self.assertEqual(booking["os"].split()[0], slot["desktop_Firefox_OS"])
                role = "standalone" if slot["role"] == "unseen" else slot["role"]
                self.assertEqual(booking["start"], role)
                self.assertEqual(booking["planned_r1"], slot["first_return"])
                self.assertEqual(booking["planned_r2"], slot["second_return"])
                self.assertEqual(booking["visits"], slot["planned_visits"])
