"""Exploratory FS4. Exact ratios avoid floating point decisions at either boundary."""
from dataclasses import dataclass
from fractions import Fraction
from math import log, prod

from study.types import Decision
from .types import COMPONENTS, Reading, check


@dataclass(frozen=True, slots=True)
class Fit:
    ratios: tuple[tuple[Fraction, Fraction] | None, ...]
    support: dict


def fit(training):
    """Ten anonymous (enrollment, private return) pairs. No frequency buckets."""
    check(len(training) == 10 and all(type(x) is Reading for pair in training for x in pair))
    ratios, support = [], {}
    for g, name in enumerate(COMPONENTS):
        same, different = [0, 0], [0, 0]
        for i, (_, query) in enumerate(training):
            for j, (ref, _) in enumerate(training):
                x, y = query.groups[g], ref.groups[g]
                if x is not None and y is not None:
                    counts = same if i == j else different
                    counts[int(x != y)] += 1
        support[name] = dict(same=same, different=different, different_weight="1/9")
        if not sum(same) or not sum(different):
            ratios.append(None)
            continue
        # Weight each different-model comparison by 1/9 before smoothing.
        ratios.append(tuple(Fraction(s+1, sum(same)+2) / Fraction(d+9, sum(different)+18)
                            for s, d in zip(same, different)))
    return Fit(tuple(ratios), support)


def joint_ratio(query, ref, ratios):
    """Use exactly the same eligibility test for scoring and per-query support."""
    check(type(query) is Reading and type(ref) is Reading and len(ratios) == 4)
    terms = [weights[int(x != y)] for x, y, weights in zip(query.groups, ref.groups, ratios)
             if weights and x is not None and y is not None]
    return prod(terms) if len(terms) >= 3 else None


def decide(query, pool, ratios, intended, *, minimum=3):
    check(len(ratios) == 4 and type(query) is Reading and type(intended) is int)
    if len(pool) != intended:
        return Decision(None, "incomplete_gallery")
    if len(pool) < 2:
        return Decision(None, "insufficient")
    scores = []
    for handle, ref in pool.items():
        ratio = joint_ratio(query, ref, ratios)
        if ratio is None:
            return Decision(None, "insufficient")
        scores.append((ratio, handle))
    scores.sort(key=lambda pair: pair[0], reverse=True)
    best, winner = scores[0]
    lead = best / scores[1][0]
    if lead == 1:
        reason = "tie"
    elif best <= 1 or best < minimum:
        reason = "threshold"
    elif lead < 2:
        reason = "margin"
    else:
        reason = "unique"
    return Decision(winner if reason == "unique" else None, reason, log(best), log(lead))
