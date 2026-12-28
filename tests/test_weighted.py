"""Artificial comparison records only."""

import math
import unittest
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from study.manifest import CHECKPOINTS, Manifest, Slot
from study.replay import replay
from study.select import screen
from study.types import (Decision, FitPair, Group, Observation, Policy, Reference,
                         StudyWave, Weights)
from study.weighted import contributions, fit, fit_binary, rule, smooth, weighted


def observation(*values):
    return Observation(1, tuple(
        Group(v) if isinstance(v, str) else Group("available", f"{v:064x}")
        for v in values
    ))


def slot(name, unit, split, role="normal", network=None, time=0):
    checkpoint = CHECKPOINTS[time] if network or role == "unseen" else None
    return Slot("visit-" + name, "unit-" + unit, "device-" + unit, "house-" + unit,
                split, "iOS Safari", role, checkpoint, network)


def wave_for(slots):
    ids = {s.visit_id: s.visit_id.removeprefix("visit-") for s in slots}
    return StudyWave("fixture", Manifest(tuple(slots)), ids)


class FitTests(unittest.TestCase):
    def test_weight_smoothing(self):
        rare, common, disagree = smooth((8, 1, 1), (1, 1, 8))
        self.assertAlmostEqual(rare, math.log(9 / 2))
        self.assertEqual(common, 0)
        self.assertAlmostEqual(disagree, math.log(2 / 9))
        self.assertIsNone(smooth((8, 1, 1), (0, 0, 0)))
        self.assertIsNone(smooth((0, 0, 0), (1, 1, 8)))
        self.assertAlmostEqual(smooth((0, 1, 0), (0., .5, .5))[1], math.log(4 / 3))

    def test_fit_weights_each_return_and_all_its_distractors_equally(self):
        # Genuine match and half a match among two distractors. A missing
        # comparison in the last group stays excluded from the denominator.
        a, b = observation(1, 1, 1, 1, 1), observation(2, 2, 2, 2, "absent")
        model = fitted([a, a, b], [a])
        self.assertEqual(model.frequencies[4], {f"{1:064x}": 2})
        self.assertEqual(model.frequencies[0], {f"{1:064x}": 2, f"{2:064x}": 1})
        for actual, expected in zip(model.values[0], (0, math.log(4/3), math.log(2/3))):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(model.values[4][1], math.log(7/6))
        self.assertIsNone(fitted([a, b], [a]).values[4])
        self.assertEqual(fitted([a], [a]).values, (None,) * 5)

    def test_equal_smoothed_probabilities_have_exact_zero_weight(self):
        a, b, c, empty = [observation(*[v] * 5) for v in (1, 2, 3, "absent")]
        # Related common frequency is 2/6. Unrelated is (1 + 2/5)/(3 + 6/5).
        model = fitted([a, b, c, empty, empty, empty], [a, a, b])
        self.assertEqual(model.values[0][1], 0)

    def test_fit_limits_distractors_and_is_order_independent(self):
        values = [observation(*[i] * 5) for i in range(22)]
        # Twenty of 21 distractors agree. Only one can be omitted.
        values[1:] = [values[0]] * 20 + [values[-1]]
        model = fitted(values, [values[0], values[1]])
        self.assertEqual(model, fitted(values, [values[0], values[1]], reverse=True))
        self.assertAlmostEqual(model.values[0][1], math.log(3 / 2.9))

    def test_fit_refuses_cross_partition_queries_and_references(self):
        example = observation(*[1] * 5)
        for split in ("blind", "pilot", "challenge", "tuning"):
            with self.subTest(split=split), self.assertRaises(ValueError):
                fitted([example, example], [example], split=split)
            with self.subTest(distractor=split), self.assertRaises(ValueError):
                fitted([example, example], [example], extra_split=split)

    def test_fit_refuses_duplicate_or_incomplete_evidence_assignments(self):
        example = observation(*[1] * 5)
        pairs, refs = fit_inputs([example, example], [example])
        for samples, pool in ((pairs * 2, refs), ([], refs), (pairs, refs[:1]),
                              (pairs, refs * 2)):
            with self.subTest(), self.assertRaises(ValueError):
                fit(samples, pool)

    def test_wave_rejects_aliases_and_preserves_assignment(self):
        a = slot("a", "a", "fit")
        b = slot("b", "b", "tuning")
        roster = Manifest((a, b))
        for ids in ({"visit-a": "a", "visit-b": "a"}, {"visit-a": "house-b"},
                    {"absent": "test"}, {"visit-a": ""}, {"visit-a": " house-b "}):
            with self.subTest(), self.assertRaises(ValueError):
                StudyWave("fixture", roster, ids)
        ids = {"visit-a": "a"}
        wave = StudyWave("fixture", roster, ids)
        ids.clear()
        self.assertEqual(wave.record_ids, {"visit-a": "a"})


