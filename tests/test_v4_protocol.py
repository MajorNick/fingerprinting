"""All roster and protocol evidence here is fabricated."""

from collections import Counter, UserString
import unittest

from ops.v4_protocol import adjudicate, example, schedule, template


PUBLIC = {"visit", "slot", "trio", "ios", "start", "step", "case", "mode", "connection"}
INVENTORY = {"slot", "device", "profile", "matched"}
VISIT = {"visit", "outcome", "second", "marker", "edge", "connection", "consent",
         "continuity", "native", "closed", "newness"}


class RosterTests(unittest.TestCase):
    def test_enroll_eight_before_two_counterbalanced_returns_and_four_unseen(self):
        rows = schedule()
        enrolled = ["T1A", "T1B", "T2A", "T2B", "T3A", "T3B", "T4A", "T4B"]
        unseen = ["T1C", "T2C", "T3C", "T4C"]
        self.assertEqual([r["visit"] for r in rows],
                         [f"{s}-{step}" for step in range(3) for s in enrolled]
                         + [f"{s}-0" for s in unseen])
        self.assertEqual(Counter(r["case"] for r in rows),
                         {"anchor": 8, "N-S": 4, "N-C": 4, "P-S": 4, "P-C": 4, "U": 4})
        for r in rows:
            self.assertEqual(r.keys(), PUBLIC)
            self.assertIs(type(r["step"]), int)
            self.assertIs(type(r["ios"]), int)
            self.assertEqual(r["visit"], f"{r['slot']}-{r['step']}")
            self.assertEqual(r["trio"], r["slot"][:2])
        groups = [("T1", 18, "normal", "N"), ("T2", 18, "private", "P"),
                  ("T3", 26, "normal", "N"), ("T4", 26, "private", "P")]
        for trio, ios, start, prefix in groups:
            ordered = [(r["ios"], r["start"], r["case"], r["mode"], r["connection"])
                       for r in rows if r["trio"] == trio]
            self.assertEqual(ordered, [
                (ios, start, "anchor", start, "wifi"),
                (ios, start, "anchor", start, "wifi"),
                (ios, start, prefix + "-S", "private", "wifi"),
                (ios, start, prefix + "-C", "private", "cellular"),
                (ios, start, prefix + "-C", "private", "cellular"),
                (ios, start, prefix + "-S", "private", "wifi"),
                (ios, "unseen", "U", "private", "wifi"),
            ])

    def test_blank_template_cannot_attest_anything(self):
        panel = template()
        self.assertEqual(panel.keys(), {"inventory", "visits"})
        for key, field, keys in [("inventory", "slot", INVENTORY), ("visits", "visit", VISIT)]:
            ids = [row[field] for row in panel[key]]
            self.assertEqual(sorted(ids), sorted({r[field] for r in schedule()}))
            for row in panel[key]:
                self.assertEqual(row.keys(), keys)
                self.assertTrue(all(row[k] is None for k in keys - {field}))
        with self.assertRaises(ValueError):
            adjudicate(panel)

    def test_complete_example_is_reordered_by_assignment_without_private_fields(self):
        panel = example()
        aliases = [row[k] for row in panel["inventory"] for k in ("device", "profile")]
        self.assertEqual(len(set(aliases)), 24)
        panel["inventory"].reverse()
        panel["visits"].reverse()
        self.assertEqual(adjudicate(panel), [dict(r, status="valid", reason=None) for r in schedule()])

    def test_missing_extra_and_duplicate_positions_and_fields_are_rejected(self):
        for key, field, keys in [("inventory", "slot", INVENTORY), ("visits", "visit", VISIT)]:
            for change in (lambda rows: rows.pop(), lambda rows: rows.append(rows[0]),
                           lambda rows: rows[-1].update({field: rows[0][field]}),
                           lambda rows: rows[0].update({field: "other"}),
                           lambda rows: rows[0].update(extra="other")):
                panel = example()
                change(panel[key])
                with self.subTest(key=key), self.assertRaises(ValueError):
                    adjudicate(panel)
            for k in keys:
                panel = example()
                del panel[key][0][k]
                with self.subTest(key=k), self.assertRaises(ValueError):
                    adjudicate(panel)

    def test_aliases_must_be_opaque_and_independent_across_all_trios(self):
        for field in ("device", "profile"):
            first = example()["inventory"][0]
            for alias in [first["device"], first["profile"], "", "private name", "a" * 15,
                          "1" * 17, "a" * 16 + "\n", "F" * 16, "０" * 16, 7, None, []]:
                panel = example()
                panel["inventory"][-1][field] = alias
                with self.subTest(field=field, alias=alias):
                    with self.assertRaises(ValueError) as failure:
                        adjudicate(panel)
                    self.assertNotIn("private name", str(failure.exception))


def visit(panel, key):
    return next(v for v in panel["visits"] if v["visit"] == key)


def finding(panel, key):
    row = next(r for r in adjudicate(panel) if r["visit"] == key)
    return row["status"], row["reason"]


