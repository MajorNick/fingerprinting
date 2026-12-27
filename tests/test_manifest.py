"""Synthetic contract checks. No browser, external data, or matching required."""

import csv
import json
import unittest
from collections import Counter
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from study.manifest import Manifest, Slot, validate_roster
from study.types import Decision, Group, Observation, Reference, parse_observation

ROOT = Path(__file__).resolve().parents[1]


def payload():
    return {
        "version": 1,
        "groups": [
            {"status": "available", "token": digit * 64} for digit in "12345"
        ],
    }


class ObservationTests(unittest.TestCase):
    def test_answer_fields_rejected(self):
        for name in ("slot", "userId", "ticket", "ip", "mode", "ref_id", "time", "extra"):
            for location in ("observation", "available", "missing"):
                with self.subTest(name=name, location=location):
                    obj = payload()
                    obj["groups"][4] = {"status": "skipped"}
                    target = {
                        "observation": obj,
                        "available": obj["groups"][0],
                        "missing": obj["groups"][4],
                    }[location]
                    target[name] = "synthetic"
                    with self.assertRaises(ValueError):
                        parse_observation(obj)

    def test_preserves_positional_groups_without_retaining_mutable_inputs(self):
        obj = payload()
        observation = parse_observation(obj)
        obj["groups"][0]["token"] = "a" * 64
        obj["groups"].reverse()
        self.assertEqual(observation.version, 1)
        self.assertEqual(
            tuple(g.token for g in observation.groups),
            ("1" * 64, "2" * 64, "3" * 64, "4" * 64, "5" * 64),
        )
        with self.assertRaises(FrozenInstanceError):
            observation.groups[0].token = "b" * 64
        with self.assertRaises(TypeError):
            observation.groups[0] = Group("error")

    def test_every_missing_status_survives_without_a_token(self):
        for status in ("absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error"):
            with self.subTest(status=status):
                obj = {"version": 1, "groups": [{"status": status}] * 5}
                observation = parse_observation(obj)
                self.assertEqual(len(observation.groups), 5)
                for group in observation.groups:
                    self.assertEqual(group.status, status)
                    self.assertIsNone(group.token)

    def test_rejects_unknown_version_or_wrong_group_count_and_shape(self):
        groups = payload()["groups"]
        for obj in (
            None, [], {}, {"groups": groups}, {"version": 1},
            *({**payload(), "version": v} for v in (True, 1.0, 2, "1", None)),
            *({"version": 1, "groups": g} for g in (
                groups[:4], groups * 2, tuple(groups), {}, None, "12345"
            )),
        ):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                parse_observation(obj)

    def test_missing_tokens_malformed_tokens_and_unknown_statuses_are_rejected(self):
        for group in (
            None, [], {}, {"token": "a" * 64}, {"status": "available"},
            {"status": "other"}, {"status": []}, {"status": "absent", "token": None},
            {"status": "skipped", "token": "a" * 64},
            *({"status": "available", "token": t} for t in (
                None, 1, [], "", "a" * 63, "a" * 65, "A" * 64, "g" * 64, "a" * 64 + "\n"
            )),
        ):
            with self.subTest(group=group):
                obj = payload()
                obj["groups"][2] = group
                with self.assertRaises(ValueError):
                    parse_observation(obj)

    def test_direct_construction_cannot_bypass_observation_boundary(self):
        group = Group("blocked")
        with self.assertRaises(ValueError):
            Group("error", "a" * 64)
        with self.assertRaises(ValueError):
            Group("available", "not-a-token")
        with self.assertRaises(ValueError):
            Observation(True, (group,) * 5)
        with self.assertRaises(ValueError):
            Observation(1, (group,) * 4)
        with self.assertRaises(ValueError):
            Observation(1, [group] * 5)
        with self.assertRaises(ValueError):
            Observation(1, ({"slot": "synthetic"},) * 5)
        with self.assertRaises(ValueError):
            Reference("synthetic", {"slot": "synthetic"})

    def test_twins_remain_two_immutable_references(self):
        records = json.loads((ROOT / "fixtures/twins.json").read_text())
        refs = [
            Reference(record["ref_id"], parse_observation(record["observation"]))
            for record in records
        ]
        self.assertEqual(len(refs), 3)
        self.assertEqual(len({ref.ref_id for ref in refs}), 3)
        self.assertEqual(refs[0].observation, refs[1].observation)
        self.assertNotEqual(refs[0].observation.groups[:4], refs[2].observation.groups[:4])
        with self.assertRaises(FrozenInstanceError):
            refs[0].observation = refs[2].observation

    def test_unknown_decision_cannot_be_reassigned(self):
        decision = Decision(None, "missing")
        with self.assertRaises(FrozenInstanceError):
            decision.ref_id = "synthetic"

    def test_records_reject_blank_ids_and_mutable_metadata(self):
        observation = parse_observation(payload())
        for bad_id in ("", " ", {"slot": "synthetic"}):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValueError):
                    Reference(bad_id, observation)
                with self.assertRaises(ValueError):
                    Decision(bad_id, "synthetic")
        with self.assertRaises(ValueError):
            Decision(None, [])
        with self.assertRaises(ValueError):
            Decision(None, "synthetic", score={})
        with self.assertRaises(ValueError):
            Decision(None, "synthetic", gap=float("nan"))


