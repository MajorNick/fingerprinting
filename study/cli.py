"""Run the fixed, exploratory pilot offline. Never release individual records."""

import json
import os
import secrets
import sys
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from types import MappingProxyType

from ops import require, transfer
from ops.commands import Parser
from ops.coordinator import DEVIATIONS, NON_ATTEMPTS, UNVERIFIED
from ops.records import is_hex, unique_fields
from ops.roster import ROOT, pilot_manifest

from .exact import ExactIndex
from .manifest import CHECKPOINTS, PLATFORMS
from .metrics import CASES, Trial, summarize_cases
from .replay import replay
from .types import Decision, Policy, Reference, Weights, parse_observation
from .weighted import rule


VARIANTS = (("no_canvas", False), ("with_canvas", True))


@dataclass(frozen=True, slots=True, repr=False)
class Sealed:
    pool: tuple[Reference, ...]
    failed: frozenset[str]
    unavailable: Mapping[str, int]
    decisions: Mapping[str, Mapping[str, Decision]]


def seal_predictions(scoring) -> Sealed:
    """Analyst stage. Accept only the two blinded arrays. Seal both before evaluation."""
    require(type(scoring) is dict and scoring.keys() == {"references", "queries"})
    seen = set()
    for batch in scoring.values():
        require(type(batch) is list)
        for row in batch:
            require(type(row) is dict and row.keys() == {"id", "observation"})
            require(is_hex(row["id"], 32) and row["id"] not in seen)
            seen.add(row["id"])
    pool = tuple(Reference(r["id"], parse_observation(r["observation"]))
                 for r in scoring["references"])
    queries = {r["id"]: parse_observation(r["observation"])
               for r in scoring["queries"] if r["observation"] is not None}
    failed = frozenset(r["id"] for r in scoring["queries"] if r["observation"] is None)
    variants = {}
    for name, canvas in VARIANTS:
        results = replay(list(queries.values()), pool, partial(ExactIndex, canvas=canvas))
        decisions = dict(zip(queries, results, strict=True))
        decisions.update({key: Decision(None, "collection_failed") for key in failed})
        variants[name] = MappingProxyType(decisions)
    unavailable = Counter(g.status for q in queries.values() for g in q.groups if g.status != "available")
    return Sealed(pool, failed, MappingProxyType(unavailable), MappingProxyType(variants))


def _schedule(config):
    """Check the public plan against the canonical, blank roster before opening a wave."""
    with open(config, encoding="utf8") as stream:
        plan = json.load(stream, object_pairs_hook=unique_fields)
    rows = pilot_manifest().rows
    slots = [s for s in rows if not s.network]
    require(type(plan) is dict and plan.keys() == {"checkpoint", "slots_per_platform", "planned"})
    for key in ("slots_per_platform", "planned"):
        require(type(plan[key]) is dict and all(type(n) is int for n in plan[key].values()))
    require({s.checkpoint for s in rows if s.case} == {plan["checkpoint"]} == {CHECKPOINTS[0]})
    for platform in PLATFORMS:
        counts = Counter(s.role for s in slots if s.platform == platform)
        require(dict(counts) == plan["slots_per_platform"] == dict(normal=4, private=4, unseen=4))
    planned = dict(slots=len(slots), anchors=sum(s.case is None for s in rows),
                   returns=sum(s.network is not None for s in rows),
                   U=sum(s.case == "U" for s in rows), visits=len(rows))
    require(planned == plan["planned"])
    return rows, planned


# Only coordinator-defined codes may appear as keys in an aggregate report.
REASONS = {
    "valid": (None, "marker_unverified"),
    "collection_failed": ("witnessed_failure",),
    "unverified": (*UNVERIFIED, "network_unverified", "missing_anchor", "lost_intake"),
    "deviation": (*DEVIATIONS, "marker_present", "outside_window", "out_of_order",
                  "network_mismatch", "future_anchor"),
    "no_show": ("no_show",), "declined": ("declined",),
    "expired": ("expired", "lost_intake"), "withdrawn": (None,),
}


