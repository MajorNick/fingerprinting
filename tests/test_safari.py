"""Safari agreement and protocol evidence, without individual report rows."""

from contextlib import chdir
import csv
import json
from pathlib import Path
from shutil import copy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from ops import cloud_review, mobile_rollout, safari


def command(*args, data=None):
    return subprocess.run([sys.executable, "-m", "ops.safari", *args], input=data,
                          text=True, capture_output=True)


class SafariHistory(unittest.TestCase):
    def test_six_published_rows_and_second_returns_remain_separate(self):
        result = command()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotRegex(result.stdout, r'\b[BM]\d\d\b|https?://|[0-9a-f]{32}|iPhone|Desktop')
        rows = json.loads(result.stdout)["rows"]
        self.assertEqual(len(rows), 24)
        expected = {
            # n, five, four, three, display differences, drawing differences
            ("earlier", "iOS", "normal"): (4, 0, 1, 4, 3, 4),
            ("earlier", "iOS", "private"): (4, 1, 4, 4, 0, 3),
            ("earlier", "macOS", "normal"): (4, 0, 0, 4, 4, 4),
            ("earlier", "macOS", "private"): (4, 0, 4, 4, 0, 4),
            ("v2", "iOS", "normal"): (2, 1, 1, 2, 1, 1),
            ("v2", "iOS", "private"): (2, 1, 2, 2, 0, 1),
        }
        for step in ("r1", "r2"):
            selected = [r for r in rows if r["step"] == step and not r["fresh_only"]]
            self.assertEqual(len(selected), 6)
            self.assertEqual({
                (r["cohort"], r["platform"], r["start"]):
                    (r["n"], r["five"], r["four"], r["three"], r["display_diff"], r["drawing_diff"])
                for r in selected
            }, expected)

    def test_fresh_starts_only_excludes_the_marker_exception_in_each_cohort(self):
        rows = safari.report()["rows"]
        for step in ("r1", "r2"):
            fresh = [r for r in rows if r["fresh_only"] and r["step"] == step]
            self.assertEqual(len(fresh), 6)
            self.assertEqual({
                (r["cohort"], r["platform"], r["start"]): (r["n"], r["five"], r["four"], r["three"])
                for r in fresh
            }, {
                ("earlier", "iOS", "normal"): (3, 0, 1, 3),
                ("earlier", "iOS", "private"): (4, 1, 4, 4),
                ("earlier", "macOS", "normal"): (4, 0, 0, 4),
                ("earlier", "macOS", "private"): (4, 0, 4, 4),
                ("v2", "iOS", "normal"): (1, 0, 0, 1),
                ("v2", "iOS", "private"): (2, 1, 2, 2),
            })

    def test_planned_switches_do_not_populate_unmeasured_address_cells(self):
        empty = dict(n=0, five=0, four=0, three=0, incomplete=0, display_diff=0, drawing_diff=0)
        for row in safari.report()["rows"]:
            self.assertEqual(row["incomplete"], 0)
            self.assertEqual(row["address"], {"same": {k: row[k] for k in empty},
                                              "diff": empty, "unverified": empty})

    def copied_history(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        for folder in (cloud_review.FOLDER, mobile_rollout.FOLDER):
            (root / folder).mkdir(parents=True)
            for filename in ("schedule.csv", "sessions.csv", "visits.csv"):
                copy(folder / filename, root / folder)
        self.enterContext(chdir(root))

    def test_partial_history_or_changed_mobile_schedule_is_rejected(self):
        self.copied_history()
        for folder, filename in ((cloud_review.FOLDER, "sessions.csv"),
                                 (mobile_rollout.FOLDER, "schedule.csv")):
            path = folder / filename
            original = path.read_bytes()
            path.write_bytes(b"".join(original.splitlines(keepends=True)[:-1]))
            with self.subTest(folder=folder), self.assertRaises(cloud_review.InvalidLog):
                safari.report()
            path.write_bytes(original)

    def test_missing_is_neither_same_nor_different_and_stays_in_denominator(self):
        self.copied_history()
        path = cloud_review.FOLDER / "visits.csv"
        with path.open(newline="") as source:
            visits = list(csv.DictReader(source))
        for row in visits:
            if row["case"] == "B01" and row["step"] == "r2":
                row.update(address="diff", display="blocked", display_pair="unpaired",
                           drawing="timeout", drawing_pair="unpaired")
            if row["case"] == "B02" and row["step"] == "r2":
                row.update(address="unverified", operator="unverified", region="absent", region_pair="unpaired")
        with path.open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=cloud_review.HEADERS["visits"])
            writer.writeheader()
            writer.writerows(visits)
        first, second = [r for r in safari.report()["rows"] if r["cohort"] == "earlier"
                         and r["platform"] == "iOS" and r["start"] == "normal" and not r["fresh_only"]]
        self.assertEqual((first["incomplete"], first["three"]), (0, 4))
        self.assertEqual((second["n"], second["incomplete"], second["three"]), (4, 2, 3))
        self.assertEqual(second["address"]["diff"], dict(n=1, five=0, four=0, three=1,
                                                         incomplete=1, display_diff=0, drawing_diff=0))
        self.assertEqual(second["address"]["unverified"]["three"], 0)
        self.assertEqual(second["address"]["unverified"]["n"], 1)