class RosterTests(unittest.TestCase):
    def setUp(self):
        self.anchor = Slot(
            visit_id="v1", unit_id="u1", device_id="d1", household_id="h1",
            split="fit", platform="iOS Safari", role="normal",
        )
        self.other = replace(
            self.anchor, visit_id="v2", unit_id="u2", device_id="d2", household_id="h2",
        )
        self.query = replace(
            self.anchor, visit_id="v3", network="same", checkpoint="5-30 min",
        )
        self.unseen = replace(self.other, role="unseen", checkpoint="5-30 min")

    def test_partition_integrity(self):
        for name, rows in {
            "household crosses split": [
                self.anchor, replace(self.other, split="blind", household_id="h1"),
            ],
            "device crosses split": [
                self.anchor, replace(self.other, split="tuning", device_id="d1"),
            ],
            "challenge household in main pool": [
                self.anchor, replace(self.other, split="challenge", household_id="h1"),
            ],
            "enrolled unit in U": [
                self.anchor, replace(self.unseen, unit_id="u1", device_id="d1", household_id="h1"),
            ],
            "U device enrolled as another installation": [
                self.anchor, replace(self.unseen, device_id="d1", household_id="h1"),
            ],
            "duplicate visit ID": [self.anchor, replace(self.other, visit_id="v1")],
            "duplicate scheduled return": [
                self.anchor, self.query, replace(self.query, visit_id="v4"),
            ],
            "two anchors": [self.anchor, replace(self.anchor, visit_id="v4")],
            "different arms": [
                self.anchor, replace(self.anchor, visit_id="v4", role="private"),
            ],
            "repeated U at another checkpoint": [
                self.unseen, replace(self.unseen, visit_id="v4", checkpoint="7d +/-1d"),
            ],
            "orphan return": [self.query],
        }.items():
            for order in (rows, rows[::-1]):
                with self.subTest(name=name, order=order), self.assertRaises(ValueError):
                    validate_roster(order)

    def test_unit_cannot_change_labels_between_visits(self):
        for name, value in (
            ("split", "blind"), ("role", "private"), ("device_id", "d2"),
            ("household_id", "h2"), ("platform", "Android Chrome"),
        ):
            with self.subTest(field=name), self.assertRaises(ValueError):
                validate_roster([self.anchor, replace(self.query, **{name: value})])

    def test_invalid_schedule_cannot_invent_a_network_for_u_or_drop_a_label(self):
        for row, changes in (
            (self.unseen, {"network": "same"}),
            (self.unseen, {"checkpoint": None}),
            (self.query, {"network": "other"}),
            (self.query, {"network": None}),
            (self.query, {"checkpoint": None}),
            (self.query, {"checkpoint": "tomorrow"}),
            (self.anchor, {"role": "other"}),
            (self.anchor, {"split": "other"}),
            (self.anchor, {"platform": "other"}),
            (self.anchor, {"platform": "Desktop Firefox"}),
            (self.anchor, {"firefox_os": "Windows"}),
            (self.anchor, {"device_id": ""}),
            (self.anchor, {"unit_id": None}),
            (self.anchor, {"household_id": " "}),
            (self.anchor, {"visit_id": []}),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                prefix = [self.anchor] if row is self.query else []
                validate_roster(prefix + [replace(row, **changes)])

    def test_distinct_cells_on_one_unit_and_same_split_household_are_allowed(self):
        rows = [
            self.query,
            replace(self.query, visit_id="v4", network="changed"),
            replace(self.query, visit_id="v5", checkpoint="24h +/-4h"),
            replace(self.query, visit_id="v6", checkpoint="7d +/-1d"),
            replace(self.query, visit_id="v7", checkpoint="30d +/-3d"),
            self.anchor,
            replace(self.other, household_id="h1"),
        ]
        manifest = validate_roster(rows)
        rows.clear()
        self.assertEqual(len(manifest.rows), 7)
        self.assertEqual([row.case for row in manifest.rows[:2]], ["N-S", "N-C"])
        with self.assertRaises(TypeError):
            manifest.rows[0] = self.other
        with self.assertRaises(FrozenInstanceError):
            manifest.rows[0].split = "blind"

    def test_pilot_template_expands_to_all_140_individual_visits(self):
        visits = []
        with (ROOT / "docs/research/pilot-roster.csv").open(newline="") as template:
            for row in csv.DictReader(template):
                unit = row["slot"]
                first = Slot(
                    visit_id=f"{unit}-0", unit_id=unit, device_id=f"d-{unit}",
                    household_id=f"h-{unit}", split="pilot", platform=row["platform"],
                    role=row["role"], firefox_os=row["desktop_Firefox_OS"] or None,
                    checkpoint="5-30 min" if row["role"] == "unseen" else None,
                )
                visits.append(first)
                if row["role"] != "unseen":
                    for i, key in enumerate(("first_return", "second_return"), 1):
                        visits.append(replace(
                            first, visit_id=f"{unit}-{i}", network=row[key], checkpoint="5-30 min",
                        ))
        manifest = validate_roster(visits)
        self.assertEqual(len(manifest.rows), 140)
        self.assertEqual(
            Counter(row.case for row in manifest.rows),
            {None: 40, "N-S": 20, "N-C": 20, "P-S": 20, "P-C": 20, "U": 20},
        )

    def test_rows_require_coordinator_slots(self):
        with self.assertRaises(ValueError):
            validate_roster([parse_observation(payload())])

    def test_direct_construction_cannot_bypass_schedule_validation(self):
        for invalid in ([self.anchor], (self.anchor, self.anchor), (self.query,)):
            with self.subTest(rows=invalid), self.assertRaises(ValueError):
                Manifest(invalid)

    def test_one_physical_device_cannot_supply_multiple_main_units(self):
        for role in ("normal", "private"):
            second = replace(self.other, device_id="d1", household_id="h1", role=role)
            with self.subTest(role=role), self.assertRaises(ValueError):
                validate_roster([self.anchor, second])

    def test_shared_device_only_for_challenge_installations_and_never_u(self):
        first = replace(self.anchor, split="challenge")
        second = replace(self.other, device_id="d1", household_id="h1", split="challenge")
        self.assertEqual(validate_roster([first, second]).rows, (first, second))
        with self.assertRaises(ValueError):
            validate_roster([first, replace(second, role="unseen", checkpoint="5-30 min")])