def _reconcile(rows, sealed, labels):
    """Evaluator stage. Reconcile every disposition, including unassigned positions."""
    require(type(labels) is list and len(labels) == len(rows))
    anchors, trials = [], []
    for item in labels:
        require(type(item) is dict and item.keys() == {
            "id", "case", "platform", "status", "reason", "attempted", "expected_ref",
        })
        status, reason = item["status"], item["reason"]
        require(status in REASONS and reason in REASONS[status])
        if reason == "not_new":
            require(item["case"] == "U")
        if reason in ("network_mismatch", "network_unverified", "outside_window",
                      "out_of_order", "missing_anchor"):
            require(item["case"] not in (None, "U"))
        if item["case"] is None:
            require(reason != "future_anchor")
            require(item["attempted"] is (status not in NON_ATTEMPTS) and item["expected_ref"] is None)
            if status in ("valid", "collection_failed"):
                require(is_hex(item["id"], 32))
            else:
                require(item["id"] is None)
            anchors.append(item)
        else:
            trials.append(Trial(**item))
    require(Counter((l["case"], l["platform"]) for l in labels) ==
            Counter((s.case, s.platform) for s in rows))
    enrolled = {a["id"]: a for a in anchors if a["id"]}
    require(len(enrolled) == sum(bool(a["id"]) for a in anchors))
    require(enrolled.keys() == {r.ref_id for r in sealed.pool})
    for ref in sealed.pool:
        if enrolled[ref.ref_id]["status"] == "collection_failed":
            require(all(g.status != "available" for g in ref.observation.groups))
    require({t.id for t in trials if t.status == "collection_failed"} == sealed.failed)
    query_ids = {t.id for t in trials if t.id}
    require(all(predictions.keys() == query_ids for predictions in sealed.decisions.values()))
    # The pilot has no independent household aliases. Check only what the labels can prove.
    assigned, arms = set(), {}
    for t in trials:
        if t.expected_ref:
            anchor = enrolled.get(t.expected_ref)
            require(anchor and anchor["platform"] == t.platform)
            require(arms.setdefault(t.expected_ref, t.case[0]) == t.case[0])
            require((t.case, t.expected_ref) not in assigned)
            assigned.add((t.case, t.expected_ref))
    return anchors, trials


def _enrollment(pool, canvas):
    required = [r.observation.groups[:5 if canvas else 4] for r in pool]
    counts = Counter(groups for groups in required if all(g.status == "available" for g in groups))
    return dict(distinct_signatures=len(counts),
                ambiguous_records=sum(n for n in counts.values() if n > 1),
                incomplete_records=len(pool) - sum(counts.values()))


def _outcome(outcome, case):
    if case == "U":
        return dict(false_links=outcome.false_links, unknown=outcome.u_unknown)
    return dict(correct=outcome.correct, wrong=outcome.wrong, unknown=outcome.return_unknown)


def _case_result(table, case, source, size):
    require(table.unknown_reasons.keys() <= {
        "missing", "tie", "no_match", "collection_failed", "missing_decision",
    })
    result = dict(observed=_outcome(table.observed, case),
                  conservative=_outcome(table.conservative, case),
                  unknown_reasons=dict(table.unknown_reasons))
    if source == "operator":
        metric = "false_link_rate" if case == "U" else "correct_rate"
        result[metric] = {
            name: (values.u_error if case == "U" else values.correct_rate) if size else None
            for name, values in (("observed", table.observed), ("conservative", table.conservative))
        }
    return result


def _coverage(table, size):
    return dict(status="exploratory" if size and table.valid else "unmeasured",
                planned=table.planned, attempted=table.attempted, valid=table.valid,
                scoreable=table.scoreable, dispositions=dict(table.dispositions),
                reasons=dict(table.reasons))


def _report(rows, planned, source, sealed, labels):
    anchors, trials = _reconcile(rows, sealed, labels)
    size = len(sealed.pool)
    summaries = {name: summarize_cases(trials, predictions)
                 for name, predictions in sealed.decisions.items()}
    coverage = summaries["no_canvas"]  # Same query roster and failures under both controls.
    return {
        "source": source, "verdict": "exploratory", "planned": planned,
        "checkpoint": CHECKPOINTS[0], "pool_size": size,
        "field_grid": dict(status="unmeasured", pools=[100, 1000, 10000, 100000],
                           checkpoints=CHECKPOINTS, cases=CASES),
        "enrollment": dict(planned=len(anchors), attempted=sum(a["attempted"] for a in anchors),
                           valid=size, dispositions=dict(Counter(a["status"] for a in anchors)),
                           reasons=dict(Counter(a["reason"] for a in anchors if a["reason"]))),
        "cases": {case: _coverage(cell.total, size) for case, cell in coverage.items()},
        "unavailable_query_groups": dict(sorted(sealed.unavailable.items())),
        "platforms": {
            p: dict(enrolled=sum(a["platform"] == p and bool(a["id"]) for a in anchors),
                    valid={case: cell.by_platform[p].valid for case, cell in coverage.items()})
            for p in PLATFORMS
        },
        "exact": {
            name: dict(enrollment=_enrollment(sealed.pool, canvas), cases={
                case: _case_result(cell.total, case, source, size)
                for case, cell in summaries[name].items()
            }) for name, canvas in VARIANTS
        },
    }


