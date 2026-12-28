"""Artificial, adjudicated visits for the fixed eight-enrollment challenge."""

import random
import unittest

from study.v4 import audit, enrollment


def reading(display):
    # Only display differs across these otherwise identical artificial phones.
    groups = [dict(status="available", token=f"{value:064x}") for value in (20, display, 22, 23)]
    return dict(version=1, groups=[*groups, dict(status="skipped")])


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.observations = {}
        for number, start in enumerate(("normal", "private", "normal", "private"), 1):
            trio = f"T{number}"
            arm = "N" if start == "normal" else "P"
            for letter, cases in (("A", ("anchor", arm + "-S", arm + "-C")),
                                  ("B", ("anchor", arm + "-C", arm + "-S")),
                                  ("C", ("U",))):
                slot = trio + letter
                for step, case in enumerate(cases):
                    visit = f"{slot}-{step}"
                    self.rows.append(dict(
                        visit=visit, slot=slot, trio=trio, ios=18 if number <= 2 else 26,
                        start="unseen" if case == "U" else start, step=step, case=case,
                        mode=start if case == "anchor" else "private",
                        connection="cellular" if case.endswith("-C") else "wifi",
                        status="valid", reason=None))
                    self.observations[visit] = reading(3 * number + "ABC".index(letter))

    def dispose(self, visit, status):
        row = next(row for row in self.rows if row["visit"] == visit)
        row.update(status=status, reason="private-detail")
        del self.observations[visit]

    def preflight(self):
        anchors = [r for r in self.rows if r["case"] == "anchor"]
        readings = {r["visit"]: self.observations[r["visit"]] for r in anchors
                    if r["status"] == "valid"}
        return enrollment(anchors, readings)

    def test_shuffled_visits_and_evidence_yield_only_case_and_enrollment_totals(self):
        expected = dict(
            pool_complete=True,
            enrollment={
                "all": dict(planned=8, verified=8, unique=8, incomplete=0, ambiguous=0, ceiling=1.),
                "normal": dict(planned=4, verified=4, unique=4, incomplete=0, ambiguous=0, ceiling=1.),
                "private": dict(planned=4, verified=4, unique=4, incomplete=0, ambiguous=0, ceiling=1.),
            },
            cases={case: dict(planned=4, attempted=4, valid=4, scoreable=4, correct=4, wrong=0,
                              unknown=0, false_links=0, conservative_total=4, conservative_errors=0,
                              reasons={}) for case in ("N-S", "N-C", "P-S", "P-C", "U")})
        expected["cases"]["U"].update(correct=0, unknown=4, reasons={"no_match": 4})
        for seed in range(3):
            random.Random(seed).shuffle(self.rows)
            self.observations = dict(reversed(self.observations.items()))
            self.assertEqual(audit(self.rows, self.observations), expected)

    def test_all_members_of_same_and_cross_arm_duplicates_count_in_both_reports(self):
        for slot in ("T1B", "T4B"):
            for step in range(3):
                self.observations[f"{slot}-{step}"] = self.observations["T1A-0"]
        report = audit(self.rows, self.observations)
        expected = {
            "all": dict(planned=8, verified=8, unique=5, incomplete=0, ambiguous=3, ceiling=5/8),
            "normal": dict(planned=4, verified=4, unique=2, incomplete=0, ambiguous=2, ceiling=2/4),
            "private": dict(planned=4, verified=4, unique=3, incomplete=0, ambiguous=1, ceiling=3/4),
        }
        self.assertEqual(self.preflight(), expected)
        self.assertEqual(report["enrollment"], expected)
        for case, ties in (("N-S", 2), ("N-C", 2), ("P-S", 1), ("P-C", 1)):
            result = report["cases"][case]
            self.assertEqual(result["reasons"], {"tie": ties})
            self.assertEqual((result["correct"], result["unknown"], result["scoreable"]),
                             (4 - ties, ties, 4))

    def test_eighth_candidate_can_take_a_wrong_return_and_an_unseen_phone(self):
        self.observations["T1A-1"] = self.observations["T4B-0"]
        self.observations["T1C-0"] = self.observations["T4B-0"]
        cases = audit(self.rows, self.observations)["cases"]
        self.assertEqual(cases["N-S"], dict(planned=4, attempted=4, valid=4, scoreable=4,
                                            correct=3, wrong=1, unknown=0, false_links=0,
                                            conservative_total=4, conservative_errors=1, reasons={}))
        self.assertEqual(cases["U"], dict(planned=4, attempted=4, valid=4, scoreable=4,
                                          correct=0, wrong=0, unknown=3, false_links=1,
                                          conservative_total=4, conservative_errors=1,
                                          reasons={"no_match": 3}))

    def test_unavailable_groups_never_match_or_form_duplicate_records(self):
        for visit in ("T1A-0", "T2A-0", "T1A-1", "T1C-0"):
            self.observations[visit]["groups"][:4] = [{"status": "blocked"}] * 4
        self.observations["T3A-1"]["groups"][3] = {"status": "timeout"}
        report = audit(self.rows, self.observations)
        self.assertEqual(report["enrollment"]["all"], dict(
            planned=8, verified=8, unique=6, ambiguous=0, incomplete=2, ceiling=6/8))
        self.assertEqual(report["cases"]["N-S"]["reasons"], {"missing": 2})
        self.assertEqual(report["cases"]["N-C"]["reasons"], {"no_match": 1})
        self.assertEqual(report["cases"]["U"]["reasons"], {"missing": 1, "no_match": 3})

    def test_verified_failures_stay_in_the_pool_and_query_denominators(self):
        self.dispose("T1A-0", "collection_failed")
        self.dispose("T1B-1", "collection_failed")
        self.dispose("T1C-0", "collection_failed")
        report = audit(self.rows, self.observations)
        self.assertTrue(report["pool_complete"])
        self.assertEqual(self.preflight(), report["enrollment"])
        self.assertEqual(report["enrollment"]["normal"], dict(
            planned=4, verified=4, unique=3, ambiguous=0, incomplete=1, ceiling=3/4))
        self.assertEqual(report["cases"]["N-C"], dict(
            planned=4, attempted=4, valid=4, scoreable=3, correct=2, wrong=0, unknown=2,
            false_links=0, conservative_total=4, conservative_errors=2,
            reasons={"collection_failed": 1, "no_match": 1}))
        self.assertEqual(report["cases"]["U"], dict(
            planned=4, attempted=4, valid=4, scoreable=3, correct=0, wrong=0, unknown=4,
            false_links=0, conservative_total=4, conservative_errors=0,
            reasons={"collection_failed": 1, "no_match": 3}))

    def test_unresolved_attempts_only_add_conservative_errors(self):
        self.dispose("T2B-2", "deviation")
        self.dispose("T2A-1", "unverified")
        self.dispose("T4A-1", "no_show")
        self.dispose("T1C-0", "unverified")
        self.dispose("T2C-0", "declined")
        self.dispose("T3C-0", "withdrawn")
        self.dispose("T4C-0", "expired")
        cases = audit(self.rows, self.observations)["cases"]
        self.assertEqual(cases["P-S"], dict(
            planned=4, attempted=3, valid=1, scoreable=1, correct=1, wrong=0, unknown=0,
            false_links=0, conservative_total=3, conservative_errors=2, reasons={}))
        self.assertEqual(cases["U"], dict(
            planned=4, attempted=1, valid=0, scoreable=0, correct=0, wrong=0, unknown=0,
            false_links=0, conservative_total=1, conservative_errors=1, reasons={}))

    def test_one_unverified_enrollment_suppresses_all_decisions_and_ceilings(self):
        self.dispose("T4B-0", "unverified")
        self.dispose("T1C-0", "no_show")
        self.dispose("T2C-0", "deviation")
        report = audit(self.rows, self.observations)
        self.assertFalse(report["pool_complete"])
        self.assertEqual(self.preflight(), report["enrollment"])
        self.assertEqual(report["enrollment"]["all"], dict(
            planned=8, verified=7, unique=7, ambiguous=0, incomplete=0, ceiling=None))
        for group in report["enrollment"].values():
            self.assertIsNone(group["ceiling"])
        for case, result in report["cases"].items():
            self.assertEqual(result, dict(
                planned=4, attempted=3 if case == "U" else 4, valid=2 if case == "U" else 4,
                scoreable=0, correct=None, wrong=None, unknown=None, false_links=None,
                conservative_total=None, conservative_errors=None, reasons={}))

    def test_require_exact_valid_visit_set_even_when_pool_is_unverified(self):
        self.dispose("T1B-0", "unverified")
        self.dispose("T2C-0", "collection_failed")
        for key in ("private-detail", "T1B-0", "T2C-0"):
            with self.subTest(key=key), self.assertRaises(ValueError) as exc:
                audit(self.rows, {**self.observations, key: reading(1)})
            self.assertNotIn("private-detail", str(exc.exception))
        del self.observations["T1A-1"]
        with self.assertRaises(ValueError):
            audit(self.rows, self.observations)

    def test_malformed_evidence_and_any_unskipped_canvas_are_rejected(self):
        for group in ({"status": "available", "token": "a" * 64}, {"status": "blocked"},
                      {"status": "skipped", "extra": "private-detail"}):
            self.observations["T4C-0"]["groups"][4] = group
            with self.subTest(group=group), self.assertRaises(ValueError) as exc:
                audit(self.rows, self.observations)
            self.assertNotIn("private-detail", str(exc.exception))
        self.observations["T4C-0"] = reading(1)
        self.observations["T1A-0"]["groups"][0]["token"] = "private-detail"
        with self.assertRaises(ValueError) as exc:
            self.preflight()
        self.assertNotIn("private-detail", str(exc.exception))

    def test_only_the_frozen_full_schedule_or_anchor_preflight_is_accepted(self):
        with self.assertRaises(ValueError):
            enrollment(self.rows, self.observations)
        first, *rest = self.rows
        for rows in (rest, [rest[0], *rest], [*self.rows, first]):
            with self.assertRaises(ValueError):
                audit(rows, self.observations)
        for change in (dict(slot="T4B"), dict(start="private"), dict(case="U"), dict(status=[]),
                       dict(visit="private-detail"), dict(extra="private-detail")):
            with self.subTest(change=change), self.assertRaises(ValueError) as exc:
                audit([{**first, **change}, *rest], self.observations)
            self.assertNotIn("private-detail", str(exc.exception))
