"""Compare six fixed policies offline. The command uses fabricated observations only."""

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import InitVar, asdict, dataclass, field
from types import MappingProxyType

from .manifest import CHECKPOINTS, PLATFORMS
from .metrics import CASES, Trial, summarize, summarize_cases
from .qualification import upper_error
from .replay import reference_ids, replay
from .types import Decision, FitPair, Observation, Policy, Reference, StudyWave, Weights
from .weighted import fit, fit_binary, rule


_VARIANTS = (("no_canvas", False), ("with_canvas", True))
_METHODS = ("exact", "three_state", "two_state")
_BASELINE = "exact_no_canvas"
# Compare every alternative to the control, then isolate each individual change.
_PAIRS = (
    ("exact_with_canvas", _BASELINE),
    *((f"{method}_{variant}", _BASELINE) for method in _METHODS[1:] for variant, _ in _VARIANTS),
    *((f"{method}_with_canvas", f"{method}_no_canvas") for method in _METHODS[1:]),
    *((f"{method}_with_canvas", "exact_with_canvas") for method in _METHODS[1:]),
    *((f"two_state_{variant}", f"three_state_{variant}") for variant, _ in _VARIANTS),
)
_CORE_PAIRS = tuple(
    (f"{method}_core", comparator)
    for method in _METHODS[1:]
    for comparator in (_BASELINE, f"{method}_no_canvas", f"{method}_with_canvas")
)


@dataclass(frozen=True, slots=True, repr=False)
class Policies:
    """Both fits derive from one snapshot. Individual models cannot be substituted."""

    three_state: Weights = field(init=False)
    two_state: Weights = field(init=False)
    pairs: InitVar[list[FitPair]]
    references: InitVar[tuple[Reference, ...]]
    minimum: float
    gap: float
    include_core: bool = field(default=False, kw_only=True)
    variants: Mapping[str, Policy] = field(init=False)

    def __post_init__(self, pairs, references):
        if type(pairs) is not list or type(references) is not tuple:
            raise ValueError("Expected fitting pairs and a frozen reference pool")
        if type(self.include_core) is not bool:
            raise ValueError("Expected a boolean core setting")
        # Pairs and references are immutable records. Snapshot the mutable list
        # once and give each fitter its own list view of those same pairs.
        snapshot = tuple(pairs)
        three = fit(list(snapshot), references)
        two = fit_binary(list(snapshot), references)
        object.__setattr__(self, "three_state", three)
        object.__setattr__(self, "two_state", two)

        variants = {}
        for method, model in zip(_METHODS, (None, three, two), strict=True):
            for variant, canvas in _VARIANTS:
                variants[f"{method}_{variant}"] = Policy(
                    three.wave, canvas, model, self.minimum if model else 0., self.gap if model else 0.)
            if self.include_core and model is not None:
                variants[f"{method}_core"] = Policy(
                    three.wave, False, model, self.minimum, self.gap, core=True)
        object.__setattr__(self, "variants", MappingProxyType(variants))


def fit_policies(pairs: list[FitPair], references: tuple[Reference, ...], *,
                 minimum: float = 0., gap: float = 0., include_core: bool = False) -> Policies:
    """Freeze both fits on identical fitting pairs. No searching evaluation labels."""
    return Policies(pairs, references, minimum, gap, include_core=include_core)


@dataclass(frozen=True, slots=True, repr=False)
class Sealed:
    """Only blinded handles, immutable predictions and summaries survive scoring."""

    policies: InitVar[Policies]
    references: InitVar[tuple[Reference, ...]]
    queries: InitVar[Mapping[str, Observation | None]]
    wave: str = field(init=False)
    fit_stamp: str = field(init=False)
    minimum: float = field(init=False)
    gap: float = field(init=False)
    ids: frozenset[str] = field(init=False)
    enrollment: Mapping[str, Mapping[str, int]] = field(init=False)
    failed: frozenset[str] = field(init=False)
    predictions: Mapping[str, Mapping[str, Decision]] = field(init=False)

    def __post_init__(self, policies, references, queries):
        if type(policies) is not Policies or not isinstance(queries, Mapping):
            raise ValueError("Expected fixed policies and a blinded observation mapping")
        queries = dict(queries)
        ids = reference_ids(references)
        if ids & queries.keys() or any(
            type(key) is not str or not key or key != key.strip() for key in queries
        ):
            raise ValueError("Invalid or overlapping scoring handles")
        evidence = {key: value for key, value in queries.items() if value is not None}
        failed = frozenset(key for key, value in queries.items() if value is None)
        predictions = {}
        for name, policy in policies.variants.items():
            scored = replay(list(evidence.values()), references, rule(policy))
            predictions[name] = MappingProxyType(dict(zip(evidence, scored, strict=True)))
        # Enrollment collisions depend on the selected groups alone.
        masks = {name: policies.variants[f"exact_{name}"].group_indices for name, _ in _VARIANTS}
        if policies.include_core:
            masks["core"] = policies.variants["two_state_core"].group_indices
        enrollment = {name: MappingProxyType(_enrollment(references, indices))
                      for name, indices in masks.items()}
        object.__setattr__(self, "wave", policies.three_state.wave)
        object.__setattr__(self, "fit_stamp", policies.three_state.fit_stamp)
        object.__setattr__(self, "minimum", policies.minimum)
        object.__setattr__(self, "gap", policies.gap)
        object.__setattr__(self, "ids", ids)
        object.__setattr__(self, "enrollment", MappingProxyType(enrollment))
        object.__setattr__(self, "failed", failed)
        object.__setattr__(self, "predictions", MappingProxyType(predictions))


