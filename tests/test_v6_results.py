"""Check the retired assisted Android release using only published aggregates."""
import csv
from itertools import product
from pathlib import Path
import unittest


PUBLIC = Path(__file__).resolve().parents[1] / "docs/study/v6"
RUNS = ("first_study", "replication")
ABSENT = ("remove_own", "withheld", "enrollment_removal")
SCOPES = ("full", "chronological", *ABSENT)
METHODS = ("C4", "C4M")
PROCEDURE = ("source", "operation", "choices")


class AssistedAndroidRelease(unittest.TestCase):
    def table(self, name, keys, fields):
        data = {}
        with (PUBLIC / f"android-{name}.csv").open(encoding="utf8", newline="") as f:
            rows = csv.DictReader(f, strict=True)
            self.assertEqual(rows.fieldnames, fields.split())
            for row in rows:
                self.assertNotIn(None, row)
                self.assertNotIn(None, row.values())
                key = tuple(row[k] for k in keys)
                self.assertNotIn(key, data)
                for field, value in row.items():
                    if field not in (*keys, *PROCEDURE, "decision", "tie_to_wrong_rate"):
                        self.assertRegex(value, r"\A(0|[1-9][0-9]*)\Z")
                        row[field] = int(value)
                data[key] = row
        return data

    def supplement(self, name, scopes, fields):
        rows = self.table(name, ("run", "search"), "run source operation choices search " + fields)
        self.assertEqual(set(rows), set(product(RUNS, scopes)))
        for row in rows.values():
            self.assertEqual(tuple(row[k] for k in PROCEDURE), ("supervised", "assisted", "standing"))
        return rows

    def transitions(self):
        return self.supplement("transitions", SCOPES, "eligible gained_correct lost_correct "
                               "wrong_avoided new_wrong residual_wrong changed_wrong")

    def setUp(self):
        self.coverage = self.table("coverage", ("run",),
            "run cleared_bookings planned_visits attempted confirmed strict_core strict_with_major "
            "normal_starts reloads private_returns withheld missing complete_sequences decision")
        self.search = self.table("searches", ("run", "search", "method"),
            "run search method planned eligible complete reduced excluded correct wrong abstained ties no_match")

    def test_visits_including_the_two_unscored_runs(self):
        expected = {
            "checkpoint": (2, 0, 0, 0, 4, "failed"),
            "diagnostic": (2, 2, 2, 0, 0, "procedure_passed"),
            "first_study": (15, 15, 15, 3, 0, "replicate_feature"),
            "replication": (15, 15, 14, 3, 1, "inconclusive"),
        }
        self.assertEqual(set(self.coverage), {(r,) for r in expected})
        stages = ("normal_starts", "reloads", "private_returns", "withheld")
        for (run,), c in self.coverage.items():
            with self.subTest(run=run):
                self.assertEqual(tuple(c[k] for k in (*stages, "missing", "decision")), expected[run])
                self.assertEqual(c["planned_visits"], 48 if run in RUNS else 6)
                self.assertEqual(c["cleared_bookings"], c["normal_starts"] + c["withheld"])
                self.assertEqual(c["complete_sequences"], c["private_returns"])
                visits = sum(c[k] for k in stages)
                self.assertEqual(visits + c["missing"], c["planned_visits"])
                for field in ("attempted", "confirmed", "strict_core", "strict_with_major"):
                    self.assertEqual(c[field], visits)

    def test_exact_searches_keep_the_missing_return_out_of_eligible_counts(self):
        self.assertEqual(set(self.search), set(product(RUNS, SCOPES, METHODS)))
        for (run, scope, method), s in self.search.items():
            with self.subTest(run=run, scope=scope, method=method):
                stage = {"withheld": "withheld", "enrollment_removal": "normal_starts"}.get(
                    scope, "private_returns")
                self.assertEqual(s["eligible"], self.coverage[run,][stage])
                self.assertEqual(s["planned"], 3 if scope == "withheld" else 15)
                self.assertEqual(s["eligible"] + s["excluded"], s["planned"])
                self.assertEqual((s["complete"], s["reduced"]), (s["eligible"], 0))
                self.assertEqual(s["eligible"], s["correct"] + s["wrong"] + s["abstained"])
                self.assertEqual(s["abstained"], s["ties"] + s["no_match"])
                if scope in ABSENT:
                    self.assertEqual(s["correct"], 0)
                else:
                    self.assertEqual((s["wrong"], s["no_match"]), (0, 2))

    def test_paired_changes_reconcile_with_both_methods(self):
        # The release reports no losses, no new wrong links and unchanged
        # rivals for the two first-study errors. Margins alone cannot prove this.
        changes = self.transitions()
        for (run, scope), t in changes.items():
            with self.subTest(run=run, scope=scope):
                a, b = (self.search[run, scope, m] for m in METHODS)
                self.assertEqual(t["eligible"], a["eligible"])
                self.assertEqual(t["eligible"], b["eligible"])
                self.assertEqual((t["lost_correct"], t["new_wrong"], t["changed_wrong"]), (0, 0, 0))
                self.assertEqual(t["gained_correct"] - t["lost_correct"], b["correct"] - a["correct"])
                self.assertEqual(t["gained_correct"], a["ties"] - b["ties"])
                self.assertEqual(t["wrong_avoided"] - t["new_wrong"], a["wrong"] - b["wrong"])
                self.assertEqual(t["residual_wrong"], b["wrong"])
        for run, full, earlier, best in (("first_study", (4, 11), (9, 12), 11),
                                         ("replication", (8, 12), (10, 12), 13)):
            for scope, expected in (("full", full), ("chronological", earlier)):
                self.assertEqual(tuple(self.search[run, scope, m]["correct"] for m in METHODS), expected)
            enhanced = self.search[run, "full", "C4M"]
            self.assertEqual(enhanced["correct"] + enhanced["excluded"], best)

    def test_absent_original_candidate_counts_and_undefined_rates(self):
        rows = self.supplement("opportunities", ABSENT,
            "c4_zero c4_one c4_two_or_more tie_to_wrong tie_to_wrong_rate")
        changes = self.transitions()
        for (run, scope), row in rows.items():
            with self.subTest(run=run, scope=scope):
                c4 = self.search[run, scope, "C4"]
                # Complete evidence, no genuine reference. A unique hit is
                # already wrong. Only a tie could become a new wrong link.
                bins = row["c4_zero"], row["c4_one"], row["c4_two_or_more"]
                self.assertEqual(bins, (c4["no_match"], c4["wrong"], c4["ties"]))
                self.assertEqual(sum(bins), c4["eligible"])
                self.assertEqual(row["tie_to_wrong"], changes[run, scope]["new_wrong"])
                self.assertEqual((row["tie_to_wrong"], row["c4_two_or_more"]), (0, 0))
                self.assertEqual(row["tie_to_wrong_rate"], "no opportunities")
                if scope == "withheld":
                    self.assertEqual(bins, (3, 0, 0))
                if scope == "remove_own":
                    self.assertEqual((row["c4_one"], changes[run, scope]["residual_wrong"]),
                                     (9, 2) if run == "first_study" else (4, 0))

    def test_original_recommendations_include_pair_evidence_and_completeness(self):
        # Public historical-pair counts in results.md. Neither run had missing
        # starts or majors, new collisions or enrollment classes larger than two.
        changes = self.transitions()
        for run, separate, tied, unverified, unstable, repeated, both_unique in (
            ("first_study", 5, 1, 0, 1, 3, 3),
            ("replication", 7, 0, 1, 1, 1, 1),
        ):
            with self.subTest(run=run):
                assessable = tied + unstable + repeated
                self.assertEqual(separate + unverified + assessable, 10)
                self.assertEqual(assessable, 5 if run == "first_study" else 2)
                self.assertEqual(both_unique, repeated)
                self.assertLessEqual(2 * both_unique, changes[run, "full"]["gained_correct"])
                self.assertEqual(self.search[run, "enrollment_removal", "C4"]["wrong"],
                                 2 * (assessable + unverified))
                self.assertEqual(self.search[run, "enrollment_removal", "C4M"]["wrong"], 2 * tied)
                c, full = self.coverage[run,], changes[run, "full"]
                primary = ("full", "remove_own", "withheld")
                new_wrong = any(changes[run, s]["new_wrong"] for s in primary)
                if c["strict_with_major"] != 48 or not assessable:
                    decision = "inconclusive"
                elif (both_unique and full["gained_correct"] > full["lost_correct"]
                      and not full["lost_correct"] and not new_wrong):
                    decision = "replicate_feature"
                else:
                    decision = "do_not_advance"
                self.assertEqual(c["decision"], decision)
