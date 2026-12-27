"""Artificial discovery tables. No field or pilot material."""

import math
import unittest
from dataclasses import replace
from fractions import Fraction

from study.manifest import CHECKPOINTS
from study.metrics import Trial
from study.select import screen, select
from study.types import FitPair, Reference, TuningRun
from study.weighted import fit
from tests.test_weighted import observation, slot, wave_for


def fixture(split="tuning", n=1, unseen=1, weighted=False):
    slots, references, queries, labels = [], [], {}, []
    for i in range(2 * n):
        ref = f"r{i}"
        role = "normal" if i < n else "private"
        example = observation(*[i] * 5)
        slots.append(slot(ref, ref, split, role))
        references.append(Reference(ref, example))
        for network in ("same", "changed"):
            handle = f"{ref}-{network}"
            row = slot(handle, ref, split, role, network)
            slots.append(row)
            queries[handle] = example
            labels.append(Trial(handle, row.case, row.platform, "valid", None, True, ref))
    for i in range(unseen):
        handle = f"u{i}"
        row = slot(handle, handle, split, "unseen")
        slots.append(row)
        queries[handle] = observation(*[2 * n + i] * 5)
        labels.append(Trial(handle, "U", row.platform, "valid", None, True, None))
    if weighted:
        for ref in ("a", "b"):
            slots += [slot(ref, ref, "fit"), slot(ref + "q", ref, "fit", network="same")]
    wave = wave_for(slots)
    weights = None
    if weighted:
        pool = tuple(Reference(name, observation(*[i] * 5)) for i, name in enumerate(("a", "b")))
        weights = fit([FitPair(wave, r.ref_id + "q", r.observation) for r in pool], pool)
    return TuningRun(wave, CHECKPOINTS[0], tuple(references), queries, tuple(labels), weights)


def changed(run, **queries):
    return replace(run, queries={**run.queries, **queries})


