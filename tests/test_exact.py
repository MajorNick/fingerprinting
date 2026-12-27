"""Offline controls with artificial observations and randomized reference handles."""

import json
import random
import unittest
from dataclasses import FrozenInstanceError
from functools import partial
from itertools import permutations
from pathlib import Path

from study.exact import ExactIndex, exact, exact_exhaustive
from study.replay import replay
from study.types import Decision, Group, Observation, Reference, parse_observation

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/twins.json"
TWIN, OTHER, SINGLE = (
    Reference(row["ref_id"], parse_observation(row["observation"]))
    for row in json.loads(FIXTURE.read_text())
)
EMPTY = Reference("empty", Observation(1, (Group("absent"),) * 5))


def change(position, group):
    groups = list(SINGLE.observation.groups)
    groups[position] = group
    return Observation(1, tuple(groups))


class ExactTests(unittest.TestCase):
    def test_exact_requires_unique_complete_hit(self):
        for canvas in (False, True):
            with self.subTest(canvas=canvas):
                query = SINGLE.observation
                pool = (TWIN, OTHER, EMPTY, SINGLE)
                self.assertEqual(exact(query, pool, canvas), Decision(SINGLE.ref_id, "unique"))
                self.assertEqual(exact(query, (), canvas), Decision(None, "no_match"))
                for position in range(4):
                    incomplete = change(position, Group("blocked"))
                    self.assertEqual(exact(incomplete, pool, canvas), Decision(None, "missing"))
                    mismatch = change(position, Group("available", "0" * 64))
                    self.assertEqual(exact(mismatch, pool, canvas), Decision(None, "no_match"))
                for order in (pool, pool[::-1]):
                    self.assertEqual(exact(TWIN.observation, order, canvas), Decision(None, "tie"))

    def test_unavailable_groups_never_supply_evidence(self):
        for status in ("absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error"):
            with self.subTest(status=status):
                query = change(0, Group(status))
                pool = (Reference("partial", query),)
                self.assertEqual(exact(query, pool, False), Decision(None, "missing"))
                self.assertEqual(exact(SINGLE.observation, pool, False), Decision(None, "no_match"))

    def test_canvas_is_ignored_or_required_even_if_both_skipped(self):
        skipped = change(4, Group("skipped"))
        pool = (Reference("skip", skipped),)
        self.assertEqual(exact(skipped, pool, False), Decision("skip", "unique"))
        self.assertEqual(exact(skipped, pool, True), Decision(None, "missing"))
        self.assertEqual(exact(SINGLE.observation, pool, True), Decision(None, "no_match"))
        other = Reference("different", change(4, Group("available", "0" * 64)))
        pool = (other, SINGLE)
        self.assertEqual(exact(SINGLE.observation, pool, False), Decision(None, "tie"))
        self.assertEqual(exact(SINGLE.observation, pool, True), Decision(SINGLE.ref_id, "unique"))

    def test_rejects_duplicate_handles_even_if_evidence_is_missing(self):
        repeated = (SINGLE, Reference(SINGLE.ref_id, EMPTY.observation))
        for compare in (exact, exact_exhaustive):
            with self.subTest(compare=compare), self.assertRaises(ValueError):
                compare(EMPTY.observation, repeated, False)

    def test_rejects_metadata_and_ambiguous_canvas_configuration(self):
        class Labeled(Observation):
            ticket = "leak"

        labeled = Labeled(1, SINGLE.observation.groups)
        for compare in (exact, exact_exhaustive):
            for query, pool, canvas in (
                (labeled, (SINGLE,), True),
                (SINGLE.observation, [SINGLE], False),
                (SINGLE.observation, (SINGLE,), "false"),
            ):
                with self.subTest(compare=compare), self.assertRaises(ValueError):
                    compare(query, pool, canvas)

    def test_index_is_frozen_and_counts_empty_enrollments(self):
        index = ExactIndex((TWIN, EMPTY, OTHER, SINGLE), canvas=False)
        self.assertEqual(index.pool_size, 4)
        self.assertEqual(index(EMPTY.observation), Decision(None, "missing"))
        self.assertEqual(index(TWIN.observation), Decision(None, "tie"))
        with self.assertRaises(FrozenInstanceError):
            index.canvas = True

    def test_index_and_exhaustive_agree_under_100_seeded_permutations(self):
        skipped = Reference("skipped", change(4, Group("skipped")))
        incomplete = Reference("partial", change(3, Group("timeout")))
        entries = [TWIN, OTHER, SINGLE, EMPTY, skipped, incomplete]
        queries = [r.observation for r in entries] + [change(1, Group("available", "0" * 64))]
        rng = random.Random(20261227)
        for iteration, pool in enumerate(rng.sample(list(permutations(entries)), 100)):
            for canvas in (False, True):
                with self.subTest(iteration=iteration, canvas=canvas):
                    index = ExactIndex(pool, canvas)
                    for query in queries:
                        self.assertEqual(index(query), exact_exhaustive(query, pool, canvas))


class ReplayTests(unittest.TestCase):
    def test_replay_is_frozen(self):
        pool = (SINGLE, EMPTY)
        new, known = TWIN.observation, SINGLE.observation
        queries = [new, known, new, EMPTY.observation]
        decisions = replay(queries, pool, partial(ExactIndex, canvas=True))
        self.assertEqual(decisions, [
            Decision(None, "no_match"), Decision(SINGLE.ref_id, "unique"),
            Decision(None, "no_match"), Decision(None, "missing"),
        ])

    def test_replay_binds_once_and_hides_original_order_from_rule(self):
        pools, calls = [], []

        def bind(pool):
            pools.append(pool)
            index = ExactIndex(pool, canvas=False)

            def decide(observation):
                calls.append(observation)
                return index(observation)

            return decide

        pool = (TWIN, SINGLE, EMPTY)
        queries = [SINGLE.observation, EMPTY.observation, TWIN.observation]
        forward = replay(queries, pool, bind)
        first = calls.copy()
        calls.clear()
        backward = replay(queries[::-1], pool[::-1], bind)
        self.assertEqual(len(pools), 2)
        self.assertCountEqual(pools[0], pool)
        self.assertEqual(pools[0], pools[1])
        self.assertCountEqual(first, queries)
        self.assertEqual(first, calls)
        self.assertEqual(forward, backward[::-1])

    def test_invalid_inputs_never_reach_the_rule(self):
        def unexpected(pool):
            self.fail("Run was not rejected before scoring")

        for queries, pool in (
            ([SINGLE.observation, {"ticket": "leak"}], (TWIN,)),
            ([SINGLE.observation], (TWIN, {"label": "leak"})),
            ([SINGLE.observation], (TWIN, TWIN)),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                replay(queries, pool, unexpected)

    def test_rejects_non_decisions_and_links_outside_the_pool(self):
        for output in (None, Decision("other", "unique")):
            with self.subTest(output=output), self.assertRaises(ValueError):
                replay([SINGLE.observation], (SINGLE,), lambda pool: lambda query: output)
