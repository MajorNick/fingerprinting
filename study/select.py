"""Exploratory tuning on the evaluator side of the scoring boundary."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction

from .manifest import CHECKPOINTS
from .metrics import CASES, Outcomes, summarize_cases
from .qualification import upper_error
from .replay import reference_ids, replay
from .types import Observation, Policy, StudyWave, TuningRun, Weights
from .weighted import rule


@dataclass(frozen=True, slots=True)
class Screen:
    policy: Policy | None
    evaluated: int
    passing: int
    low_u: tuple[str, ...]
    reject_all: dict[str, dict[str, Outcomes]]


def _validate(run):
    """Check the evaluator's projection before scoring any observations."""
    if type(run.wave) is not StudyWave or run.checkpoint not in CHECKPOINTS:
        raise ValueError("Expected a study wave and checkpoint")
    if run.weights is not None and (
        type(run.weights) is not Weights or run.weights.ratios is None
        or run.weights.wave != run.wave.name or run.weights.fit_stamp != run.wave.fit_stamp
    ):
        raise ValueError("Expected complete fitted weights from the same roster and wave")
    assigned = run.wave.assignments("tuning")
    anchors = {s.unit_id: h for h, s in assigned.items() if s.case is None}
    slots = {h: s for h, s in assigned.items() if s.checkpoint == run.checkpoint}
    if reference_ids(run.references) != set(anchors.values()):
        raise ValueError("Expected the full tuning pool")
    # The metrics join checks missing/duplicate labels and counts every valid
    # query as unknown for the reject-all diagnostic.
    cells = summarize_cases(run.trials, {})
    # Only eligible records have handles. Reconcile the entire schedule as
    # well, including anonymous non-attempts and unresolved dispositions.
    planned = Counter((s.case, s.platform) for s in run.wave.manifest.rows
                      if s.split == "tuning" and s.checkpoint == run.checkpoint)
    if Counter((t.case, t.platform) for t in run.trials) != planned:
        raise ValueError("Tuning dispositions do not cover the scheduled cases and platforms")
    eligible = {t.id: t for t in run.trials if t.id is not None}
    if (slots.keys() != eligible.keys()
            or any(t.case != slots[h].case or t.platform != slots[h].platform
                   or t.expected_ref != anchors.get(slots[h].unit_id)
                   for h, t in eligible.items())):
        raise ValueError("Tuning labels do not match the roster")
    if any(type(q) is not Observation or h not in eligible or eligible[h].status != "valid"
           for h, q in run.queries.items()):
        raise ValueError("Unexpected tuning observation")
    return {case: cell.total.observed for case, cell in cells.items()}


def _grid(run, policy):
    """Replay once, then count accepted links over nested score and gap floors."""
    decisions = replay(list(run.queries.values()), run.references, rule(policy))
    by_handle = dict(zip(run.queries, decisions, strict=True))
    scores = range(60, -1, -1) if policy.weights else (0,)
    gaps = range(20, -1, -1) if policy.weights else (0,)
    buckets = defaultdict(Counter)
    for trial in run.trials:
        d = by_handle.get(trial.id)
        if d is None or d.ref_id is None:
            continue
        # The base rule already rejected ties, negative scores and missing
        # evidence. A sole eligible reference clears every margin threshold.
        floor = min(scores[0], int(2 * (d.score or 0)))
        margin = gaps[0] if d.gap is None else min(gaps[0], int(2 * d.gap))
        outcome = trial.case if trial.case == "U" or trial.expected_ref == d.ref_id else "wrong"
        buckets[floor, margin][outcome] += 1

    by_gap = [Counter() for _ in gaps]
    for floor in scores:
        accepted = Counter()
        for gap in gaps:
            by_gap[gap].update(buckets.get((floor, gap), {}))
            accepted.update(by_gap[gap])
            yield floor / 2, gap / 2, accepted


def _rank(policy, totals, links):
    rates = []
    wrong = false = 0
    for counts, (_, _, accepted) in zip(totals, links, strict=True):
        if accepted["U"] * 1000 >= counts["U"].unseen:
            return None
        for case in CASES[:-1]:
            if accepted[case] * 10 <= counts[case].returns * 9:
                return None
            rates.append(Fraction(accepted[case], counts[case].returns))
        wrong += accepted["wrong"]
        false += accepted["U"]
    # All configurations share the same denominators. Counts order their
    # pooled rates exactly, even across checkpoints with unequal sample sizes.
    return (-min(rates), wrong, false, len(policy.groups), policy.weights is not None,
            -policy.minimum, -policy.gap)


def screen(runs: list[TuningRun]) -> Screen:
    """One size and one predeclared set of checkpoints. Never qualifies a policy."""
    if type(runs) is not list or any(type(r) is not TuningRun for r in runs):
        raise ValueError("Expected tuning runs")
    if not runs:
        return Screen(None, 0, 0, (), {})
    first = runs[0]
    reject_all = {}
    for run in runs:
        diagnostic = _validate(run)
        if (run.checkpoint in reject_all or run.wave is not first.wave or run.weights != first.weights
                or frozenset(run.references) != frozenset(first.references)):
            raise ValueError("Expected distinct checkpoints on one frozen pool and model")
        reject_all[run.checkpoint] = diagnostic

    low_u = tuple(t for t in CHECKPOINTS if t in reject_all
                  and (upper_error(reject_all[t]["U"].unseen, 0) or 1) >= .001)
    best = best_rank = None
    evaluated = passing = 0
    for model in ([None, first.weights] if first.weights else [None]):
        for canvas in (False, True):
            base = Policy(first.wave.name, canvas, model)
            for links in zip(*(_grid(run, base) for run in runs), strict=True):
                floor, gap, _ = links[0]
                candidate = replace(base, minimum=floor, gap=gap)
                evaluated += 1
                rank = _rank(candidate, reject_all.values(), links)
                if rank is None:
                    continue
                passing += 1
                if (best is None or rank < best_rank
                        or rank == best_rank and candidate.checksum < best.checksum):
                    best, best_rank = candidate, rank
    return Screen(best, evaluated, passing, low_u, reject_all)


def select(runs: list[TuningRun]) -> Policy | None:
    return screen(runs).policy
