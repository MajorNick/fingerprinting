"""Check the hosted V3 evidence with fabricated sessions, before using any Live rows."""
import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from ops.cloud_review import InvalidLog
from ops import v3_safari as lab


class PublishedSafariEvidence(unittest.TestCase):
    def test_published_report_rebuilds_from_the_two_independent_schedules(self):
        html = Path("output/v3-safari.html").read_text(encoding="utf8")
        self.assertEqual(html, lab.render())
        data = json.loads(html.split('id="observations">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["managed"], ["S03", "S06"])
        self.assertEqual((data["bookings"], data["visits"], data["accepted"], data["available"]), (6,18,13,91))
        for step in ("r1", "r2"):
            observed = data[step]
            self.assertEqual((observed["scheduled"], observed["complete"], observed["missing"]), (4,4,2))
            self.assertEqual((observed["three"], observed["four"], observed["five"]), (4,3,2))
            self.assertEqual((observed["dimensions_only"], observed["depth_only"], observed["both"]), (1,0,0))
            self.assertEqual(observed["address"], {"same":4, "diff":0, "unverified":0})
        self.assertEqual(data["exploratory"]["bookings"], 2)
        self.assertEqual([c["case"] for c in data["exploratory"]["cases"]], ["E01","E02"])
        for panel in (data, data["exploratory"]):
            for case in panel["cases"]:
                for step in ("start","r1","r2"):
                    row=case[step]
                    if row["accepted"] == "yes":
                        self.assertNotEqual(row["native"],"unverified")
                        if step != "start":
                            self.assertEqual(row["timing"],"in_window")
                            self.assertEqual(row["prior_closed"],"yes")


class SafariRollout(unittest.TestCase):
    def setUp(self):
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        self.folder = Path(data.name)
        shutil.copy(lab.FOLDER / "schedule.csv", self.folder)
        self.sessions, self.visits = [], []
        with (self.folder / "schedule.csv").open() as source:
            for row in csv.DictReader(source):
                case = row["case"]
                self.sessions.append([case, row["device"], row["os"], "Safari", "yes", "yes", "yes", ""])
                close = "na" if row["start"] == "normal" else "yes"
                self.visits.append([case, "start", row["start"], "yes", close, "yes", "", "start",
                                    "fresh", "", "", *(["available"] * 7)])
                for step, gap in (("r1", "300"), ("r2", "410")):
                    self.visits.append([case, step, "private", "yes", "yes", "yes", gap, "in_window",
                                        "fresh", "same", "same", *(["same"] * 7)])

    def run_report(self):
        for file, fields, rows in [
            ("visits", lab.FIELDS, self.visits),
            ("sessions", "case device os browser ended cleared continuous note".split(), self.sessions)
        ]:
            with (self.folder / (file + ".csv")).open("w", newline="") as out:
                csv.writer(out).writerows([fields, *rows])
        return lab.report(self.folder)

    def test_split_screen_and_drawing_distinguish_first_and_repeat(self):
        first = self.visits[1]
        first[12] = first[16] = first[15] = "diff"
        first[9] = "diff"
        self.visits[0][8] = "present"
        data = self.run_report()
        self.assertEqual((data["bookings"], data["visits"], data["available"]), (6, 18, 126))
        self.assertEqual(data["r1"]["address"], {"same": 5, "diff": 1, "unverified": 0})
        self.assertEqual(data["r1"]["dimensions_only"], 1)
        self.assertEqual(data["r1"]["drawing_diff"], 1)
        self.assertEqual(data["r2"]["dimensions_only"], 0)
        self.assertEqual(data["r1"]["three"], 6)
        self.assertEqual(data["r1"]["five"], 5)
        self.assertEqual(data["by_mode"]["normal"]["r1"]["n"], 3)
        self.assertEqual(data["by_mode"]["private"]["r1"]["five"], 3)
        self.assertEqual(data["fresh_starts_only"]["r1"]["n"], 5)

    def test_missing_part_does_not_cover_impossible_display_match(self):
        for flags in (["timeout", "diff"], ["diff", "timeout"]):
            self.visits[1][16:18] = flags
            with self.assertRaises(InvalidLog):
                self.run_report()

    def test_unverified_continuity_excludes_only_the_scheduled_count(self):
        self.sessions[3][6] = "unverified"
        data = self.run_report()
        self.assertEqual(data["r1"]["scheduled"], 5)
        self.assertEqual(data["r2"]["scheduled"], 5)
        self.assertEqual(data["r1"]["n"], 6)

    def test_all_three_tickets_expire_together(self):
        self.visits[2][6] = "899"
        self.assertEqual(self.run_report()["r2"]["scheduled"], 6)
        self.visits[2][6] = "900"
        with self.assertRaises(InvalidLog):
            self.run_report()

    def test_unavailable_or_early_is_never_silently_dropped(self):
        self.visits[1][6:8] = "299", "early"
        self.visits[1][12] = self.visits[1][17] = "timeout"
        data = self.run_report()
        self.assertEqual(data["r1"]["n"], 6)
        self.assertEqual(data["r1"]["scheduled"], 5)
        self.assertEqual(data["r1"]["complete"], 5)
        self.assertEqual(data["available"], 124)

    def test_device_management_cannot_create_a_comparison_or_a_network_observation(self):
        for i in (7,8):
            self.visits[i][3:] = ["unverified", "unverified", "no", "", "missing",
                                  "", "", "", *(["missing"] * 7)]
        data = self.run_report()
        self.assertEqual(data["accepted"], 16)
        self.assertEqual(data["available"], 112)
        for step in ("r1", "r2"):
            group = data[step]
            self.assertEqual(group["n"], 6)
            self.assertEqual(group["accepted"], 5)
            self.assertEqual(group["missing"], 1)
            self.assertEqual(group["complete"], 5)
            self.assertEqual(group["address"], {"same":5, "diff":0, "unverified":0})
            self.assertEqual(group["five"], 5)
            self.assertEqual(group["three"], 5)
            self.assertEqual(group["scheduled"], 5)
        self.visits[7][9] = "unverified"
        with self.assertRaises(InvalidLog):
            self.run_report()

    def test_exploratory_visits_never_expand_the_six_case_denominator(self):
        folder = self.folder / "exploratory"
        folder.mkdir()
        shutil.copy(lab.FOLDER / "exploratory" / "schedule.csv", folder)
        sessions = [["E0"+str(i), "iPhone 15", "iOS 17", "Safari", "yes", "yes", "yes", ""] for i in [1,2]]
        for name, keys, values in [
            ("sessions", "case device os browser ended cleared continuous note".split(), sessions),
            ("visits", lab.FIELDS, [[r[0].replace("S","E"), *r[1:]] for r in self.visits[:6]])
        ]:
            with (folder / (name+".csv")).open("w", newline="") as out:
                csv.writer(out).writerows([keys, *values])
        self.run_report()
        html = lab.render(self.folder)
        study=json.loads(html.split('id="observations">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(study["r1"]["n"], 6)
        self.assertEqual(study["exploratory"]["r1"]["n"], 2)
        self.assertEqual(study["exploratory"]["by_mode"]["private"]["r2"]["n"], 1)
        with self.assertRaises(InvalidLog):
            lab.report(folder)

    def test_schedule_alone_is_optional_but_incomplete_follow_up_is_an_error(self):
        self.run_report()
        folder = self.folder / "exploratory"
        folder.mkdir()
        shutil.copy(lab.FOLDER / "exploratory" / "schedule.csv", folder)
        self.assertNotIn("exploratory", lab.studies(self.folder))
        shutil.copy(self.folder / "visits.csv", folder)
        with self.assertRaises(InvalidLog):
            lab.studies(self.folder)

    def test_private_setup_blocked_before_any_ticket(self):
        for row in self.visits[-3:]:
            row[3:] = ["unverified","unverified","no","","missing","","","",*(["missing"]*7)]
        self.sessions[5][6] = "unverified"
        result = self.run_report()
        self.assertEqual(result["bookings"], 6)
        self.assertEqual(result["accepted"], 15)
        self.assertEqual(result["fresh_starts"], 5)
        self.assertEqual(result["r1"]["scheduled"], 5)
        self.assertEqual(result["r2"]["address"]["same"], 5)
        self.assertEqual(result["by_mode"]["private"]["r2"]["missing"], 1)
        self.assertEqual(result["fresh_starts_only"]["r1"]["n"], 5)

    def test_manager_notice_requires_observed_restriction_and_matching_missing_visits(self):
        path = self.folder / "availability.csv"
        path.write_text("case,device,os,stage,private,action,ended,cleared\n"
                        "S06,iPhone 17,iOS 26,before_start,managed_restriction,no_codes_issued,yes,yes\n")
        with self.assertRaises(InvalidLog):
            self.run_report()
        for row in self.visits[-3:]:
            row[3:] = ["unverified","unverified","no","","missing","","","",*(["missing"]*7)]
        self.assertEqual(self.run_report()["managed"], ["S06"])
        path.write_text(path.read_text().replace(",yes,yes", ",yes,no"))
        with self.assertRaises(InvalidLog):
            self.run_report()

    def test_fail_closed_on_corrupt_headers_order_private_context_or_impossible_display(self):
        for index, column, replacement in [(2, 6, "299"), (2, 6, "300"), (1, 6, "201"), (3, 4, "na"),
                                           (0, 11, "same"), (1, 12, "diff"), (1, 17, "diff"),
                                           (1, 11, "1"*64), (1, 1, "r2"), (2, 2, "normal")]:
            with self.subTest(index=index, column=column):
                original = self.visits[index][column]
                self.visits[index][column] = replacement
                with self.assertRaises(InvalidLog):
                    self.run_report()
                self.visits[index][column] = original

    def test_reject_rows_without_closure_or_complete_schedule(self):
        self.sessions[0][5] = "no"
        with self.assertRaises(InvalidLog):
            self.run_report()
        self.sessions[0][5] = "yes"
        self.visits.pop()
        with self.assertRaises(InvalidLog):
            self.run_report()

    def test_report_contains_only_validated_public_categories_and_no_session_notes(self):
        self.sessions[0][-1] = "Private operator note </script>"
        data = self.run_report()
        self.assertEqual(len(data["cases"]), 6)
        self.assertEqual(data["cases"][0]["r2"]["elapsed_s"], "410")
        text = lab.render(self.folder)
        self.assertNotIn("Private operator note", text)
        embedded = text.split('id="observations">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(embedded), data)
        self.assertNotIn("https://", text)