def sequence(number=72109, *, changed_first=False):
    """Fabricated proof from two private returns, both relative to the same start."""
    same = dict(status="completed", native="yes", prior_closed="yes", marker="fresh",
                restart=False, continuity="verified", intervention="original", edge="same", net="same")
    changed = dict(same, intervention="switched", edge="diff")
    first, second = (changed, same) if changed_first else (same, changed)
    return dict(anchor=number, platform="iOS", start="normal", native="yes", prior_closed="na",
                marker="fresh", order="changed-first" if changed_first else "same-first",
                attempts=[dict(first, step="r1", elapsed_s=300), dict(second, step="r2", elapsed_s=1800)])


class NetworkChecks(unittest.TestCase):
    def test_summary_combines_orders_but_separates_assigned_conditions_and_observed_changes(self):
        good = sequence()
        other_order = sequence(72110, changed_first=True)
        other_order["attempts"][0].update(intervention="unverified")
        other_order["attempts"][1].update(edge="diff")
        private = dict(sequence(72111), start="private", prior_closed="yes")
        private["attempts"][0].update(status="failed", edge="unverified", net="unverified")
        private["attempts"][1].update(edge="same")
        mac = dict(sequence(72112, changed_first=True), platform="macOS", start="private", prior_closed="yes")
        data = json.dumps({"anchors": [other_order, private, mac, good]})
        result = command("--adjudicate", "--summary", data=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotRegex(result.stdout, r"721\d\d|1800|elapsed_s|marker|continuity|accuracy|%")
        self.assertIn("coverage", result.stdout.lower())
        self.assertIn("Verified/scheduled Unverified Deviations Failed Observed changes", result.stdout)
        rows = [line.split() for line in result.stdout.splitlines() if line.startswith(("iOS ", "macOS "))]
        self.assertEqual(rows, [
            ["iOS", "N-S", "1/2", "0", "1", "0", "1"],
            ["iOS", "N-C", "1/2", "1", "0", "0", "2"],
            ["iOS", "P-S", "0/1", "0", "0", "1", "0"],
            ["iOS", "P-C", "0/1", "0", "1", "0", "0"],
            ["macOS", "N-S", "unmeasured", "-", "-", "-", "-"],
            ["macOS", "N-C", "unmeasured", "-", "-", "-", "-"],
            ["macOS", "P-S", "1/1", "0", "0", "0", "0"],
            ["macOS", "P-C", "1/1", "0", "0", "0", "1"],
        ])
        # Without the flag the machine-readable output still retains individual steps.
        full = json.loads(command("--adjudicate", data=data).stdout)
        self.assertEqual((full["anchors"], len(full["rows"])), (4, 8))
        self.assertEqual({r["step"] for r in full["rows"]}, {"r1", "r2"})

    def test_summary_rejects_a_bad_batch_without_partial_output_or_input_echo(self):
        for args, data in (
            (("--summary",), {"anchors": [sequence()]}),
            (("--adjudicate", "--summary"), {"anchors": [sequence(), sequence()]}),
            (("--adjudicate", "--summary"), {"anchors": [sequence(), {"raw": "sensitive"}]}),
        ):
            with self.subTest(args=args):
                result = command(*args, data=json.dumps(data))
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotRegex(result.stderr, "sensitive|72109|Traceback")

    def test_supervised_both_orders_use_the_original_anchor_and_include_timing_boundaries(self):
        normal = sequence()
        private = dict(sequence(72110, changed_first=True), platform="macOS",
                       start="private", prior_closed="yes")
        result = command("--adjudicate", data=json.dumps({"anchors": [normal, private]}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotRegex(result.stdout, r'72109|72110|elapsed_s|1800|marker|native|continuity')
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["anchors"], 2)
        self.assertEqual(len(report["rows"]), 4)
        self.assertEqual({
            (r["platform"], r["start"], r["step"], r["planned"]): r["verified"]
            for r in report["rows"]
        }, {
            ("iOS", "normal", "r1", "same"): 1,
            ("iOS", "normal", "r2", "diff"): 1,
            ("macOS", "private", "r1", "diff"): 1,
            ("macOS", "private", "r2", "same"): 1,
        })

    def test_broken_or_duplicate_json_and_unrecognized_inputs_are_rejected_without_echo(self):
        duplicate = json.dumps({"anchors": [sequence()]}).replace('"edge":', '"edge":"sensitive","edge":')
        for data in ('{"anchors": }', duplicate,
                     '{"anchors":[]}', '{"anchors":[{"raw":"sensitive"}]}'):
            with self.subTest(data=data):
                result = command("--adjudicate", data=data)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotRegex(result.stderr, r"sensitive|Traceback")

    def test_bad_timing_reports_the_field_without_echoing_its_value(self):
        entry = sequence()
        entry["attempts"][0]["elapsed_s"] = "sensitive"
        result = command("--adjudicate", data=json.dumps({"anchors": [entry]}))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("elapsed", result.stderr)
        self.assertNotRegex(result.stderr, "sensitive|72109|Traceback")

    def test_failed_first_switch_and_wrong_original_address_remain_in_assigned_conditions(self):
        failed, wrong = sequence(changed_first=True), sequence(2, changed_first=True)
        failed["attempts"][0].update(status="failed", intervention="unverified", edge="unverified",
                                    net="unverified", elapsed_s=None)
        wrong["attempts"][1].update(edge="diff", elapsed_s=350)
        first, second = safari.adjudicate({"anchors": [failed, wrong]})["rows"]
        self.assertEqual((first["planned"], first["verified"], first["failed"]), ("diff", 1, 1))
        self.assertEqual((second["planned"], second["verified"], second["deviation"]), ("same", 1, 1))
        self.assertEqual(second["address"], {"same": 1, "diff": 1, "unverified": 0})

    def test_mismatched_switch_does_not_move_or_replace_a_scheduled_attempt(self):
        wrong, failed = sequence(), sequence(72110)
        wrong["attempts"][1].update(edge="same", net="diff")
        failed["attempts"][1].update(status="failed", elapsed_s=None, edge="unverified", net="unverified",
                                    intervention="unverified", marker="unverified")
        rows = safari.adjudicate({"anchors": [wrong, failed]})["rows"]
        self.assertEqual(len(rows), 2)
        first, second = rows
        self.assertEqual((first["n"], first["verified"]), (2, 2))
        self.assertEqual(second, dict(platform="iOS", start="normal", step="r2", planned="diff",
                                     n=2, verified=0, deviation=1, failed=1, unverified=0, restarts=0,
                                     address=dict(same=1, diff=0, unverified=1)))

    def test_lost_continuity_after_restart_cannot_be_restored_by_a_fresh_marker(self):
        interrupted = sequence(changed_first=True)
        interrupted["attempts"][0].update(restart=True, continuity="unverified")
        rows = safari.adjudicate({"anchors": [interrupted]})["rows"]
        self.assertEqual([(r["unverified"], r["verified"], r["restarts"]) for r in rows],
                         [(1, 0, 1), (1, 0, 0)])

    def test_invalid_assignments_fields_types_or_attempt_orders_are_rejected(self):
        anchor = sequence()
        for data in (None, {}, [], {"anchors": True}, {"anchors": [anchor], "other": "sensitive"}):
            with self.subTest(data=data), self.assertRaises(cloud_review.InvalidLog):
                safari.adjudicate(data)
        for update in (dict(anchor=True), dict(anchor=0), dict(anchor="sensitive"), dict(unknown="sensitive"),
                       dict(platform="other"), dict(start="guest"), dict(order="first"),
                       dict(marker="cleared"), dict(native=True), dict(prior_closed="yes"),
                       dict(start="private"), dict(attempts=None), dict(attempts=[]),
                       dict(attempts=anchor["attempts"][:1]), dict(attempts=anchor["attempts"] * 2),
                       dict(attempts=list(reversed(anchor["attempts"])))):
            with self.subTest(update=update):
                self.assert_rejected([dict(anchor, **update)])
        for update in (dict(step="r1"), dict(status="retried"), dict(elapsed_s=-1), dict(elapsed_s=299),
                       dict(elapsed_s=300),
                       dict(elapsed_s=True), dict(elapsed_s="400"), dict(elapsed_s=400.0), dict(restart=1),
                       dict(native="na"), dict(prior_closed=None), dict(continuity=True), dict(marker=1),
                       dict(intervention="maybe"), dict(edge="sensitive"), dict(net=[]), dict(raw="sensitive")):
            with self.subTest(update=update):
                entry = sequence()
                entry["attempts"][1].update(update)
                self.assert_rejected([entry])
        self.assert_rejected([anchor, anchor])
        del anchor["attempts"][1]["edge"]
        self.assert_rejected([anchor])

    def assert_rejected(self, anchors):
        with self.assertRaises(cloud_review.InvalidLog) as raised:
            safari.adjudicate({"anchors": anchors})
        self.assertNotRegex(str(raised.exception), "sensitive|72109")

    def test_no_substitute_for_mode_closure_timing_control_or_edge_evidence(self):
        for outcome, changes in (
            ("deviation", [dict(marker="present"), dict(elapsed_s=1801), dict(native="no"),
                           dict(prior_closed="no"), dict(intervention="original"), dict(edge="same")]),
            ("unverified", [dict(continuity="unverified"), dict(native="unverified"), dict(elapsed_s=None),
                            dict(prior_closed="unverified"), dict(marker="unverified"),
                            dict(intervention="unverified"), dict(edge="unverified", net="diff")]),
            ("verified", [dict(restart=True), dict(net="unverified")]),
        ):
            anchors = []
            for number, change in enumerate(changes, 1):
                entry = sequence(number)
                entry["attempts"][1].update(change)
                anchors.append(entry)
            with self.subTest(outcome=outcome):
                rows = safari.adjudicate({"anchors": anchors})["rows"]
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["verified"], len(changes))
                self.assertEqual(rows[1][outcome], len(changes))

    def test_an_invalid_start_affects_both_steps_but_early_first_does_not_erase_second(self):
        early = sequence()
        early["attempts"][0].update(elapsed_s=299)
        anchors = [early, dict(sequence(2), marker="present"),
                   dict(sequence(3), start="private", prior_closed="unverified")]
        rows = safari.adjudicate({"anchors": anchors})["rows"]
        self.assertEqual([(r["verified"], r["deviation"], r["unverified"]) for r in rows],
                         [(0, 2, 0), (1, 1, 0), (0, 0, 1), (0, 0, 1)])
