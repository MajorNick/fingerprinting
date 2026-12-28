"""Functional checks at the planned sizes. No field data or accuracy estimates."""

import unittest

from study.comparison import fit_policies
from study.comparison_example import _reading
from study.replay import replay
from study.types import Reference
from study.v3_example import example_inputs
from study.weighted import rule


class WholePoolTests(unittest.TestCase):
    def test_last_enrollment_can_turn_a_unique_leader_into_a_tie(self):
        pairs, refs, *_ = example_inputs()
        policies = fit_policies(pairs, refs, minimum=10., gap=1., include_core=True)
        first = _reading(10_000)
        for size in (100, 1_000, 10_000, 100_000):
            # Zero-padded handles keep the deliberate lookalike last after replay's sort.
            pool = tuple(Reference(f"{i:032x}", _reading(10_000 + i)) for i in range(size - 1))
            last = Reference(f"{size - 1:032x}", _reading(10_000, display=10_000 + size))
            full = (*pool, last)
            exact = rule(policies.variants["exact_no_canvas"])
            self.assertEqual(replay([first], full, exact)[0].ref_id, pool[0].ref_id)
            for name in ("two_state_core", "three_state_core"):
                with self.subTest(size=size, policy=name):
                    reduced = rule(policies.variants[name])
                    self.assertEqual(replay([first], pool, reduced)[0].ref_id, pool[0].ref_id)
                    decision, = replay([first], full, reduced)
                    self.assertEqual((decision.ref_id, decision.reason), (None, "tie"))
