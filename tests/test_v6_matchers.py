"""Anonymous examples. No catalog, booking metadata or answer keys enter a score."""
from fractions import Fraction as F
from itertools import permutations
import random
import unittest

from study.types import Decision


def reading(*values, major=1):
    from study.v6.types import Reading
    return Reading(tuple(None if v is None else f"{v:064x}"
                         for v in (*[v for n in values for v in (n, n)], major)))


class Matcher(unittest.TestCase):
    def test_strict_input_and_component_pairs(self):
        from study.v6.types import FIELDS, parse
        fields = {f: dict(status="available", token="b"*64) for f in FIELDS}
        obj = dict(version=6, fields=fields)
        a = parse(obj, True)
        self.assertEqual(len(a.groups), 4)
        self.assertTrue(a.complete)
        for f in FIELDS:
            for invalid in (dict(status="blocked", token=None), dict(status="available"),
                            dict(status="available", token="x"*64), dict(status="skipped"),
                            dict(status="fake"), dict(status="absent", hidden=True)):
                with self.subTest(f=f, invalid=invalid), self.assertRaises(ValueError):
                    parse(dict(obj, fields={**fields, f: invalid}), True)
        for key in ("model", "mode", "time", "truth", "address"):
            with self.assertRaises(ValueError):
                parse({**obj, key: "extra"}, True)
        with self.assertRaises(ValueError):
            parse(obj, False)
        fields["androidMajor"] = dict(status="skipped")
        fields["depth"] = dict(status="error")
        b = parse(obj, False)
        self.assertIsNone(b.groups[1])
        self.assertIsNone(b.major)
        self.assertIsNone(b.key())
        self.assertEqual(b.groups[2], a.groups[2])
        self.assertTrue(a.complete)

    def test_mandatory_abstentions_and_sole_wrong_rival(self):
        from study.v6.exact import exact
        a = reading(1, 1, 1, 1)
        b = reading(1, 1, 1, 1, major=2)
        c = reading(1, 1, 1, 1, major=None)
        x = reading(2, 1, 1, 1, major=None)
        y = reading(1, None, 1, 1)
        for method, query, pool, winner, reason in (
            ("C4", a, [a, b], None, "tie"), ("C4", a, [b], "0", "unique"),
            ("C4M", a, [a, b], "0", "unique"), ("C4M", a, [a, c], None, "missing_rival_major"),
            ("C4M", a, [c], None, "missing_rival_major"), ("C4M", c, [a], None, "missing_major"),
            ("C4M", a, [x, b], None, "no_match"), ("C4M", a, [a, x], "0", "unique"),
            ("C4M", a, [a, a], None, "tie"), ("C4M", y, [y], None, "missing"),
            ("C4", a, [y], None, "no_match"), ("C4", y, [a, y], None, "missing"),
            ("C3", y, [a], "0", "unique"),
        ):
            for order in permutations(enumerate(pool)):
                with self.subTest(method=method, reason=reason):
                    self.assertEqual(exact(method, query, {str(i): v for i, v in order}),
                                     Decision(winner, reason))

    def test_binary_fit_parity_on_invented_balanced_groups(self):
        from study.v6.weighted import fit
        from study.v6.exact import legacy
        from study.weighted import fit_binary
        from tests.test_weighted import fit_inputs
        refs = [reading(1, i, i % 2, i or None) for i in range(10)]
        queries = [reading(1, i, i % 3, i) for i in range(10)]
        weights = fit(tuple(zip(refs, queries)))
        oracle = fit_binary(*fit_inputs(list(map(legacy, refs)), list(map(legacy, queries))))
        self.assertEqual(weights.ratios, oracle.ratios[:4])
        self.assertEqual(weights.ratios[0], (1, 1))
        self.assertEqual(weights.support["display"]["same"], [10, 0])
        self.assertEqual(weights.support["display"]["different"], [0, 90])
        self.assertEqual(weights.support["region"]["same"], [9, 0])
        with self.assertRaises(ValueError):
            fit(tuple(zip(refs, queries))[:-1])

    def test_threshold_margin_and_missing_runner_up(self):
        from study.v6.weighted import decide, fit
        a, b, c = reading(1, 1, 1, 1), reading(2, 1, 1, 1), reading(1, None, 1, None)
        neutral = (F(1), F(1))
        model = ((F(3), F(3, 2)), neutral, neutral, None)
        for pool, ratios, size, reason in (
            ({"a": a}, model, 1, "insufficient"),
            ({"a": a, "b": c}, model, 2, "insufficient"),
            ({"a": a, "b": b}, model, 3, "incomplete_gallery"),
            ({"a": a, "b": b}, model, 2, "unique"),
            ({"a": a, "b": a}, model, 2, "tie"),
            ({"a": a, "b": b}, ((F(3), F(151,100)), *model[1:]), 2, "margin"),
            ({"a": a, "b": b}, ((F(299,100), F(1)), *model[1:]), 2, "threshold"),
            ({"a": a, "b": b}, fit(((a, a),)*10).ratios, 2, "tie"),
        ):
            for order in permutations(pool.items()):
                result = decide(a, dict(order), ratios, size)
                self.assertEqual(result.reason, reason)
                self.assertEqual(result.ref_id, "a" if reason == "unique" else None)
        self.assertEqual(decide(a, {"a": a, "b": b}, ((F(1), F(1,3)), *model[1:]), 2,
                                minimum=0).reason, "threshold")

    def test_500_seeded_panels_against_combinatorial_oracle(self):
        from study.v6.exact import exact
        from study.v6.metrics import enrollment, transitions
        from study.v6.evaluate import earlier
        rng = random.Random(20261231)
        for trial in range(500):
            n = rng.randint(1, 11)
            def make():
                return tuple(rng.choice([1, 1, 2, 2, None]) for _ in range(5))
            values = [make() for _ in range(n)]
            values[-1] = values[0] if trial % 2 else (1, 2, 2, 1, 1)
            def view(row):
                return reading(*row[:4], major=row[4])
            pool = {str(i): view(row) for i, row in enumerate(values)}
            times = {i: rng.randrange(n+1) for i in pool}
            for method, width in (("C4", 4), ("C4M", 5)):
                keys = [r[:width] for r in values if None not in r[:width]]
                stats = enrollment(pool, method)
                self.assertEqual(stats["class_sizes"], sorted([keys.count(k) for k in set(keys)]))
                self.assertEqual(stats["complete"], len(keys))
            order = list(range(n))
            rng.shuffle(order)
            outcomes = {m: {} for m in ("C4", "C4M")}
            for i in order:
                at = rng.randrange(n+2)
                candidates, tied = earlier(times, at)
                expected = {str(j) for j in range(n) if times[str(j)] < at}
                self.assertEqual(set(candidates), expected)
                self.assertEqual(tied, at in times.values())
                q = values[i] if rng.random() < .6 else make()
                for m in outcomes:
                    hits = [j for j in expected if values[int(j)][:4] == q[:4]]
                    reason = None
                    if None in q[:4]:
                        reason = "missing"
                    elif m == "C4M":
                        if q[4] is None:
                            reason = "missing_major"
                        elif any(values[int(j)][4] is None for j in hits):
                            reason = "missing_rival_major"
                        hits = [j for j in hits if values[int(j)][4] == q[4]]
                    winner = hits[0] if not reason and len(hits) == 1 else None
                    reason = reason or ("unique" if winner else "tie" if hits else "no_match")
                    got = exact(m, view(q), {j: pool[j] for j in sorted(expected, reverse=True)})
                    self.assertEqual(got, Decision(winner, reason), trial)
                    kind = "correct" if winner == str(i) else "wrong" if winner else "unknown"
                    outcomes[m][str(i)] = dict(outcome=kind, selected=winner, reason=reason)
            before, after = outcomes.values()
            change = transitions(before, after)
            for key, label, gain in (("gained_correct", "correct", True), ("lost_correct", "correct", False),
                                     ("new_wrong", "wrong", True), ("wrong_avoided", "wrong", False)):
                self.assertEqual(set(change[key]), {i for i in before if
                    (before[i]["outcome"] == label) != gain and (after[i]["outcome"] == label) == gain})