def seal(policies: Policies, references: tuple[Reference, ...],
         queries: Mapping[str, Observation | None]) -> Sealed:
    """Analyst only. A null observation records a verified collection failure."""
    return Sealed(policies, references, queries)


def _enrollment(pool, indices):
    groups = (tuple(ref.observation.groups[i] for i in indices) for ref in pool)
    counts = Counter(row for row in groups if all(group.token is not None for group in row))
    return dict(distinct_signatures=len(counts),
                ambiguous_records=sum(n for n in counts.values() if n > 1),
                incomplete_records=len(pool) - sum(counts.values()))


def _paired(trials, predictions):
    """Count transitions on the same eligible trials, including offsetting changes."""
    events = {}
    for name, decisions in predictions.items():
        ids = defaultdict(set)
        for trial in trials:
            if trial.id is None:
                continue
            decision = decisions.get(trial.id)
            if decision is None or decision.ref_id is None:
                event = "unknown"
                if decision and decision.reason == "tie":
                    ids["ties"].add(trial.id)
            elif trial.case == "U":
                event = "false_links"
            else:
                event = "correct" if trial.expected_ref == decision.ref_id else "wrong"
            ids[event].add(trial.id)
        events[name] = ids
    result = {}
    pairs = _PAIRS + _CORE_PAIRS if "two_state_core" in predictions else _PAIRS
    for candidate, baseline in pairs:
        after, before = events[candidate], events[baseline]
        changes = dict(gained=len(after["correct"] - before["correct"]),
                       lost=len(before["correct"] - after["correct"]))
        for event in ("wrong", "false_links", "ties", "unknown"):
            changes[event + "_added"] = len(after[event] - before[event])
            changes[event + "_removed"] = len(before[event] - after[event])
        result[f"{candidate}_vs_{baseline}"] = changes
    return result


def _results(trials, predictions, tables):
    return dict(variants={
        name: dict(observed=asdict(table.observed), conservative=asdict(table.conservative),
                   unknown_reasons=dict(table.unknown_reasons))
        for name, table in tables.items()
    }, paired=_paired(trials, predictions))


def _validate(sealed, wave, trials, split, checkpoint):
    if (type(sealed) is not Sealed or type(wave) is not StudyWave
            or split not in ("tuning", "challenge") or checkpoint not in CHECKPOINTS
            or sealed.wave != wave.name or sealed.fit_stamp != wave.fit_stamp):
        raise ValueError("Expected an evaluation panel from the fitted wave")
    if type(trials) not in (tuple, list) or any(type(t) is not Trial for t in trials):
        raise ValueError("Expected a fixed list of query dispositions")
    assigned = wave.assignments(split)
    anchors = {s.unit_id: h for h, s in assigned.items() if s.case is None}
    slots = {h: s for h, s in assigned.items() if s.checkpoint == checkpoint}
    if sealed.ids != set(anchors.values()):
        raise ValueError("Expected all assigned references in the selected panel")
    planned = Counter((s.case, s.platform) for s in wave.manifest.rows
                      if s.split == split and s.checkpoint == checkpoint)
    if Counter((t.case, t.platform) for t in trials) != planned:
        raise ValueError("Dispositions must cover every scheduled cell and platform")
    eligible = {t.id: t for t in trials if t.id is not None}
    if (slots.keys() != eligible.keys()
            or any(t.case != slots[h].case or t.platform != slots[h].platform
                   or t.expected_ref != anchors.get(slots[h].unit_id)
                   for h, t in eligible.items())
            or sealed.failed != {t.id for t in trials if t.status == "collection_failed"}):
        raise ValueError("Labels or collection failures conflict with scoring assignments")
    scheduled = Counter(s.platform for s in wave.manifest.rows if s.split == split and s.case is None)
    enrolled = Counter(s.platform for s in assigned.values() if s.case is None)
    return scheduled, enrolled


