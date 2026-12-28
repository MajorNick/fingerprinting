"""Offline report checks, using only the frozen plan and synthetic observations."""

import csv
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PILOT = Path("docs/study/cloud-pilot")
SESSION = "case,device,os,browser,ended,cleared,note"
VISIT = ("case,step,mode,native,prior_closed,elapsed_s,marker,address,operator,"
         "environment,display,hardware,region,drawing,environment_pair,display_pair,"
         "hardware_pair,region_pair,drawing_pair")


def visit(case, step="start", seconds="", **values):
    start = step == "start"
    fields = dict.fromkeys(VISIT.split(","), "available")
    fields.update(case=case, step=step, mode="private", native="yes",
                  prior_closed="na" if start else "yes", elapsed_s=seconds,
                  marker="fresh", address="" if start else "same", operator="" if start else "same")
    for key in fields:
        if key.endswith("_pair"):
            fields[key] = "" if start else "same"
    fields.update(values)
    return list(fields.values())


class Report(HTMLParser):
    """Read visible table cells and expandable case summaries from the result."""

    def __init__(self, source):
        super().__init__()
        self.tables = {}
        self.summaries = []
        self.paragraphs = []
        self.external = []
        self.links = set()
        self.targets = set()
        self.totals = {}
        self.progress = []
        self.regions = {}
        self.before_tables = False
        self.overview = ""
        self.feed(source)
        self.close()
        self.overview = " ".join(self.overview.split())

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("role") == "region":
            self.regions[attributes.get("aria-label")] = attributes
        if tag == "progress":
            bar = dict(attrs)
            self.progress.append((int(bar["value"]), int(bar["max"])))
        for key, value in attrs:
            if key in {"src", "href", "action"} and not value.startswith("#"):
                self.external.append(value)
            if key == "href" and value.startswith("#"):
                self.links.add(value[1:])
            if key == "id":
                self.targets.add(value)
        if tag == "table":
            self.before_tables = False
            self.rows = []
        if tag == "tr":
            self.row = []
        if tag in {"th", "td", "caption", "summary", "dt", "dd", "p"}:
            self.parts = []

    def handle_data(self, data):
        if self.before_tables:
            self.overview += data
        if hasattr(self, "parts"):
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "dl":
            self.before_tables = True
        if tag == "tr":
            self.rows.append(self.row)
        if tag in {"th", "td", "caption", "summary", "dt", "dd", "p"}:
            value = " ".join("".join(self.parts).split())
            if tag == "summary":
                self.summaries.append(value)
            elif tag == "p":
                self.paragraphs.append(value)
            elif tag == "dt":
                self.metric = value
            elif tag == "dd":
                self.totals[self.metric] = value
            elif tag == "caption":
                self.tables[value] = self.rows
            else:
                self.row.append(value)
            del self.parts


class CloudReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / PILOT
        self.data.mkdir(parents=True)
        self.output = self.root / "output/fieldbook/lab/cloud-pilot.html"
        shutil.copyfile(ROOT / PILOT / "schedule.csv", self.data / "schedule.csv")
        with (self.data / "schedule.csv").open(encoding="utf-8", newline="") as file:
            self.plan = {row["case"]: row for row in csv.DictReader(file)}

    def session(self, case, **values):
        fields = dict(self.plan[case], ended="yes", cleared="yes", note="")
        fields.update(values)
        return [fields[name] for name in SESSION.split(",")]

    def run_cli(self, visits=(), sessions=()):
        for name, header, rows in (("visits", VISIT, visits), ("sessions", SESSION, sessions)):
            with (self.data / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(header.split(","))
                writer.writerows(rows)
        return subprocess.run([sys.executable, "-B", "-m", "ops.cloud_report"],
                              env={**os.environ, "PYTHONPATH": str(ROOT)}, cwd=self.root,
                              text=True, capture_output=True, check=False)

    def render(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return Report(self.output.read_text(encoding="utf-8"))

    def test_empty_logs_do_not_turn_planned_visits_into_results(self):
        page = self.render()
        self.assertEqual(page.external, [])
        rows = page.tables["Platform progress"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[1], ["iOS Safari", "0 / 12", "0", "0 / 28", "0"])
        self.assertEqual(rows[-1], ["Total", "0 / 60", "0", "0 / 140", "0"])

    def test_first_return_overview_with_no_records_has_no_agreement_denominator(self):
        text = self.render().overview
        self.assertRegex(text, r"40 first returns remain unlogged")
        self.assertNotRegex(text, r"\d+ of \d+|%")

    def test_first_return_overview_excludes_standalone_starts_and_later_returns(self):
        text = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 299, marker="present"),
            visit("B01", "r2", 600, hardware_pair="diff"),
            visit("B02", mode="normal"), visit("B02", "r1", 400, drawing_pair="diff"),
            visit("B05"), visit("B09"),
        ]).overview
        self.assertEqual(re.findall(r"\d+ of \d+", text), ["2 of 2", "1 of 2"])
        self.assertRegex(text, r"normal starts.*2 of 2.*1 of 2")
        self.assertIn("38 first returns remain unlogged", text)
        self.assertNotIn("%", text)

    def test_first_return_overview_keeps_unpaired_groups_in_each_start_denominator(self):
        text = self.render([
            visit("B01", mode="normal", display="blocked"),
            visit("B01", "r1", 320, display_pair="unpaired"),
            visit("B05"), visit("B05", "r1", 530),
            visit("B06"), visit("B06", "r1", 540, drawing="skipped", drawing_pair="unpaired"),
            visit("B07"), visit("B07", "r1", 560, hardware="timeout", hardware_pair="unpaired"),
        ]).overview
        self.assertEqual(re.findall(r"\d+ of \d+", text), ["0 of 1", "0 of 1", "2 of 3", "1 of 3"])
        self.assertRegex(text, r"normal starts.*0 of 1.*private starts.*2 of 3.*1 of 3")
        self.assertIn("36 first returns remain unlogged", text)

    def test_pending_and_incomplete_bookings_have_separate_counts(self):
        page = self.render([visit("B01", mode="normal"), visit("B05"), visit("B09")],
                           [self.session("B05", note="Interrupted"), self.session("B09")])
        self.assertEqual(page.tables["Platform progress"][1],
                         ["iOS Safari", "2 / 12", "1", "3 / 28", "1"])
        self.assertEqual(page.tables["Platform progress"][-1],
                         ["Total", "2 / 60", "1", "3 / 140", "1"])
        self.assertEqual(page.totals, {"Bookings closed": "2 / 60", "Visits logged": "3 / 140",
                                       "Provisional visits": "1", "Markers present": "0"})
        self.assertEqual(page.progress[:2], [(2, 12), (3, 28)])
        self.assertEqual(page.progress[-2:], [(2, 60), (3, 140)])

    def test_configuration_changes_use_closed_slots_even_when_partial_and_ignore_unrelated_notes(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B05"), visit("B09"), visit("B10"),
        ], [
            self.session("B01", device="iPhone 15", os="iOS 17", note="Changed then interrupted"),
            self.session("B09", note="Delayed confirmation"),
            self.session("B10", os="iOS 17", note="Different release"),
        ])
        self.assertRegex(" ".join(page.paragraphs), r"Configurations differing from plan · 2 / 3 closed slots")
        self.assertEqual(page.tables["Platform progress"][-1],
                         ["Total", "3 / 60", "2", "4 / 140", "1"])
        self.assertTrue(any("iPhone 16 · iOS 18 · Safari" in p for p in page.paragraphs))
        self.assertEqual(page.external, [])

    def test_releases_replaced_in_every_slot_are_reported_without_counting_visits_as_slots(self):
        page = self.render([
            visit("B02", mode="normal"), visit("B02", "r1", 320), visit("B02", "r2", 660),
            visit("B06"), visit("B11"), visit("B21"),
        ], [
            self.session("B02", os="iOS 18", note="Release unavailable"),
            self.session("B06", os="iOS 16", note="Release unavailable then interrupted"),
            self.session("B11", os="iOS 18", note="Release unavailable"),
            self.session("B21", os="Android 14", note="Release unavailable"),
        ])
        missing = [p for p in page.paragraphs if "no confirmed visits" in p]
        self.assertEqual(len(missing), 2)
        self.assertRegex(missing[0], r"iOS 17\b.*3 / 3")
        self.assertRegex(missing[1], r"Android 13\b.*1 / 1")

    def test_release_gaps_exclude_unfinished_slots_and_releases_visited_under_another_target(self):
        page = self.render([
            visit("B02", mode="normal"), visit("B06"), visit("B11"),
            visit("B21"), visit("B22"), visit("B48"),
        ], [
            self.session("B06", os="iOS 18", note="Substituted then interrupted"),
            self.session("B11", os="iOS 18", note="Substituted"),
            self.session("B07", os="iOS 18", note="Cancelled before measurement"),
            self.session("B21", os="Android 14", note="Substituted"),
            self.session("B22", os="Android 13.1", note="Substituted"),
            self.session("B48", os="macOS Tahoe", note="Substituted"),
        ])
        missing = [p for p in page.paragraphs if "no confirmed visits" in p]
        self.assertEqual(len(missing), 1)
        self.assertRegex(missing[0], r"macOS Monterey\b.*1 / 1")

    def test_returns_use_the_start_clock_and_include_both_endpoints(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 300), visit("B01", "r2", 1800),
            visit("B05"), visit("B05", "r1", 299, native="unverified", marker="present"),
            visit("B05", "r2", 1801, prior_closed="unverified", marker="unverified"),
            visit("B09", marker="present"),
        ])
        self.assertIn("Visit checks", page.tables)
        self.assertEqual(page.tables["Visit checks"][1:], [
            ["Normal start", "1 / 20", "1", "—", "—", "1", "0", "0"],
            ["Private start", "1 / 20", "1", "—", "—", "1", "0", "0"],
            ["Standalone", "1 / 20", "1", "—", "—", "0", "1", "0"],
            ["First return", "2 / 40", "1", "2", "1", "1", "1", "0"],
            ["Second return", "2 / 40", "2", "1", "1", "1", "0", "1"],
        ])

    def test_address_comparison_preserves_order_and_unverified_rows(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 400), visit("B01", "r2", 700),
            visit("B02", mode="normal"), visit("B02", "r1", 401, address="diff"),
            visit("B02", "r2", 800, address="unverified", operator="unverified"),
            visit("B05"), visit("B05", "r1", 340, address="diff", operator="diff"),
        ])
        self.assertIn("Address coverage", page.tables)
        self.assertEqual(page.tables["Address coverage"][1:], [
            ["First · same", "2 / 20", "1", "1", "0"],
            ["First · changed", "1 / 20", "0", "1", "0"],
            ["Second · same", "1 / 20", "0", "0", "1"],
            ["Second · changed", "1 / 20", "1", "0", "0"],
        ])
        self.assertEqual(page.tables["Network operator"][1:], [
            ["First return", "2", "1", "0"], ["Second return", "1", "0", "1"],
        ])

    def test_address_order_requires_both_observations_in_the_same_booking(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 299), visit("B01", "r2", 600, address="diff"),
            visit("B02", mode="normal"), visit("B02", "r1", 350, address="diff"), visit("B02", "r2", 650),
            visit("B03", mode="normal"), visit("B03", "r1", 310, address="diff"), visit("B03", "r2", 610),
            visit("B04", mode="normal"), visit("B04", "r1", 320), visit("B04", "r2", 620),
            visit("B05"), visit("B05", "r1", 315, address="diff"), visit("B05", "r2", 640, address="diff"),
            visit("B06"), visit("B06", "r1", 330, address="unverified", operator="unverified"),
            visit("B06", "r2", 630), visit("B07"), visit("B07", "r1", 370), visit("B09"),
        ], [self.session("B02"), self.session("B07", note="Interrupted"), self.session("B09")])
        # B01 and B02 followed the two different planned sequences. B03 saw the reverse.
        summary = [p for p in page.paragraphs if "address order" in p.lower()]
        self.assertEqual(len(summary), 1)
        self.assertEqual(re.findall(r"\d+ / \d+", summary[0]), ["6 / 40", "2 / 6", "1 / 6"])

    def test_no_joint_address_result_without_a_second_return(self):
        page = self.render([visit("B01", mode="normal"), visit("B01", "r1", 310), visit("B09")])
        summary = [p for p in page.paragraphs if "address order" in p.lower()]
        self.assertEqual(len(summary), 1)
        self.assertEqual(re.findall(r"\d+ / \d+", summary[0]), ["0 / 40"])

    def test_address_differences_combine_windows_browsers_and_count_bookings_once(self):
        page = self.render([
            visit("B25", mode="normal"), visit("B25", "r1", 310, address="diff"),
            visit("B25", "r2", 600, address="diff"),
            visit("B56"), visit("B56", "r1", 330, address="diff"), visit("B56", "r2", 640),
            visit("B50", mode="normal"), visit("B50", "r1", 410), visit("B50", "r2", 650),
        ], [self.session("B25"), self.session("B56"), self.session("B50")])
        summary = [p for p in page.paragraphs if "different address from the start" in p]
        self.assertEqual(len(summary), 1)
        self.assertIn("3 returns from 2 bookings", summary[0])
        self.assertIn("Windows", summary[0])
        self.assertNotIn("macOS", summary[0])

    def test_address_differences_separate_firefox_operating_systems_and_unknown_visits(self):
        page = self.render([
            visit("B50", mode="normal"), visit("B50", "r1", 310, address="diff"),
            visit("B50", "r2", 620, address="diff"),
            visit("B49", mode="normal"), visit("B49", "r1", 350, address="diff"),
            visit("B13", mode="normal"), visit("B13", "r1", 340, address="diff"),
            visit("B05"), visit("B05", "r1", 365, address="unverified", operator="unverified"),
        ], [self.session("B50"), self.session("B49", note="Interrupted")])
        summary = [p for p in page.paragraphs if "different address from the start" in p]
        self.assertEqual(len(summary), 1)
        self.assertIn("4 returns from 3 bookings", summary[0])
        self.assertRegex(summary[0], r"macOS[^.]*2 returns from 1 booking\b")
        self.assertRegex(summary[0], r"Windows[^.]*1 return from 1 booking\b")
        self.assertRegex(summary[0], r"OS unconfirmed[^.]*1 return from 1 booking\b")
        self.assertNotRegex(summary[0], r"Android|iOS")

    def test_observed_address_counts_returns_and_distinct_bookings_within_each_row(self):
        page = self.render([
            visit("B26", mode="normal"), visit("B26", "r1", 310, address="diff"),
            visit("B26", "r2", 660, address="diff"),
            visit("B01", mode="normal"), visit("B01", "r1", 299, drawing_pair="diff"),
            visit("B01", "r2", 630, address="diff", drawing="timeout", drawing_pair="unpaired"),
            visit("B05"), visit("B05", "r1", 320, hardware="blocked", hardware_pair="unpaired"),
            visit("B05", "r2", 720, address="unverified", operator="unverified"),
            visit("B06"), visit("B06", "r1", 340, address="unverified", operator="unverified",
                                drawing="skipped", drawing_pair="unpaired"),
            visit("B06", "r2", 740, address="unverified", operator="unverified", hardware_pair="diff"),
            visit("B07"), visit("B07", "r1", 350), visit("B09"),
        ], [self.session("B26"), self.session("B07", note="Interrupted"), self.session("B09")])
        # B26 contributes two changed returns. B01 contributes to both normal rows.
        self.assertIn("Agreement by observed address", page.tables)
        self.assertEqual(page.tables["Agreement by observed address"], [
            ["Start · address", "Returns", "Bookings", "Basic four equal", "All five equal"],
            ["Normal · same", "1", "1", "1", "0"],
            ["Normal · changed", "3", "2", "3", "2"],
            ["Private · same", "2", "2", "1", "1"],
            ["Private · changed", "0", "0", "—", "—"],
            ["Private · unverified", "3", "2", "2", "1"],
        ])

    def test_observed_address_keeps_four_empty_rows_for_starts_without_returns(self):
        page = self.render([visit("B01", mode="normal"), visit("B05"), visit("B09")])
        self.assertIn("Agreement by observed address", page.tables)
        self.assertEqual(page.tables["Agreement by observed address"][1:], [
            ["Normal · same", "0", "0", "—", "—"],
            ["Normal · changed", "0", "0", "—", "—"],
            ["Private · same", "0", "0", "—", "—"],
            ["Private · changed", "0", "0", "—", "—"],
        ])

    def test_missing_groups_stay_in_the_return_denominator(self):
        page = self.render([
            visit("B01", mode="normal", drawing="skipped"),
            visit("B01", "r1", 300, drawing_pair="unpaired", address="diff"),
            visit("B01", "r2", 602, drawing="timeout", drawing_pair="unpaired"),
            visit("B02", mode="normal"),
            visit("B02", "r1", 360, drawing_pair="diff", address="diff"),
            visit("B05"), visit("B05", "r1", 501, address="unverified", operator="unverified"),
            visit("B09", drawing="blocked"),
        ])
        self.assertIn("Group readings", page.tables.keys())
        self.assertEqual(page.tables["Group readings"][-1],
                         ["Drawing", "5 / 8", "3", "1 blocked, 1 skipped, 1 timeout"])
        self.assertEqual(page.tables["First return"][-1], ["Drawing", "1", "1", "1"])
        self.assertEqual(page.tables["Second return"][-1], ["Drawing", "0", "0", "1"])
        self.assertEqual(page.tables["Returns by start and observed address"][1:], [
            ["First", "Normal", "Changed", "2", *["2 · 0 · 0"] * 4, "0 · 1 · 1"],
            ["First", "Private", "Unverified", "1", *["1 · 0 · 0"] * 5],
            ["Second", "Normal", "Same", "1", *["1 · 0 · 0"] * 4, "0 · 0 · 1"],
        ])

    def test_incomplete_visits_count_each_visit_once_even_when_two_returns_are_unpaired(self):
        page = self.render([
            visit("B01", mode="normal", environment="timeout", display="timeout",
                  hardware="timeout", region="timeout", drawing="timeout"),
            visit("B01", "r1", 300, environment_pair="unpaired", display_pair="unpaired",
                  hardware_pair="unpaired", region_pair="unpaired", drawing_pair="unpaired"),
            visit("B01", "r2", 600, environment_pair="unpaired", display_pair="unpaired",
                  hardware_pair="unpaired", region_pair="unpaired", drawing_pair="unpaired"),
            visit("B05"), visit("B05", "r1", 320, drawing_pair="diff"),
            visit("B09", drawing="skipped"),
        ])
        self.assertRegex(" ".join(page.paragraphs), r"Incomplete visits\s*·\s*2 / 6\b")
        self.assertEqual(page.tables["First return"][-1], ["Drawing", "0", "1", "1"])
        self.assertEqual(page.tables["Second return"][-1], ["Drawing", "0", "0", "1"])

    def test_repeatability_keeps_all_returns_and_counts_each_unpaired_return_once(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 299, marker="present"),
            visit("B01", "r2", 840, drawing="skipped", drawing_pair="unpaired"),
            visit("B02", mode="normal"),
            visit("B02", "r1", 300, address="unverified", operator="unverified", hardware="blocked",
                  region="timeout", hardware_pair="unpaired", region_pair="unpaired"),
            visit("B05"), visit("B05", "r1", 441, drawing_pair="diff"),
            visit("B05", "r2", 1200, environment_pair="diff", address="diff"),
            visit("B06"), visit("B06", "r1", 375), visit("B06", "r2", 951),
            visit("B09", drawing="skipped"),
        ], [self.session("B01"), self.session("B02", note="Interrupted"), self.session("B09")])
        self.assertIn("Repeatability by start and return", page.tables.keys())
        self.assertEqual(page.tables["Repeatability by start and return"][1:], [
            ["Normal · first", "2", "1 (50%)", "1 (50%)", "1 (50%)"],
            ["Normal · second", "1", "1 (100%)", "0 (0%)", "1 (100%)"],
            ["Private · first", "2", "2 (100%)", "1 (50%)", "0 (0%)"],
            ["Private · second", "2", "1 (50%)", "1 (50%)", "0 (0%)"],
            ["All returns", "7", "5 (71.4%)", "3 (42.9%)", "2 (28.6%)"],
        ])

    def test_starts_alone_have_no_repeatability_percentages(self):
        page = self.render([visit("B01", mode="normal"), visit("B05"), visit("B09")])
        self.assertIn("Repeatability by start and return", page.tables.keys())
        rows = page.tables["Repeatability by start and return"][1:]
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row[1:], ["0", "—", "—", "—"])

    def test_both_returns_must_agree_in_the_same_booking(self):
        page = self.render([
            visit("B01", mode="normal"), visit("B01", "r1", 300, region_pair="diff"),
            visit("B01", "r2", 850),
            visit("B02", mode="normal"), visit("B02", "r1", 450),
            visit("B02", "r2", 910, region_pair="diff"),
            visit("B03", mode="normal"), visit("B03", "r1", 480),
            visit("B05"), visit("B05", "r1", 299, marker="present"),
            visit("B05", "r2", 1801, address="diff"),
            visit("B09"), visit("B13", mode="normal"), visit("B13", "r1", 410),
            visit("B13", "r2", 820, drawing_pair="diff"),
        ], [self.session("B01"), self.session("B03", note="Interrupted"), self.session("B09")])
        self.assertIn("Normal starts · both returns", page.tables.keys())
        self.assertIn("Private starts · both returns", page.tables.keys())
        normal = page.tables["Normal starts · both returns"]
        private = page.tables["Private starts · both returns"]
        self.assertEqual(normal[1], ["iOS Safari", "2 / 4", "2", "0", "0", "0"])
        self.assertEqual(normal[2], ["Android Chrome", "1 / 4", "3", "1", "0", "0"])
        self.assertEqual(normal[-1], ["Total", "3 / 20", "17", "1", "0", "0"])
        self.assertEqual(private[1], ["iOS Safari", "1 / 4", "3", "1", "1", "0"])
        self.assertEqual(private[-1], ["Total", "1 / 20", "19", "1", "1", "0"])

    def test_both_returns_distinguish_unlogged_visits_and_unpaired_readings(self):
        page = self.render([
            visit("B29", drawing="skipped"), visit("B29", "r1", 300, drawing_pair="unpaired"),
            visit("B29", "r2", 760, drawing_pair="unpaired"),
            visit("B30"), visit("B30", "r1", 450, region="timeout", region_pair="unpaired"),
            visit("B30", "r2", 960, hardware="blocked", hardware_pair="unpaired"),
            visit("B31"), visit("B31", "r1", 510, region="timeout", region_pair="unpaired"),
        ])
        self.assertIn("Private starts · both returns", page.tables.keys())
        private = page.tables["Private starts · both returns"]
        self.assertEqual(private[3], ["Windows Chrome", "2 / 4", "2", "1", "0", "2"])
        self.assertEqual(private[4], ["macOS Safari", "0 / 4", "4", "—", "—", "—"])
        self.assertEqual(private[-1], ["Total", "2 / 20", "18", "1", "0", "2"])

    def test_review_list_locates_multiple_return_issues_without_counting_blank_visits(self):
        page = self.render([
            visit("B01", mode="normal"),
            visit("B01", "r1", 298, marker="present", prior_closed="unverified"),
            visit("B01", "r2", 1801, marker="unverified", native="unverified"),
            visit("B05", native="unverified"),
        ])
        self.assertIn("Checks to review", page.tables.keys())
        self.assertEqual(page.tables["Checks to review"][1:], [
            ["Marker present", "1", "B01 · first"],
            ["Marker unverified", "1", "B01 · second"],
            ["Native mode unverified", "2", "B01 · second, B05 · start"],
            ["Closure unverified", "1", "B01 · first"],
            ["Early return", "1", "B01 · first"],
            ["Late return", "1", "B01 · second"],
        ])

    def test_expandable_case_keeps_a_missing_return_blank_and_shows_actual_device(self):
        page = self.render([
            visit("B01", mode="normal"),
            visit("B01", "r1", 1840, marker="present", region="absent", region_pair="unpaired"),
            visit("B09"),
        ], [self.session("B01", device="iPhone 16 Pro", note="withheld-note")])
        self.assertEqual(sum(s.startswith("B") and s[1:3].isdigit() for s in page.summaries), 60)
        summary = next(s for s in page.summaries if s.startswith("B01"))
        self.assertIn("iPhone 16 Pro", summary)
        self.assertIn("Partial", summary)
        self.assertIn("Provisional", next(s for s in page.summaries if s.startswith("B09")))
        self.assertIn("Pending", next(s for s in page.summaries if s.startswith("B02")))
        rows = page.tables["B01 visits"]
        self.assertIn(["Gap", "—", "1840 s · outside", "—"], rows)
        self.assertIn(["Marker", "Fresh", "Present", "—"], rows)
        self.assertIn(["Planned address", "—", "Same", "Changed"], rows)
        self.assertIn(["Observed address", "—", "Same", "—"], rows)
        self.assertIn(["Region", "Available", "Absent · unpaired", "—"], rows)
        self.assertIn(["Mode", "Private"], page.tables["B09 visits"])
        source = self.output.read_text(encoding="utf-8")
        self.assertNotIn("withheld-note", source)

    def test_catalog_text_is_escaped_in_case_details(self):
        from ops.cloud_report import Booking, case_detail
        plan = dict(self.plan["B01"], device="Phone <test> & spare")
        source = case_detail(Booking(plan))
        self.assertNotIn("<test>", source)
        self.assertIn("Phone <test> & spare", Report(source).summaries[0])

    def test_bookings_with_notes_are_visible_without_exposing_the_note(self):
        page = self.render([visit("B57"), visit("B58")],
                           [self.session("B57"), self.session("B58", note="withheld-text")])
        self.assertIn("Note", next(s for s in page.summaries if s.startswith("B58")))
        self.assertNotIn("Note", next(s for s in page.summaries if s.startswith("B57")))
        self.assertIn("1 note", next(s for s in page.summaries if s.startswith("Desktop Firefox")))
        self.assertNotIn("withheld-text", self.output.read_text(encoding="utf-8"))
        self.assertEqual(page.external, [])

    def test_duplicate_or_incomplete_input_never_overwrites_a_good_snapshot(self):
        self.render([visit("B05")])
        saved = self.output.read_bytes()
        for rows in ([visit("B05")] * 2,
                     [visit("B05", drawing="private-data")],
                     [visit("B09"), visit("B09", "r1", 350)],
                     [visit("B01", mode="normal")[:-2]],
                     [visit("private-data")]):
            result = self.run_cli(rows)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("private-data", result.stderr + result.stdout)
            self.assertEqual(self.output.read_bytes(), saved)
        self.assertNotEqual(self.run_cli([], [self.session("B05", note="Interrupted")] * 2).returncode, 0)
        self.assertEqual(self.output.read_bytes(), saved)

    def test_cli_refuses_a_timeout_recorded_as_an_equal_pair_before_publication(self):
        start = visit("B01", mode="normal")
        last = visit("B01", "r2", 780)
        sessions = [self.session("B01")]
        good = visit("B01", "r1", 360, region="timeout", region_pair="unpaired")
        self.render([start, good, last], sessions)
        saved = self.output.read_bytes()
        bad = visit("B01", "r1", 360, region="timeout", region_pair="same")
        result = self.run_cli([start, bad, last], sessions)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("visits.csv", result.stderr)
        self.assertEqual(self.output.read_bytes(), saved)

    def test_cli_refuses_an_uncleared_session_even_with_valid_visit_pairs(self):
        visits = [visit("B01", mode="normal"), visit("B01", "r1", 360), visit("B01", "r2", 780)]
        result = self.run_cli(visits, [self.session("B01", cleared="no", note="withheld-note")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sessions.csv", result.stderr)
        self.assertNotIn("withheld-note", result.stderr + result.stdout)
        self.assertFalse(self.output.exists())

    def test_cli_rejects_catalog_mismatches_in_the_plan_before_rendering(self):
        self.render()
        saved = self.output.read_bytes()
        self.plan["B01"]["browser"] = "Firefox 162"
        with (self.data / "schedule.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(self.plan["B01"]))
            writer.writeheader()
            writer.writerows(self.plan.values())
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("schedule.csv", result.stderr)
        self.assertEqual(self.output.read_bytes(), saved)

    def test_full_synthetic_schedule_has_no_unlogged_or_provisional_visits(self):
        visits, sessions = [], []
        for case, row in self.plan.items():
            sessions.append(self.session(case))
            if row["start"] == "standalone":
                visits.append(visit(case))
            else:
                visits.extend([visit(case, mode=row["start"]), visit(case, "r1", 450),
                               visit(case, "r2", 900, marker="present")])
        page = self.render(visits, sessions)
        self.assertEqual(page.totals, {"Bookings closed": "60 / 60", "Visits logged": "140 / 140",
                                       "Provisional visits": "0", "Markers present": "40"})
        self.assertEqual(page.tables["Platform progress"][-1],
                         ["Total", "60 / 60", "60", "140 / 140", "0"])
        self.assertEqual(re.findall(r"\d+ of \d+", page.overview), ["20 of 20"] * 4)
        self.assertNotIn("unlogged", page.overview)
        self.assertTrue(page.links)
        self.assertFalse(page.links - page.targets)
        self.assertFalse(page.external)

    def test_wide_tables_offer_keyboard_navigation_and_link_the_scroll_hint(self):
        page = self.render([visit("B01", mode="normal"), visit("B01", "r1", 450)])
        self.assertIn("B01 visits", page.regions)
        self.assertIn("Visit checks", page.regions)
        self.assertEqual(page.tables.keys(), page.regions.keys())
        for name, region in page.regions.items():
            self.assertEqual(region.get("tabindex"), "0", name)
            self.assertIn(region.get("aria-describedby"), page.targets, name)


if __name__ == "__main__":
    unittest.main()
