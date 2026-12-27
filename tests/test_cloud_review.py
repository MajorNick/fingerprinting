"""Exercise the read-only compatibility report against artificial logs."""

import csv
from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ops import cloud_review


HEADERS = {
    "schedule": "case,platform,device,os,browser,start,planned_r1,planned_r2,visits",
    "sessions": "case,device,os,browser,ended,cleared,note",
    "visits": ("case,step,mode,native,prior_closed,elapsed_s,marker,address,operator,"
               "environment,display,hardware,region,drawing,"
               "environment_pair,display_pair,hardware_pair,region_pair,drawing_pair"),
}
CATALOG = [
    ["iOS Safari", "iPhone 16 Pro", "iOS 18", "Safari"],
    ["Android Chrome", "Galaxy S25", "Android 15", "Chrome"],
    ["Windows Chrome", "Desktop", "Windows 11", "Chrome 157"],
    ["macOS Safari", "Desktop", "macOS Golden Gate", "Safari 27"],
    ["Desktop Firefox", "Desktop", "Windows 10", "Firefox 162"],
]


def visit(case="B01", step="start", mode="normal", **changes):
    start = step == "start"
    row = [case, step, mode, "yes", "na" if start else "yes",
           {"start": "", "r1": 300, "r2": 1800}[step], "fresh",
           *(["", ""] if start else ["same", "same"]),
           *(["available"] * 5), *(["" if start else "same"] * 5)]
    fields = dict(zip(HEADERS["visits"].split(","), row, strict=True))
    return list((fields | changes).values())


class CloudReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.root / "docs/study/cloud-pilot"
        self.folder.mkdir(parents=True)
        self.plan = []
        for i in range(60):
            start = ("normal", "private", "standalone")[i // 20]
            sequence = ["same", "changed", 3] if i % 2 == 0 else ["changed", "same", 3]
            target = CATALOG[i % 20 // 4].copy()
            if target[0] == "Desktop Firefox" and i % 4 in (1, 2):
                target[2] = "macOS Sequoia"
            self.plan.append([f"B{i + 1:02}", *target, start,
                              *(sequence if i < 40 else ["", "", 1])])
        self.write("schedule", self.plan)
        self.write("sessions", [])
        self.write("visits", [])

    def write(self, name, rows):
        with (self.folder / (name + ".csv")).open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(HEADERS[name].split(","))
            writer.writerows(rows)

    def session(self, case, note=""):
        return [case, *self.plan[int(case[1:]) - 1][2:5], "yes", "yes", note]

    def run_cli(self, *args):
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
        return subprocess.run([sys.executable, "-B", "-m", "ops.cloud_review", *args],
                              cwd=self.root, env=env, capture_output=True, text=True, timeout=10)

    def report(self, *args):
        result = self.run_cli("--json", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def invalid(self, name, rows):
        self.write(name, rows)
        result = self.run_cli("--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(name + ".csv", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("private-note", result.stderr)

    def test_empty_files_have_plans_but_no_results(self):
        report = self.report()
        self.assertEqual(report["sessions"], 0)
        self.assertEqual(report["accepted_visits"], 0)
        self.assertEqual(report["missing_visits"], 140)
        self.assertEqual(report["missing_steps"]["B01"], ["start", "r1", "r2"])
        self.assertEqual(report["missing_steps"]["B60"], ["start"])
        self.assertEqual(len(report["missing_sessions"]), 60)
        self.assertEqual(report.get("agreement"), [])
        self.assertNotEqual(self.run_cli("--complete").returncode, 0)

    def test_noted_interruptions_account_for_sessions_without_completing_cases(self):
        self.write("visits", [visit(), visit("B41", mode="private")])
        self.write("sessions", [self.session(r[0], "" if r[0] == "B41" else "interrupted")
                                for r in self.plan])
        report = self.report("--complete")
        self.assertEqual(report["sessions"], 60)
        self.assertEqual(report["completed_cases"], 1)
        self.assertEqual(report["accepted_visits"], 2)
        self.assertEqual(report["standalone"], 1)
        self.assertEqual(report["missing_visits"], 138)
        self.assertEqual(report["missing_steps"]["B01"], ["r1", "r2"])
        self.assertNotIn("B41", report["missing_steps"])

    def test_open_session_cannot_be_counted_as_completed(self):
        self.write("visits", [visit("B41", mode="private")])
        self.assertEqual(self.report()["completed_cases"], 0)

    def test_shared_reader_exposes_only_validated_rows_by_case(self):
        self.write("visits", [visit(), visit("B41", mode="private")])
        self.write("sessions", [self.session("B41")])
        with chdir(self.root):
            plan, cases, sessions = cloud_review.read_records()
            self.assertEqual(len(plan), 60)
            self.assertEqual(cases["B03"], [])
            self.assertEqual(cases["B01"][0]["step"], "start")
            self.assertEqual(list(sessions), ["B41"])
            self.assertEqual(sessions["B41"]["device"], "iPhone 16 Pro")
            self.write("visits", [visit(), visit()])
            with self.assertRaises(cloud_review.InvalidLog):
                cloud_review.read_records()

    def test_unverified_address_forces_unverified_operator_only_one_way(self):
        for operator in ("same", "diff"):
            self.invalid("visits", [visit(), visit("B01", "r1", "private",
                                                    address="unverified", operator=operator)])
        self.write("visits", [visit(), visit("B01", "r1", "private", operator="unverified")])
        self.assertEqual(self.report()["accepted_visits"], 2)

    def test_reject_incomplete_or_duplicate_schedule(self):
        for rows in (self.plan[:-1], self.plan + [self.plan[0]],
                     [[*self.plan[0][:-1], 1], *self.plan[1:]]):
            self.invalid("schedule", rows)

    def test_reject_unbalanced_mode_platform_or_address_order(self):
        for index, bad in ((1, "other"), (1, "Android Chrome"), (5, "private")):
            rows = [r.copy() for r in self.plan]
            rows[0][index] = bad
            self.invalid("schedule", rows)
        self.plan[0][6:8] = ["changed", "same"]
        self.invalid("schedule", self.plan)

    def test_reject_a_firefox_schedule_that_loses_the_planned_os_balance(self):
        self.plan[16][3] = "macOS Tahoe"
        self.invalid("schedule", self.plan)

    def test_reject_unaccounted_or_unverified_session_rows(self):
        session = self.session("B01", "private-note")
        for index, bad in enumerate(["B61", " ", "", "", "no", "no", " "]):
            with self.subTest(field=index):
                self.invalid("sessions", [[*session[:index], bad, *session[index + 1:]]])
        self.invalid("sessions", [session, session])
        self.invalid("sessions", [session[:-1]])
        self.invalid("sessions", [[*session, "extra"]])

    def test_reject_ios_session_under_windows_case_even_with_a_note(self):
        self.write("visits", [visit("B29", step, "private") for step in ("start", "r1", "r2")])
        for note in ("", "unavailable"):
            with self.subTest(note=note):
                self.invalid("sessions", [["B29", "iPhone 16 Pro", "iOS 18", "Safari", "yes", "yes", note]])

    def test_each_changed_catalog_field_requires_a_note_on_complete_cases(self):
        self.write("visits", [visit("B41", mode="private")])
        for index, replacement in enumerate(("iPhone 15", "iOS 17.6", "Safari 18.1"), start=1):
            with self.subTest(field=index):
                swapped = self.session("B41")
                swapped[index] = replacement
                self.invalid("sessions", [swapped])
                swapped[-1] = "  "
                self.invalid("sessions", [swapped])
                swapped[-1] = "target unavailable"
                self.write("sessions", [swapped])
                self.assertEqual(self.report()["completed_cases"], 1)

    def test_reject_platform_browser_and_firefox_os_swaps_with_notes(self):
        for case, device, system, browser in (
            ("B01", "Pixel 8", "iOS 18", "Safari"),
            ("B05", "Galaxy S25", "Android 16", "Firefox 162"),
            ("B09", "Desktop", "Windows 11", "Firefox 162"),
            ("B13", "Desktop", "macOS Tahoe", "Chrome 157"),
            ("B17", "Desktop", "macOS Sonoma", "Firefox 162"),
            ("B18", "Desktop", "Windows 10", "Firefox 161"),
        ):
            with self.subTest(case=case):
                self.invalid("sessions", [[case, device, system, browser, "yes", "yes", "target unavailable"]])

    def test_untrusted_display_labels_fail_for_plan_and_session_without_echo(self):
        for index, label in ((1, "iPhone 16 private-note"), (1, "iPhone 14\nPro"),
                             (1, "iPhone 14 <private-note>"), (1, "iPhone 14 " + "a" * 32),
                             (2, ""), (2, "iOS 18\t"), (3, "Safari private-note"), (3, "Safari 18  ")):
            with self.subTest(field=index, label=label):
                actual = self.session("B01", "interrupted")
                actual[index] = label
                self.invalid("sessions", [actual])
                planned = [r.copy() for r in self.plan]
                planned[0][index + 1] = label
                self.invalid("schedule", planned)
                self.write("schedule", self.plan)

    def test_catalog_model_variants_are_allowed_on_same_family_with_note(self):
        alternatives = [
            ("B01", "Apple iPhone 17 Pro Max", "iOS 26.1", "Safari"),
            ("B02", "iPhone 16e", "iOS 18", "Safari 18.2"),
            ("B03", "iPhone SE (2022)", "iOS 17", "Safari"),
            ("B05", "Google Pixel 10 Pro XL", "Android 16", "Chrome"),
            ("B06", "Samsung Galaxy S25+", "Android 15", "Chrome 159"),
            ("B07", "Galaxy A17 5G", "Android 16.0", "Chrome"),
            ("B08", "Pixel 9a", "Android 15", "Chrome 159.0.1234.57"),
            ("B09", "Desktop", "Windows 10", "Chrome 156"),
            ("B13", "Desktop", "macOS Tahoe", "Safari 26.4"),
            ("B14", "Desktop", "macOS Sequoia 15.6", "Safari 18.5"),
            ("B17", "Desktop", "Windows 11", "Firefox 161"),
            ("B18", "Desktop", "macOS 15.0", "Firefox 160.1"),
        ]
        self.write("sessions", [[*row, "yes", "yes", "substitute interrupted"] for row in alternatives])
        self.assertEqual(self.report()["sessions"], 12)

    def test_only_ordered_steps_from_the_scheduled_case_are_allowed(self):
        first = visit()
        r1 = visit("B01", "r1", "private")
        r2 = visit("B01", "r2", "private")
        for i, rows in enumerate((
            [visit("B99")], [first, first], [r1], [first, r2], [first, r1, r1],
            [first, r1, r2, r2], [first, r1, visit("B01", "r2", "private", elapsed_s=299)],
            [visit("B21")], [visit("B41")], [visit("B01", mode="private")],
            [first, visit("B01", "r1")], [visit("B41", mode="private"), visit("B41", "r1", "private")],
        )):
            with self.subTest(i=i):
                self.invalid("visits", rows)

    def test_reject_unknown_values_and_comparisons_on_start(self):
        for field, bad in dict(marker="", native="no", prior_closed="yes", elapsed_s=0,
                               hardware="unknown", region_pair="same", address="same", operator="diff").items():
            with self.subTest(start=field):
                self.invalid("visits", [visit(**{field: bad})])
        for field, bad in dict(marker="unknown", native="na", prior_closed="na", elapsed_s=-1,
                               address="changed", operator="", drawing_pair="private-note").items():
            with self.subTest(r1=field):
                self.invalid("visits", [visit(), visit("B01", "r1", "private", **{field: bad})])

    def test_reject_skipped_basic_group_even_when_correctly_unpaired(self):
        for group in ("environment", "display", "hardware", "region"):
            with self.subTest(group=group, step="start"):
                self.invalid("visits", [visit(**{group: "skipped"})])
            with self.subTest(group=group, step="r1"):
                later = visit("B01", "r1", "private", **{group: "skipped", group + "_pair": "unpaired"})
                self.invalid("visits", [visit(), later])

    def test_allow_skipped_drawing_and_measurement_failures_in_any_group(self):
        failures = ("absent", "unsupported", "unstable", "blocked", "timeout", "error")
        rows = [visit(f"B{i:02}", environment=status, display=status, hardware=status,
                      region=status, drawing=status) for i, status in enumerate(failures, 1)]
        rows.extend([visit("B07"), visit("B07", "r1", "private", drawing="skipped", drawing_pair="unpaired")])
        self.write("visits", rows)
        self.assertEqual(self.report()["unavailable"], {**dict.fromkeys(failures, 5), "skipped": 1})

    def test_unpaired_requires_and_follows_a_missing_endpoint(self):
        for first, later, pair in (("available", "available", "unpaired"),
                                   ("absent", "available", "same"),
                                   ("available", "timeout", "diff")):
            with self.subTest(pair=pair):
                self.invalid("visits", [visit(hardware=first),
                                        visit("B01", "r1", "private", hardware=later, hardware_pair=pair)])

    def test_original_is_reference_even_after_unavailable_first_return(self):
        self.write("visits", [
            visit(marker="present"),
            visit("B01", "r1", "private", region="timeout", region_pair="unpaired"),
            visit("B01", "r2", "private", address="diff", drawing_pair="diff"),
            visit("B02"), visit("B02", "r1", "private", marker="unverified", elapsed_s=299),
            visit("B02", "r2", "private", elapsed_s=1801, address="unverified", operator="unverified"),
            visit("B21", mode="private", native="unverified", drawing="skipped"),
            visit("B21", "r1", "private", drawing_pair="unpaired", prior_closed="unverified"),
        ])
        report = self.report()
        self.assertEqual(report.get("unavailable"), {"skipped": 1, "timeout": 1})
        self.assertEqual(report["platforms"]["iOS Safari"]["accepted_visits"], 8)
        self.assertEqual(report["platforms"]["macOS Safari"]["accepted_visits"], 0)
        self.assertEqual(report["visits_basic_available"], 7)
        self.assertEqual(report["visits_all_available"], 6)
        steps = report["steps"]
        self.assertEqual(steps["start"]["markers"], {"fresh": 2, "present": 1})
        self.assertEqual(steps["start"]["native_unverified"], 1)
        self.assertEqual(steps["r1"]["markers"], {"fresh": 2, "unverified": 1})
        self.assertEqual(steps["r1"]["closure_unverified"], 1)
        self.assertEqual(steps["r1"]["timing"], {"early": 1, "in_window": 2, "late": 0})
        self.assertEqual(steps["r2"]["timing"], {"early": 0, "in_window": 1, "late": 1})
        self.assertEqual(steps["r1"]["planned"]["changed"],
                         {"same": 1, "diff": 0, "unverified": 0, "missing": 19})
        self.assertEqual(steps["r2"]["planned"]["same"],
                         {"same": 0, "diff": 0, "unverified": 1, "missing": 19})
        cells = {(r["step"], r["start"], r["address"]): r for r in report["agreement"]}
        self.assertEqual(len(cells), 4)
        group = cells["r1", "normal", "same"]
        self.assertEqual(group["returns"], 2)
        self.assertEqual(group["in_window"], 1)
        self.assertEqual(group["basic_same"], 1)
        self.assertEqual(group["basic_unpaired"], 1)
        self.assertEqual(group.get("all_unpaired"), 1)
        self.assertEqual(group["groups"]["region"], {"same": 1, "unpaired": 1})
        self.assertEqual(cells["r1", "private", "same"]["basic_same"], 1)
        self.assertEqual(cells["r1", "private", "same"]["all_same"], 0)
        self.assertEqual(cells["r1", "private", "same"]["all_unpaired"], 1)
        self.assertEqual(cells["r2", "normal", "diff"]["groups"]["drawing"], {"diff": 1})
        self.assertEqual(cells["r2", "normal", "diff"]["all_unpaired"], 0)

    def test_count_failed_visits_separately_from_missing_groups(self):
        self.write("visits", [
            visit(environment="timeout", display="timeout", hardware="timeout",
                  region="timeout", drawing="timeout"),
            visit("B41", mode="private", environment="absent", display="unsupported",
                  hardware="unstable", region="blocked", drawing="error"),
        ])
        report = self.report()
        self.assertEqual(report.get("visits_none_available"), 2)
        self.assertEqual(report["unavailable"]["timeout"], 5)
        self.assertEqual(report["visits_basic_available"], 0)

    def test_readable_review_retains_incomplete_cases_and_excludes_notes(self):
        self.write("visits", [visit(), visit("B01", "r1", "private", marker="present")])
        self.write("sessions", [self.session("B01", "private-note")])
        result = self.run_cli("--complete")
        self.assertEqual(result.returncode, 1)
        self.assertIn("59", result.stderr)
        self.assertNotIn("private-note", result.stdout)
        self.assertRegex(result.stdout, r"138 missing")
        self.assertRegex(result.stdout, r"(?i)missing r2\b.*B01")
        self.assertRegex(result.stdout, r"(?i)r1\s+normal\s+same\s+1")
        self.assertRegex(result.stdout, r"(?i)unexpected marker.*B01")

    def test_all_rows_accounted_for_in_fully_recorded_schedule(self):
        visits = []
        for r in self.plan:
            visits.append(visit(r[0], mode="normal" if r[5] == "normal" else "private"))
            if r[5] != "standalone":
                visits += [visit(r[0], "r1", "private"), visit(r[0], "r2", "private", operator="diff")]
        self.write("visits", visits)
        self.write("sessions", [self.session(r[0]) for r in self.plan])
        report = self.report("--complete")
        self.assertEqual(report["completed_cases"], 60)
        self.assertEqual(report["missing_visits"], 0)
        self.assertEqual(report["platforms"]["Desktop Firefox"]["completed_cases"], 12)
        self.assertEqual(report["steps"]["r2"].get("operator"), {"diff": 40})
        self.assertEqual(report["steps"]["r1"]["operator"], {"same": 40})
        self.assertEqual(report["standalone"], 20)
        self.assertEqual(report["accepted_visits"], 140)