def pilot(config):
    rows, planned = _schedule(config)
    wave = os.environ["FIELDBOOK_WAVE"]
    sealed = seal_predictions(transfer.load_scoring(wave))
    labels = transfer.load_labels(wave)
    return _report(rows, planned, "operator", sealed, labels)


def _synthetic_controls():
    """A separate artificial tie with hand-written weights, never a pilot fit."""
    with (ROOT / "fixtures/twins.json").open(encoding="utf8") as stream:
        pool = tuple(Reference(r["ref_id"], parse_observation(r["observation"]))
                     for r in json.load(stream))
    frequencies = tuple(Counter(g.token for g in group)
                        for group in zip(*(ref.observation.groups for ref in pool)))
    model = Weights("synthetic", frequencies, ((1, 1, -1),) * 5, 0, "0" * 64)
    ties = 0
    for _, canvas in VARIANTS:
        compare = rule(Policy(model.wave, canvas, model))
        decision, = replay([pool[0].observation], pool, compare)
        ties += decision.reason == "tie" and decision.ref_id is None
    return dict(weighted_ties=ties)


def rehearse(config):
    """Create a fresh in-memory fixture. No access to field files or intake."""
    rows, planned = _schedule(config)
    exceptions = {
        "P04-0": ("collection_failed", "witnessed_failure"),
        "P05-1": ("deviation", "marker_present"),
        "P06-1": ("deviation", "network_mismatch"),
        "P07-1": ("deviation", "device_mismatch"),
        "P08-1": ("collection_failed", "witnessed_failure"),
        "P09-0": ("no_show", "no_show"),
        "P10-0": ("unverified", "interrupted"),
    }
    values = {s.unit_id: [dict(status="available", token=secrets.token_hex(32)) for _ in range(5)]
              for s in rows if not s.network}
    values["P02"] = values["P01"]  # A shared observation in the fabricated pool.
    values["P03"][-1] = dict(status="skipped")
    values["P11"] = values["P03"]  # One first visit collides with a single anchor.
    scoring = {"references": [], "queries": []}
    ids = {}
    for s in rows:
        status, _ = exceptions.get(s.visit_id, ("valid", None))
        if status not in ("valid", "collection_failed"):
            continue
        groups = values[s.unit_id]
        if s.visit_id == "P04-1":
            groups = [dict(status="blocked")] * 4 + [dict(status="skipped")]
        if status == "collection_failed":
            groups = None if s.case else [dict(status="error")] * 4 + [dict(status="skipped")]
        observation = dict(version=1, groups=groups) if groups else None
        ids[s.visit_id] = secrets.token_hex(16)
        scoring["queries" if s.case else "references"].append(dict(
            id=ids[s.visit_id], observation=observation))
    for batch in scoring.values():
        secrets.SystemRandom().shuffle(batch)
    sealed = seal_predictions(scoring)
    labels = []
    for s in rows:
        status, reason = exceptions.get(s.visit_id, ("valid", None))
        handle = ids.get(s.visit_id)
        expected = ids[s.unit_id + "-0"] if s.network and handle else None
        labels.append(dict(id=handle, case=s.case, platform=s.platform, status=status,
                           reason=reason, attempted=status not in NON_ATTEMPTS, expected_ref=expected))
    report = _report(rows, planned, "synthetic", sealed, labels)
    report["synthetic_controls"] = _synthetic_controls()
    return report


def _display(value, indent=0):
    """Keep short rows together while preserving machine-readable JSON."""
    flat = json.dumps(value)
    if type(value) is not dict or len(flat) + indent <= 114:
        return flat
    prefix = "\n" + " " * indent
    entries = (json.dumps(k) + ": " + _display(v, indent + 2) for k, v in value.items())
    return "{" + prefix + "  " + ("," + prefix + "  ").join(entries) + prefix + "}"


def main():
    try:
        parser = Parser(allow_abbrev=False, description=__doc__)
        parser.add_argument("action", choices=("rehearse", "pilot"))
        parser.add_argument("--config", required=True, help="Public pilot plan")
        args = parser.parse_args()
        report = pilot(args.config) if args.action == "pilot" else rehearse(args.config)
        print(_display(report))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        print("Run refused. Check the pilot plan and the current private freeze.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