class SelectionTests(unittest.TestCase):
    def test_selection_blindness(self):
        for split in ("blind", "pilot", "fit", "challenge"):
            with self.subTest(split=split), self.assertRaises(ValueError):
                select([fixture(split)])

    def test_empty_and_exact_tie_break(self):
        self.assertIsNone(select([]))
        self.assertIsNone(select([fixture(unseen=0)]))
        best = select([fixture()])
        self.assertIsNotNone(best)
        self.assertIsNone(best.weights)
        self.assertFalse(best.canvas)

    def test_worst_case_rejects_9725_average_and_90_boundary(self):
        run = fixture(n=100)
        for lost in (11, 10, 9):
            missing = {f"r{i}-same": observation(*["blocked"] * 5) for i in range(lost)}
            with self.subTest(lost=lost):
                self.assertEqual(select([changed(run, **missing)]) is None, lost >= 10)

    def test_strict_u_gate_and_pooled_false_links_beat_fewer_groups(self):
        for n in (1000, 1001):
            run = fixture(unseen=n)
            # A full match gives both controls a false link, exactly 0.1% at 1,000.
            duplicate = changed(run, u0=observation(*[0] * 5))
            self.assertEqual(select([duplicate]) is None, n == 1000)
            # With canvas the same U becomes unknown, breaking the tie at 1,001.
            safer = changed(run, u0=observation(0, 0, 0, 0, 9))
            self.assertTrue(select([safer]).canvas)

    def test_worst_case_then_wrong_rate_beat_fewer_groups(self):
        run = fixture(n=25)
        # Four groups yield a wrong return. Five abstain on it.
        wrong = changed(run, **{"r0-same": observation(1, 1, 1, 1, 0)})
        self.assertTrue(select([wrong]).canvas)
        # A second miss on five groups alone lowers its worst cell to 92%.
        lower = changed(wrong, **{"r1-same": observation(1, 1, 1, 1, 0)})
        self.assertFalse(select([lower]).canvas)

    def test_collection_failure_and_missing_decision_stay_misses(self):
        run = fixture()
        missing = replace(run, queries={k: v for k, v in run.queries.items() if k != "r0-same"})
        self.assertIsNone(select([missing]))
        trials = (replace(run.trials[0], status="collection_failed"), *run.trials[1:])
        self.assertIsNone(select([replace(missing, trials=trials)]))
        with self.assertRaises(ValueError):
            select([replace(run, trials=trials)])

    def test_grid_uses_whole_pool_exhaustive_top_two_and_locks_highest_tied_floors(self):
        run = fixture(weighted=True)
        self.assertIsNone(select([run]).weights)  # Same results, simpler control.
        # Three shared groups contribute log(3) each. Next candidate has -3 log(3).
        queries = {k: observation(i, i, i, "blocked", "skipped")
                   for i in range(2) for k in (f"r{i}-same", f"r{i}-changed")}
        partial = changed(run, **queries)
        result = screen([partial])
        self.assertEqual(result.evaluated, 2 + 2 * 61 * 21)
        self.assertEqual(result.passing, 2 * 7 * 14)
        self.assertEqual(result.low_u, (CHECKPOINTS[0],))
        diagnostic = result.reject_all[CHECKPOINTS[0]]
        self.assertEqual(diagnostic["N-S"].return_unknown, 1)
        self.assertEqual(diagnostic["U"].u_unknown, 1)
        p = result.policy
        self.assertIs(p.weights, run.weights)
        self.assertEqual((p.minimum, p.gap, p.canvas), (3, 6.5, False))
        reversed_run = replace(partial, references=partial.references[::-1],
                               trials=partial.trials[::-1], queries=dict(reversed(partial.queries.items())))
        self.assertEqual(select([reversed_run]).checksum, p.checksum)

    def test_grid_upper_bounds_and_single_eligible_candidate(self):
        run = fixture(weighted=True)
        large = Fraction(2**16)
        terms = large, large, 1 / large
        model = replace(run.weights, values=(tuple(map(math.log, terms)),) * 5, ratios=(terms,) * 5)
        # The first two references have only two jointly usable groups.
        left = observation(0, 0, 0, "blocked", "blocked")
        right = observation(1, 1, "error", 1, "error")
        partial = replace(run, weights=model,
                          references=(Reference("r0", left), Reference("r1", right)))
        partial = changed(partial, **{"r0-same": left, "r1-same": right})
        p = select([partial])
        self.assertEqual((p.minimum, p.gap, p.canvas), (30, 10, False))

    def test_tuning_refuses_fitted_weights_stripped_to_display_precision(self):
        run = fixture(weighted=True)
        with self.assertRaises(ValueError):
            select([replace(run, weights=replace(run.weights, ratios=None))])

    def test_refuses_mixed_handles_changed_answers_and_unrelated_fit_projection(self):
        run = fixture(weighted=True)
        other = fixture()
        labels = (replace(run.trials[0], expected_ref="r1"), *run.trials[1:])
        for bad in (changed(run, aq=run.queries["u0"]), replace(run, trials=labels),
                    replace(run, trials=run.trials[1:]), replace(run, references=run.references[1:]),
                    replace(other, weights=run.weights), replace(run, checkpoint=CHECKPOINTS[1])):
            with self.subTest(), self.assertRaises(ValueError):
                select([bad])
        with self.assertRaises(ValueError):
            select([run, run])

    def test_multi_checkpoint_policy_must_pass_every_time(self):
        first = fixture()
        slots = list(first.wave.manifest.rows)
        for row in first.wave.manifest.rows:
            if row.case is None:
                continue
            handle = first.wave.record_ids[row.visit_id]
            unit = row.unit_id.removeprefix("unit-") if row.network else "extra"
            slots.append(slot(handle + "2", unit, "tuning", row.role, row.network, time=1))
        wave = wave_for(slots)
        first = replace(first, wave=wave)
        second = replace(first, checkpoint=CHECKPOINTS[1],
                         queries={k + "2": v for k, v in first.queries.items()},
                         trials=tuple(replace(t, id=t.id + "2") for t in first.trials))
        self.assertIsNotNone(select([first, second]))
        self.assertEqual(select([first, second]), select([second, first]))
        failed = changed(second, u02=first.queries["r0-same"])
        self.assertIsNone(select([first, failed]))
        with self.assertRaises(ValueError):
            select([first, replace(second, references=second.references[:1])])

    def test_tuning_snapshots_query_handles_and_trial_order_together(self):
        run = fixture()
        evidence, trials = dict(run.queries), list(run.trials)
        frozen = replace(run, queries=evidence, trials=trials)
        evidence.clear()
        trials.clear()
        self.assertIsNotNone(select([frozen]))
        with self.assertRaises(TypeError):
            frozen.queries["u0"] = run.queries["r0-same"]

    def test_malformed_tuning_inputs_are_refused(self):
        run = fixture()
        for changes in ({"queries": ["public"]}, {"queries": {None: run.queries["u0"]}},
                        {"trials": None}, {"queries": {"u0": {"account": True}}}):
            with self.subTest(), self.assertRaises(ValueError):
                select([replace(run, **changes)])

    def test_dropping_assignment_and_trial_cannot_improve_the_screen(self):
        run = fixture(n=10, unseen=2)
        for index in (0, -1):
            target = run.trials[index]
            ids = {k: v for k, v in run.wave.record_ids.items() if v != target.id}
            queries = {k: v for k, v in run.queries.items() if k != target.id}
            rest = tuple(t for t in run.trials if t.id != target.id)
            wave = replace(run.wave, record_ids=ids)
            with self.subTest(case=target.case), self.assertRaises(ValueError):
                select([replace(run, wave=wave, queries=queries, trials=rest)])

    def test_unassigned_dispositions_must_cover_each_scheduled_case_and_platform(self):
        run = fixture(n=2)
        target = run.trials[0]
        ids = {k: v for k, v in run.wave.record_ids.items() if v != target.id}
        queries = {k: v for k, v in run.queries.items() if k != target.id}
        unassigned = replace(run, wave=replace(run.wave, record_ids=ids), queries=queries)
        for status in ("no_show", "declined", "withdrawn", "expired", "deviation", "unverified"):
            attempted = status in ("deviation", "unverified")
            row = Trial(None, target.case, target.platform, status, None, attempted, None)
            result = screen([replace(unassigned, trials=(row, *run.trials[1:]))])
            self.assertEqual(result.reject_all[run.checkpoint][target.case].returns, 1)
            self.assertIsNotNone(result.policy)
        for changed in ((row, row), (replace(row, case="P-S"),),
                        (replace(row, platform="Android Chrome"),)):
            with self.subTest(), self.assertRaises(ValueError):
                select([replace(unassigned, trials=(*changed, *run.trials[1:]))])