def fit_inputs(examples, returns, split="fit", extra_split=None):
    slots, references = [], []
    for i, example in enumerate(examples):
        name = f"a{i}"
        slots.append(slot(name, name, extra_split if extra_split and i else split))
        references.append(Reference(name, example))
    slots.extend(slot(f"q{i}", f"a{i}", split, network="same")
                 for i in range(len(returns)))
    wave = wave_for(slots)
    pairs = [FitPair(wave, f"q{i}", query) for i, query in enumerate(returns)]
    return pairs, tuple(references)


def fitted(*args, reverse=False, **kwargs):
    pairs, references = fit_inputs(*args, **kwargs)
    return fit(pairs[::-1], references[::-1]) if reverse else fit(pairs, references)


class BinaryFitTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = (observation(*[i] * 5) for i in (1, 2))

    def test_two_state_ratios_exclude_missing_pairs_before_add_one(self):
        anchors = [observation(1, 1, 2, 1, "skipped"),
                   observation(1, "blocked", 1, "blocked", 1),
                   observation(2, 1, 1, "absent", 2)]
        model = fit_binary(*fit_inputs(anchors, [self.a]))
        # Genuine agreement probabilities are 2/3, 2/3 and 1/3. Distractors
        # contribute half apiece. Their observed totals are 1, 1/2 and 1.
        self.assertEqual(model.ratios, (
            (Fraction(4, 3), Fraction(2, 3)),
            (Fraction(10, 9), Fraction(5, 6)),
            (Fraction(1, 2), Fraction(2)),
            None, None,
        ))
        p = Policy("fixture", True, model)
        ref = Reference("target", self.a)
        query = observation(1, "timeout", 2, 1, 1)
        self.assertEqual(contributions(query, ref, p), {
            "environment": math.log(4 / 3), "display": None, "hardware": math.log(2),
            "region": None, "canvas": None,
        })
        self.assertEqual(weighted(query, (ref,), p), Decision(None, "insufficient"))

    def test_agreement_ignores_frequency_and_values_absent_from_fitting(self):
        unseen = observation(*[3] * 5)
        for n in (100, 101):
            # The singleton crosses the V1 common threshold between these pools.
            inputs = fit_inputs([self.a] + [self.b] * (n - 1), [self.a])
            p = Policy("fixture", False, fit_binary(*inputs))
            for kind, query in (("singleton", self.a), ("common", self.b), ("new", unseen)):
                ref = Reference("target", query)
                with self.subTest(size=n, kind=kind):
                    self.assertEqual(contributions(query, ref, p)["display"], math.log(2))
                    self.assertEqual(weighted(query, (ref,), p),
                                     Decision("target", "unique", 2.77258872224))

    def test_lock_distinguishes_models_even_when_every_group_is_unfitted(self):
        inputs = fit_inputs([self.a], [self.a])
        legacy = Policy("fixture", False, fit(*inputs))
        binary = Policy("fixture", False, fit_binary(*inputs))
        self.assertEqual(legacy.checksum,
                         "a689df76b3e671b4064139a2648e2a7e89a5bfb2e1260d6db0e4680566ae87bd")
        self.assertEqual(binary.weights.ratios, (None,) * 5)
        self.assertNotEqual(binary.checksum, legacy.checksum)
        with self.assertRaises(ValueError):
            rule(binary, checksum=legacy.checksum)

    def test_model_rejects_invalid_state_counts_and_inconsistent_rows(self):
        pairs, refs = fit_inputs([self.a, self.b], [self.a, self.b])
        model = fit_binary(pairs, refs)
        self.assertEqual(len(model.values[0]), 2)
        legacy = fit(pairs, refs)
        for changes in ({"states": 3}, {"states": 2.0}, {"states": 4},
                        {"values": legacy.values, "ratios": None}, {"ratios": legacy.ratios}):
            with self.subTest(field=next(iter(changes))), self.assertRaises(ValueError):
                replace(model, **changes)
        with self.assertRaises(ValueError):
            replace(legacy, states=2)

    def test_deterministic_replay_respects_ties_and_margin(self):
        pairs, refs = fit_inputs([self.a, self.b], [self.a, self.b])
        legacy = Policy("fixture", False, fit(pairs, refs))
        self.assertEqual(legacy.checksum,
                         "271a0068cc58185cadb5e6051841a8869d14bd5268267b8f5ee73b5692f0eab1")
        p = Policy("fixture", False, fit_binary(pairs, refs))
        reverse = Policy("fixture", False, fit_binary(pairs[::-1], refs[::-1]))
        self.assertNotEqual(p.checksum, legacy.checksum)
        self.assertEqual(reverse.checksum, p.checksum)
        # The products are 3**4 and 3**-4. Scores round before subtraction.
        self.assertEqual(replay([self.a], refs, rule(reverse, checksum=p.checksum)),
                         [Decision("a0", "unique", 4.394449154672, 8.788898309344)])
        self.assertEqual(weighted(self.a, refs, replace(p, gap=9)).reason, "margin")
        twin = Reference("twin", self.a)
        self.assertEqual(weighted(self.a, (*refs, twin), p).reason, "tie")

    def test_fit_rejects_mixed_waves_and_non_fit_assignments(self):
        pairs, refs = fit_inputs([self.a, self.b], [self.a, self.b])
        other = replace(pairs[1], wave=replace(pairs[1].wave, name="other"))
        with self.assertRaises(ValueError):
            fit_binary([pairs[0], other], refs)
        with self.assertRaises(ValueError):
            fit_binary(*fit_inputs([self.a, self.b], [self.a], extra_split="blind"))
        with self.assertRaises(ValueError):
            Policy("other", False, fit_binary(pairs, refs))

    def test_tuning_screens_two_state_weights_on_unseen_values(self):
        from tests.test_select import changed, fixture

        run = fixture(weighted=True)
        refs = (Reference("a", observation(*[10] * 5)), Reference("b", observation(*[11] * 5)))
        pairs = [FitPair(run.wave, r.ref_id + "q", r.observation) for r in refs]
        model = fit_binary(pairs, refs)
        # Only the weighted alternatives can evaluate these three-group returns.
        queries = {
            f"r{i}-{network}": observation(i, i, i, "blocked", "skipped")
            for i in range(2) for network in ("same", "changed")
        }
        partial = replace(changed(run, **queries), weights=model)
        result = screen([partial])
        self.assertEqual(result.policy, Policy("fixture", False, model, 3, 6.5))
        with self.assertRaises(ValueError):
            screen([replace(partial, weights=replace(model, wave="other"))])