def evaluate(sealed: Sealed, wave: StudyWave, trials: tuple[Trial, ...], *,
             split: str = "tuning", checkpoint: str = CHECKPOINTS[0]) -> dict:
    """Evaluator only. Reconcile sealed decisions and report anonymous aggregates."""
    scheduled, enrolled = _validate(sealed, wave, trials, split, checkpoint)
    trials = tuple(trials)
    size = len(sealed.ids)
    predictions = sealed.predictions
    tables = {name: summarize_cases(trials, decisions) for name, decisions in predictions.items()}
    totals = {name: summarize(trials, decisions).total for name, decisions in predictions.items()}

    def cell(case, platform=None):
        subset = {name: by_case[case].by_platform[platform] if platform else by_case[case].total
                  for name, by_case in tables.items()}
        table = subset[_BASELINE]
        result = dict(status="descriptive" if size and table.valid else "unmeasured",
                      planned=table.planned, attempted=table.attempted, valid=table.valid,
                      scoreable=table.scoreable, dispositions=dict(table.dispositions))
        if size and table.attempted:
            rows = [t for t in trials if t.case == case and (not platform or t.platform == platform)]
            result.update(_results(rows, predictions, subset))
        return result

    n = totals[_BASELINE].observed.unseen
    return dict(
        verdict="unqualified", split=split, pool_size=size, checkpoint=checkpoint,
        weighted=dict(minimum=sealed.minimum, gap=sealed.gap),
        low_u=(upper_error(n, 0) or 1) >= .001,
        enrollment=dict(planned=scheduled.total(), unassigned=scheduled.total() - size,
                        **{name: dict(values) for name, values in sealed.enrollment.items()}),
        cases={case: cell(case) for case in CASES},
        platforms={p: dict(planned_enrollments=scheduled[p], enrolled=enrolled[p],
                           cases={case: cell(case, p) for case in CASES})
                   for p in PLATFORMS},
        **_results(trials, predictions, totals),
    )


def example(*, details=False):
    from .comparison_example import example_inputs

    pairs, references, evaluation, both, new = example_inputs()
    policies = fit_policies(pairs, references)

    def panel(data):
        wave, split, pool, queries, trials = data
        result = evaluate(seal(policies, pool, queries), wave, trials, split=split)
        if not details:
            for section in (result, *result["platforms"].values()):
                for case in section["cases"].values():
                    case.pop("variants", None)
                    case.pop("paired", None)
        return result

    return dict(source="synthetic", verdict="unqualified", fit_pool_size=len(references),
                field_grid=dict(status="unmeasured", pools=[100, 1000, 10000, 100000],
                                checkpoints=CHECKPOINTS, cases=CASES),
                evaluation=panel(evaluation),
                stress=dict(both_enrolled=panel(both), never_enrolled=panel(new)))


def _summary(report):
    panel = report["evaluation"]
    cases = panel["cases"]
    returns = sum(cases[case]["valid"] for case in CASES[:-1])
    print("Synthetic, unqualified comparison. The sample cannot establish field accuracy.")
    print(f'Fit pool {report["fit_pool_size"]}   Evaluation pool {panel["pool_size"]}   '
          f'Valid returns {returns}   New queries {cases["U"]["valid"]}')
    print("Gains and losses compare genuine links with exact_no_canvas. Ties include new queries.")
    print(f'{"Policy":26} {"Correct":>7} {"Wrong":>6} {"Unknown return":>15} '
          f'{"False links":>11} {"Ties":>5} {"Gains":>6} {"Losses":>7}')
    for name, result in panel["variants"].items():
        counts = result["observed"]
        changes = panel["paired"].get(f"{name}_vs_{_BASELINE}", {})
        print(f'{name:26} {counts["correct"]:7} {counts["wrong"]:6} {counts["return_unknown"]:15} '
              f'{counts["false_links"]:11} {result["unknown_reasons"].get("tie", 0):5} '
              f'{changes.get("gained", 0):6} {changes.get("lost", 0):7}')
    twins = report["stress"]["both_enrolled"]["variants"]
    new = report["stress"]["never_enrolled"]["variants"]
    print("Separate lookalike tests")
    print(f'{sum(v["unknown_reasons"].get("tie") == 2 for v in twins.values())}/{len(twins)} '
          "policies abstained on both returns with two identical enrollments.")
    print(f'{sum(v["observed"]["false_links"] for v in new.values())}/{len(new)} '
          "policies linked a new lookalike to the only enrollment.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--summary", action="store_true", help="Print a short terminal table")
    mode.add_argument("--details", action="store_true",
                      help="Include outcomes and paired changes in every measured cell")
    args = parser.parse_args()
    report = example(details=args.details)
    if args.summary:
        _summary(report)
    else:
        print(json.dumps(report))


if __name__ == "__main__":
    main()