def absent(panel, key, outcome):
    visit(panel, key).update(visit(template(), key), outcome=outcome)


class EvidenceTests(unittest.TestCase):
    def test_invalid_types_and_out_of_wave_seconds_are_refused_safely(self):
        for panel in [None, [], {}, dict(example(), private="sensitive"),
                      dict(example(), inventory={}), dict(example(), visits=[None] * 28)]:
            with self.assertRaises(ValueError):
                adjudicate(panel)
        for field, values in [
            ("visit", [None, []]), ("outcome", ["valid", "sensitive", None, []]),
            ("second", [True, -1, 172800, 300.0, "300"]),
            ("marker", ["same", None, {}, UserString("fresh")]),
            ("connection", ["cell", None, [], UserString("wifi")]),
            ("edge", ["changed", None, {}, UserString("same")]),
            ("consent", [1]), ("native", ["yes"]), ("closed", [0]), ("continuity", [1.0]),
        ]:
            for value in values:
                panel = example()
                visit(panel, "T3B-1")[field] = value
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError) as failure:
                        adjudicate(panel)
                    self.assertNotIn("sensitive", str(failure.exception))
        panel = example()
        panel["inventory"][2]["matched"] = 1
        with self.assertRaises(ValueError):
            adjudicate(panel)
        panel = example()
        visit(panel, "T1C-0").update(second=172799)
        self.assertEqual(finding(panel, "T1C-0"), ("valid", None))

    def test_inapplicable_fields_must_be_null(self):
        for key, change in [("T1A-0", dict(closed=True)), ("T1A-0", dict(edge="same")),
                            ("T2B-0", dict(newness=False)), ("T2B-1", dict(newness=True)),
                            ("T4C-0", dict(edge="unverified")), ("T4C-0", dict(edge="diff")),
                            ("T4C-0", dict(newness=1))]:
            panel = example()
            visit(panel, key).update(change)
            with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                adjudicate(panel)

    def test_both_return_windows_use_own_anchor_and_include_endpoints(self):
        for step, elapsed, expected in [(1, 299, "deviation"), (1, 300, "valid"),
                                        (2, 1800, "valid"), (2, 1801, "deviation")]:
            panel = example()
            key = f"T4B-{step}"
            visit(panel, key)["second"] = visit(panel, "T4B-0")["second"] + elapsed
            with self.subTest(elapsed=elapsed):
                self.assertEqual(finding(panel, key)[0], expected)

    def test_reversed_equal_and_unknown_return_order(self):
        for first, expected in [(501, "deviation"), (500, "deviation"), (None, "unverified")]:
            panel = example()
            visit(panel, "T1A-1")["second"] = first
            visit(panel, "T1A-2")["second"] = 500
            with self.subTest(first=first):
                self.assertEqual(finding(panel, "T1A-2")[0], expected)

    def test_continuity_loss_on_reversed_or_tied_returns_excludes_the_later_attempt(self):
        for value in (False, None):
            for when in (350, 360, 361):
                panel = example()
                visit(panel, "T1A-1").update(second=360)
                visit(panel, "T1A-2").update(second=when, continuity=value)
                panel["visits"].reverse()
                with self.subTest(when=when, continuity=value):
                    self.assertEqual(finding(panel, "T1A-0"), ("valid", None))
                    self.assertEqual(finding(panel, "T1B-1"), ("valid", None))
                    first = finding(panel, "T1A-1")
                    second = finding(panel, "T1A-2")
                    lost = ("unverified", "continuity_unverified")
                    if when <= 360:
                        self.assertEqual((first, second), (lost, ("deviation", "out_of_order")))
                    else:
                        self.assertEqual((first, second), (("valid", None), lost))

    def test_lost_continuity_cannot_hide_known_pool_or_window_deviations(self):
        for when, reason in [(0, "before_pool"), (70, "before_pool"), (299, "outside_window")]:
            panel = example()
            visit(panel, "T1A-1").update(second=when, continuity=False)
            with self.subTest(when=when):
                self.assertEqual(finding(panel, "T1A-1"), ("deviation", reason))
                self.assertEqual(finding(panel, "T1A-2")[0], "unverified")
                self.assertEqual(finding(panel, "T1A-0")[0], "unverified" if when == 0 else "valid")

    def test_query_must_be_strictly_after_every_anchor_including_other_trios(self):
        for key in ("T1A-1", "T1B-2", "T1C-0"):
            for gap, expected in [(-1, "deviation"), (0, "deviation"), (1, "valid")]:
                panel = example()
                visit(panel, "T4A-0")["second"] = visit(panel, key)["second"] - gap
                with self.subTest(key=key, gap=gap):
                    self.assertEqual(finding(panel, key)[0], expected)

    def test_transport_and_edge_are_checked_separately_without_reassignment(self):
        for key, field, wrong in [
            ("T1A-0", "connection", "cellular"), ("T1C-0", "connection", "cellular"),
            ("T1A-1", "connection", "cellular"), ("T2A-2", "connection", "wifi"),
            ("T3B-1", "edge", "same"), ("T4B-2", "edge", "diff"),
        ]:
            for value, status in [(wrong, "deviation"), ("unverified", "unverified")]:
                panel = example()
                visit(panel, key)[field] = value
                result = adjudicate(panel)
                with self.subTest(key=key, field=field, value=value):
                    self.assertEqual([{k: r[k] for k in PUBLIC} for r in result], schedule())
                    row = next(r for r in result if r["visit"] == key)
                    self.assertEqual(row["status"], status)
                    self.assertIn(field, row["reason"])

    def test_known_errors_and_missing_proof_remain_ineligible(self):
        for key, field in [("T2A-0", "closed"), ("T1A-1", "closed"), ("T1C-0", "newness"),
                           ("T1C-0", "consent"), ("T1B-2", "native"), ("T1A-0", "matched")]:
            for value, status in [(False, "deviation"), (None, "unverified")]:
                panel = example()
                record = panel["inventory"][0] if field == "matched" else visit(panel, key)
                record[field] = value
                with self.subTest(key=key, field=field, value=value):
                    self.assertEqual(finding(panel, key)[0], status)
        for key in ("T2B-0", "T2A-1", "T3C-0"):
            panel = example()
            visit(panel, key)["second"] = None
            self.assertEqual(finding(panel, key)[0], "unverified")

    def test_present_marker_and_witnessed_or_unwitnessed_marker_failure(self):
        for key in ("T1A-0", "T2A-0", "T2A-2", "T2C-0"):
            panel = example()
            row = visit(panel, key)
            row.update(marker="present")
            self.assertEqual(finding(panel, key), ("deviation", "marker_present"))
            row.update(marker="unverified", closed=None)
            self.assertEqual(finding(panel, key)[0], "unverified")
            row.update(closed=True)
            self.assertEqual(finding(panel, key), ("valid", "marker_unverified"))

    def test_witnessed_failures_remain_eligible_only_with_the_same_independent_proof(self):
        for key in ("T2A-0", "T1A-1", "T4C-0"):
            panel = example()
            row = visit(panel, key)
            row.update(outcome="collection_failed", marker="unverified")
            self.assertEqual(finding(panel, key), ("collection_failed", "marker_unverified"))
            self.assertEqual(finding(panel, "T2A-1")[0], "valid")
            row.update(connection="unverified")
            self.assertEqual(finding(panel, key)[0], "unverified")
            row.update(marker="present")
            self.assertEqual(finding(panel, key)[0], "deviation")

    def test_original_dispositions_and_missing_anchor_cannot_be_upgraded(self):
        for outcome in ("unverified", "deviation", "no_show", "declined"):
            panel = example()
            if outcome in ("no_show", "declined"):
                absent(panel, "T3B-0", outcome)
            else:
                visit(panel, "T3B-0")["outcome"] = outcome
            self.assertEqual(finding(panel, "T3B-0")[0], outcome)
            for key in ("T3B-1", "T3B-2"):
                self.assertEqual(finding(panel, key), ("unverified", "missing_anchor"))
            self.assertEqual(finding(panel, "T1B-1")[0], "valid")

    def test_lost_continuity_survives_other_errors_and_later_confirmations(self):
        for value in (False, None):
            panel = example()
            visit(panel, "T1A-1").update(continuity=value, outcome="collection_failed")
            self.assertEqual(finding(panel, "T1A-1")[0], "unverified")
            self.assertEqual(finding(panel, "T1A-2")[0], "unverified")
            self.assertEqual(finding(panel, "T1B-2")[0], "valid")
            visit(panel, "T1A-1").update(outcome="deviation")
            self.assertEqual(finding(panel, "T1A-1")[0], "deviation")
            self.assertEqual(finding(panel, "T1A-2")[0], "unverified")
            visit(panel, "T1A-1").update(outcome="observed", marker="present")
            self.assertEqual(finding(panel, "T1A-1"), ("deviation", "marker_present"))
            self.assertEqual(finding(panel, "T1A-2")[0], "unverified")

    def test_nonattempts_require_blank_proof_and_do_not_fake_a_first_return(self):
        for outcome in ("no_show", "declined", "withdrawn"):
            panel = example()
            visit(panel, "T1A-1")["outcome"] = outcome
            with self.assertRaises(ValueError):
                adjudicate(panel)
            absent(panel, "T1A-1", outcome)
            if outcome == "declined":
                visit(panel, "T1A-1")["consent"] = False
            self.assertEqual(finding(panel, "T1A-1")[0], outcome)
            if outcome != "withdrawn":
                self.assertEqual(finding(panel, "T1A-2")[0], "valid")

    def test_withdrawal_suppresses_every_position_for_that_unit_in_both_directions(self):
        for key in ("T4B-0", "T4B-1", "T4B-2", "T4C-0"):
            panel = example()
            absent(panel, key, "withdrawn")
            for row in adjudicate(panel):
                expected = "withdrawn" if row["slot"] == key[:3] else "valid"
                self.assertEqual(row["status"], expected)