def boundary_policy():
    # Two anchors, six visits each. Per group, agree with the genuine
    # reference first, then the distractor, then neither.
    counts = ((3, 1), (7, 4), (0, 12), (4, 3), (9, 0))
    slots = [slot(str(i), str(i), "fit") for i in range(2)]
    refs = tuple(Reference(str(i), observation(*[i] * 5)) for i in range(2))
    samples = []
    for i in range(12):
        anchor, name = i // 6, f"pair-{i}"
        slots.append(slot(name, str(anchor), "fit", network=("same", "changed")[i % 2],
                          time=(i % 6) // 2))
        tokens = [anchor if i < a else 1 - anchor if i < a + b else 2 for a, b in counts]
        samples.append((name, observation(*tokens)))
    wave = wave_for(slots)
    return Policy("fixture", True, fit([FitPair(wave, h, q) for h, q in samples], refs))


def policy_with(values=((1., 2., -1.),) * 5, canvas=False):
    counts = ({f"{1:064x}": 1, f"{2:064x}": 99},) * 5
    return Policy("fixture", canvas, Weights("fixture", counts, values, 20261227, "0" * 64))


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.query = observation(1, 1, 1, 1, 1)
        self.a = Reference("a", self.query)
        self.b = Reference("b", observation(1, 1, 1, 2, 1))
        self.p = policy_with()

    def test_missing_and_margin(self):
        pool = self.a, self.b
        self.assertEqual(weighted(observation(1, 1, "blocked", "absent", 1), pool, self.p),
                         Decision(None, "insufficient"))
        twin = Reference("c", self.query)
        for order in ((self.a, self.b, twin), (twin, self.a, self.b)):
            self.assertEqual(weighted(self.query, order, self.p), Decision(None, "tie", 8, 0))
        for gap, expected in ((3, Decision("a", "unique", 8, 3)),
                              (3.5, Decision(None, "margin", 8, 3))):
            self.assertEqual(weighted(self.query, pool, replace(self.p, gap=gap)), expected)
        solo = replace(self.p, minimum=8, gap=10)
        self.assertEqual(weighted(self.query, (self.a,), solo), Decision("a", "unique", 8))
        self.assertEqual(weighted(self.query, (self.b,), solo), Decision(None, "minimum", 5))

    def test_later_unique_winner_replaces_earlier_tie(self):
        third = Reference("c", self.b.observation)
        self.assertEqual(weighted(self.query, (self.b, third, self.a), self.p),
                         Decision("a", "unique", 8, 3))
        self.assertEqual(weighted(self.query, (), self.p), Decision(None, "insufficient"))

    def test_equal_errors_have_no_weight_and_unfitted_groups_do_not_count(self):
        for status in ("absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error"):
            q = observation(1, 1, 1, status, 1)
            ref = Reference("x", q)
            self.assertEqual(weighted(q, (ref,), self.p), Decision("x", "unique", 6))
            self.assertEqual(contributions(q, ref, self.p),
                             {"environment": 2, "display": 2, "hardware": 2, "region": None})
            model = policy_with(((1., 2., -1.),) * 2 + (None,) * 3)
            self.assertEqual(weighted(q, (ref,), model), Decision(None, "insufficient"))

    def test_common_threshold_uses_available_fit_references_only(self):
        a, b = observation(1, 1, 1, 1, 1), observation(2, 2, 2, 2, 2)
        empty = observation(*["skipped"] * 5)
        for last, group in ((empty, 1), (b, 0)):
            model = fitted([a] + [b] * 99 + [last], [a])
            self.assertAlmostEqual(model.values[0][group], math.log(2))
            self.assertEqual(model.values[0][1 - group], 0)
            p = Policy("fixture", False, model)
            self.assertAlmostEqual(contributions(a, self.a, p)["display"], math.log(2))

    def test_canvas_is_optional_and_a_new_fitting_value_is_uncommon(self):
        query = observation(3, 3, 3, 3, 3)
        pool = (Reference("a", query), Reference("c", observation(3, 3, 3, 3, 1)))
        self.assertEqual(weighted(query, pool, self.p), Decision(None, "tie", 4, 0))
        self.assertEqual(weighted(query, pool, replace(self.p, canvas=True)),
                         Decision("a", "unique", 5, 2))

    def test_quantized_sum_ties_even_when_binary_sums_or_last_decimals_differ(self):
        # The first two groups together contribute .1 + .2 or .3.
        values = ((0., .1, .3), (0., .2, 0.), (0., 1., 1.), (0., 0., 4e-13), None)
        p = policy_with(values)
        other = Reference("c", observation(2, 2, 1, 2, 1))
        for order in ((other, self.a), (self.a, other)):
            self.assertEqual(weighted(self.query, order, p), Decision(None, "tie", 1.3, 0))

    def test_equal_fitted_products_near_rounding_boundary_stay_tied(self):
        p = boundary_policy()
        query = observation(0, 0, 0, 0, 0)
        a = Reference("x", observation(0, 1, 0, 0, 0))
        b = Reference("y", observation(1, 0, 0, 0, 0))
        # Both products are 50/39. ln(50/39) = 0.24846135929849963117...
        score = .248461359298
        for pool in ((a, b), (b, a)):
            with self.subTest(first=pool[0].ref_id):
                self.assertEqual(weighted(query, pool, p), Decision(None, "tie", score, 0))
                self.assertEqual(weighted(query, pool[:1], replace(p, minimum=score)),
                                 Decision(pool[0].ref_id, "unique", score))
                self.assertEqual(weighted(query, pool[:1], replace(p, minimum=.248461359299)),
                                 Decision(None, "minimum", score))

    def test_round_only_after_summing_and_compare_gap_exactly(self):
        values = ((0., 1.1, .6),) + ((0., 4e-13, 0.),) * 4
        p = replace(policy_with(values), gap=.5)
        other = Reference("c", observation(2, 1, 1, 1, 1))
        self.assertEqual(weighted(self.query, (self.a, other), p),
                         Decision("a", "unique", 1.100000000001, .5))

    def test_replay_is_stateless_and_excludes_context(self):
        queries = [self.query, self.b.observation]
        for handles in (("x", "y"), ("replacement", "other")):
            pool = tuple(Reference(name, q) for name, q in zip(handles, queries))
            result = replay(queries, pool[::-1], rule(self.p))
            self.assertEqual(result, [Decision(h, "unique", 8, 3) for h in handles])
            self.assertEqual(replay(queries[::-1], pool, rule(self.p)), result[::-1])
        class Decorated(Observation):
            account, ip, time = "a", "b", "c"
        with self.assertRaises(ValueError):
            weighted(Decorated(1, self.query.groups), (self.a,), self.p)
        with self.assertRaises(ValueError):
            weighted(self.query, (self.a, self.a), self.p)


class PolicyTests(unittest.TestCase):
    def test_checksum_freezes_frequencies_weights_thresholds_and_variant(self):
        p = policy_with()
        m = p.weights
        with TemporaryDirectory() as root:
            path = Path(root) / "lock"
            p.save_checksum(path)
            checksum = path.read_text().strip()
            self.assertRegex(checksum, r"^[0-9a-f]{64}$")
            rule(p, checksum=checksum)
            with self.assertRaises(FileExistsError):
                p.save_checksum(path)
        variants = (replace(p, canvas=True), replace(p, minimum=.5), replace(p, gap=.5),
                    replace(p, weights=replace(m, seed=1)),
                    replace(p, weights=replace(m, frequencies=({f"{1:064x}": 100},) * 5)),
                    replace(p, weights=replace(m, values=(None,) * 5)),
                    replace(p, wave="new", weights=replace(m, wave="new")))
        for changed in variants:
            with self.subTest(), self.assertRaises(ValueError):
                rule(changed, checksum=checksum)
        with self.assertRaises(TypeError):
            m.frequencies[0]["new"] = 5

    def test_checksum_distinguishes_fitted_ratios_with_identical_float_logs(self):
        p = boundary_policy()
        ratios = p.weights.ratios
        # An exact difference too small for the display weights still changes the lock.
        first = (ratios[0][0], Fraction(2) + Fraction(1, 10**25), ratios[0][2])
        altered = replace(p.weights, ratios=(first, *ratios[1:]))
        self.assertEqual(altered.values, p.weights.values)
        with self.assertRaises(ValueError):
            rule(replace(p, weights=altered), checksum=p.checksum)
        with self.assertRaises(ValueError):
            replace(p.weights, ratios=((1, 0, -1), *ratios[1:]))

    def test_rejects_bad_models_and_schema_before_comparison(self):
        p = policy_with()
        for changes in ({"version": 2}, {"wave": "different"}, {"minimum": -1},
                        {"gap": math.nan}, {"canvas": "yes"}):
            with self.subTest(), self.assertRaises(ValueError):
                replace(p, **changes)
        for changes in ({"values": ((0., math.inf, 1.),) * 5}, {"values": [None] * 5},
                        {"frequencies": ({"bad": 1},) * 5}, {"values": (None,) * 4}):
            with self.subTest(), self.assertRaises(ValueError):
                replace(p.weights, **changes)
