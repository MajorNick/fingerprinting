"""Grouped comparisons for offline study fixtures."""

import math
import random
from collections import Counter
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from functools import partial

from .exact import ExactIndex
from .replay import Rule, reference_ids
from .types import (GROUP_NAMES, Decision, FitPair, Observation, Policy, Reference,
                    StudyWave, Weights)

SEED = 20261227


def smooth(same, different):
    """Log ratios in uncommon agreement, common agreement, disagreement order."""
    a, b = sum(same), sum(different)
    if not a or not b:
        return None
    return tuple(math.log((x + 1) * (b + 3) / ((y + 1) * (a + 3)))
                 for x, y in zip(same, different, strict=True))


def _state(query, reference, counts, available):
    if query is None or reference is None:
        return None
    if query != reference:
        return 2
    return int(100 * counts.get(query, 0) >= available)


def fit(pairs: list[FitPair], references: tuple[Reference, ...]) -> Weights:
    """Fit on all assigned returns and anchors, including empty references."""
    ids = reference_ids(references)
    if type(pairs) is not list or not pairs or any(type(p) is not FitPair for p in pairs):
        raise ValueError("Expected fitting returns")
    wave = pairs[0].wave
    if type(wave) is not StudyWave or any(p.wave is not wave or type(p.query) is not Observation
                                         or type(p.id) is not str for p in pairs):
        raise ValueError("Expected fitting observations from a single wave")
    assigned = wave.assignments("fit")
    anchors = {s.unit_id: handle for handle, s in assigned.items() if s.case is None}
    expected = {h: anchors.get(s.unit_id) for h, s in assigned.items() if s.network}
    if (ids != set(anchors.values()) or None in expected.values()
            or len(expected) != len(pairs) or expected.keys() != {p.id for p in pairs}):
        raise ValueError("Incomplete or mixed fitting partition")

    pool = sorted(references, key=lambda r: r.ref_id)
    positions = {ref.ref_id: index for index, ref in enumerate(pool)}
    frequencies = tuple(Counter(ref.observation.groups[i].token for ref in pool
                                if ref.observation.groups[i].token is not None)
                        for i in range(len(GROUP_NAMES)))
    totals = [sum(row.values()) for row in frequencies]
    same = [[0, 0, 0] for _ in frequencies]
    different = [[0, 0, 0] for _ in frequencies]
    rng = random.Random(SEED)
    k = min(20, len(pool) - 1)
    for pair in sorted(pairs, key=lambda p: p.id):
        genuine = positions[expected[pair.id]]
        # Draw without replacement from all indices except the genuine one.
        draws = rng.sample(range(len(pool) - 1), k)
        for index in [genuine, *(j + (j >= genuine) for j in draws)]:
            table = same if index == genuine else different
            for i, group in enumerate(pool[index].observation.groups):
                state = _state(pair.query.groups[i].token, group.token, frequencies[i], totals[i])
                if state is not None:
                    table[i][state] += 1
    # k is constant over the frozen pool. Scale once to avoid summation drift.
    values = tuple(smooth(a, [Fraction(v, k) for v in b]) if k else None
                   for a, b in zip(same, different))
    return Weights(wave.name, frequencies, values, SEED, wave.fit_stamp)


def _parts(query, reference, model, count):
    for i in range(count):
        values = model.values[i]
        state = _state(query.groups[i].token, reference.groups[i].token,
                       model.frequencies[i], model.available[i])
        yield None if values is None or state is None else values[state]


def contributions(query: Observation, reference: Reference, policy: Policy):
    """No tags. None marks unavailable or unfitted groups, distinct from zero."""
    if (type(query) is not Observation or type(reference) is not Reference
            or type(policy) is not Policy or policy.weights is None):
        raise ValueError("Expected an observation, reference and weighted policy")
    terms = _parts(query, reference.observation, policy.weights, len(policy.groups))
    return dict(zip(policy.groups, terms))


def _bind(pool, *, model, count, minimum, gap):
    reference_ids(pool)
    decimals = {x: Decimal(str(x)) for row in model.values[:count] if row for x in row}
    quantum = Decimal("1e-12")

    def decide(query):
        if type(query) is not Observation:
            raise ValueError("Expected an observation")
        best = second = winner = None
        # Sum the recorded decimal weights, round once and subtract only
        # quantized scores. Keep the runner-up even when it ties the winner.
        with localcontext(Context(prec=64)):
            for ref in pool:
                terms = [decimals[x] for x in _parts(query, ref.observation, model, count)
                         if x is not None]
                if len(terms) < 3:
                    continue
                score = sum(terms).quantize(quantum)
                if best is None or score > best:
                    best, second, winner = score, best, ref.ref_id
                elif second is None or score > second:
                    second = score
            if best is None:
                return Decision(None, "insufficient")
            margin = float(best - second) if second is not None else None
            score = float(best)
            if margin == 0:
                return Decision(None, "tie", score, margin)
            if score < minimum:
                return Decision(None, "minimum", score, margin)
            if margin is not None and margin < gap:
                return Decision(None, "margin", score, margin)
            return Decision(winner, "unique", score, margin)

    return decide


def rule(policy: Policy, *, checksum: str | None = None) -> Rule:
    """Bind an immutable control or challenger. Supply the saved digest for replay."""
    if type(policy) is not Policy or (checksum is not None and checksum != policy.checksum):
        raise ValueError("Policy mismatch")
    if policy.weights is None:
        return partial(ExactIndex, canvas=policy.canvas)
    return partial(_bind, model=policy.weights, count=len(policy.groups),
                   minimum=policy.minimum, gap=policy.gap)


def weighted(query: Observation, pool: tuple[Reference, ...], policy: Policy) -> Decision:
    if type(policy) is not Policy or policy.weights is None:
        raise ValueError("Expected a weighted policy")
    return rule(policy)(pool)(query)
