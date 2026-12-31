"""Construct scopes before blinding. The scorer never gets labels, order or metadata."""
from dataclasses import dataclass
import secrets
from types import MappingProxyType

from ops.v6.adjudicate import adjudicate, strictly_ordered
from ops.v6.protocol import PAIRS, schedule
from study.types import Decision
from . import limits
from .decision import assess, classify
from .exact import exact
from .folds import partitions
from .metrics import coverage, differences, enrollment, reconcile, stability, summarize, transitions
from .types import Reading, check
from .weighted import decide, joint_ratio


def earlier(times, at):
    return sorted(k for k, t in times.items() if t is not None and t < at), at in times.values()


@dataclass(frozen=True, slots=True)
class Search:
    query: Reading
    pool: dict
    intended: int


def seal(method, searches, model):
    """Evaluate anonymous, independently shuffled requests. No answer key here."""
    predictions = {}
    for handle, task in searches.items():
        if method == "FS4":
            result = (decide(task.query, task.pool, model.ratios, task.intended) if model
                      else Decision(None, "fold_unavailable"))
        else:
            result = exact(method, task.query, task.pool)
        predictions[handle] = result
    return MappingProxyType(predictions)


def _random_map(entries):
    order = list(entries)
    secrets.SystemRandom().shuffle(order)
    result = {k: secrets.token_hex(16) for k in order}
    check(len(result) == len(set(result.values())) == len(order))
    return result


def _method(method, visits, pools, model):
    # pools maps each planned query to (candidate slots, intended size, non-scoring reason).
    refs = _random_map(sorted({s for slots, _, _ in pools.values() for s in slots}))
    aliases = _random_map(pools)
    names = {v: k for k, v in refs.items()}
    check(not set(names) & set(aliases.values()))
    searches, cases = {}, {}
    for p, h in aliases.items():
        slots, intended, blocked = pools[p]
        visit = visits[p]
        candidates = {refs[s]: visits[s+"-S"].reading for s in refs
                      if s in slots and visits[s+"-S"].reading}
        if method == "FS4":
            readable = (sum(joint_ratio(visit.reading, x, model.ratios) is not None for x in candidates.values())
                        if model and visit.reading else 0)
        else:
            readable = sum(bool(x.key(method)) for x in candidates.values())
        cases[p] = dict(actual=len(candidates), intended=intended, readable=readable,
                        pool_resolved=blocked is None, issued=visit.issued, attempted=visit.attempted,
                        selected=None, reason=visit.status, outcome="excluded")
        if not visit.eligible:
            continue
        if not visit.reading or blocked or not candidates:
            cases[p].update(outcome="unknown", reason=("collection_failed" if not visit.reading
                            else blocked or "incomplete_gallery"))
            continue
        searches[h] = Search(visit.reading, candidates, intended)
    valid = {aliases[p] for p, (slots, _, blocked) in pools.items() if visits[p].reading and not blocked
             and any(visits[s+"-S"].reading for s in slots)}
    sealed = seal(method, searches, model)
    reconcile(valid, searches, sealed)
    for p, h in aliases.items():
        if h not in sealed:
            continue
        answer = sealed[h]
        check(type(answer) is Decision and (answer.ref_id is None or answer.ref_id in searches[h].pool))
        allowed = {"unique", "tie", "no_match", "missing"}
        if method == "C4M":
            allowed.update(("missing_major", "missing_rival_major"))
        if method == "FS4":
            allowed = {"unique", "tie", "insufficient", "threshold", "margin",
                       "incomplete_gallery", "fold_unavailable"}
        check(answer.reason in allowed)
        check((answer.ref_id is not None) == (answer.reason == "unique"))
        selected = names.get(answer.ref_id)
        outcome = "unknown" if not selected else "correct" if selected == p.split("-")[0] else "wrong"
        cases[p].update(outcome=outcome, selected=selected, reason=answer.reason)
    return summarize({p: cases[p] for p in pools})


def _view(methods, visits, pools, model=None):
    results = {m: _method(m, visits, pools, model) for m in methods}
    return _paired(results)


def _paired(results):
    methods = list(results)
    changes = {a+"-"+b: transitions(results[a]["cases"], results[b]["cases"])
               for i, a in enumerate(methods) for b in methods[i+1:]}
    return dict(methods=results, changes=changes)


def _bands(full, positions):
    # Subset sealed predictions. Filtering the gallery here would change the question.
    return {band: _paired({name: summarize({p: c for p, c in result["cases"].items()
                                            if (positions[p]["band"] or "unbanded") == band})
                           for name, result in full["methods"].items()})
            for band in ("30–299", "300–600", "unbanded")}


def _pool(slots, queries, remove=False):
    pools = {}
    for p in queries:
        selected = [s for s in slots if not remove or s != p.split("-")[0]]
        pools[p] = selected, len(selected), None
    return pools


def _timed(slots, visits, queries, *, all_required=False):
    times = {s: visits[s+"-S"].at for s in slots}
    pools = {}
    for p in queries:
        at = visits[p].at
        if at is None:
            # Preserve the scheduled size without inferring which starts actually preceded this visit.
            planned = len(slots) if all_required else slots.index(p.split("-")[0]) + 1
            pools[p] = ([], planned, "clock_unresolved")
            continue
        candidates, tied = earlier(times, at)
        intended = len(slots) if all_required else len(candidates) + sum(
            t is None and slots.index(s) <= slots.index(p.split("-")[0]) for s, t in times.items())
        blocked = "clock_unresolved" if tied else None
        if all_required and any(t is not None and t > at for t in times.values()):
            blocked = "future_reference"
        pools[p] = (candidates, intended, blocked)
    return pools


def _views(plan, visits, anchors, android):
    methods = ("C4", "C4M") if android else ("C4", "C3")
    queries = [s+"-P" for s in anchors]
    views = {}
    def add(name, pools, rules=methods, model=None):
        check(name not in views)
        views[name] = _view(rules, visits, pools, model)

    add("full", _pool(anchors, queries))
    add("remove_own", _pool(anchors, queries, True))
    add("enrollment_removal", _pool(anchors, [s+"-S" for s in anchors], True))
    add("chronological", _timed(anchors, visits, queries))
    folds = {}
    if android:
        withheld = [r["slot"]+"-H" for r in plan if r["visits"] == "H"]
        add("withheld", _timed(anchors, visits, withheld, all_required=True))
        for label, test, held, model, summary in partitions(plan, visits):
            folds[label] = summary
            rules = (*methods, "FS4")
            add(f"fold_{label}_returns", _pool(test, [s+"-P" for s in test]), rules, model)
            add(f"fold_{label}_withheld", _timed(test, visits, [held[0]+"-H"], all_required=True), rules, model)
    else:
        for i in ("1", "2", "3"):
            slots = [r["slot"] for r in plan if r["pair"] == i]
            probes = [s+"-P" for s in slots]
            add("pair_"+i, _pool(slots, probes))
            add("pair_"+i+"_rival", _pool(slots, probes, True))
            add("pair_"+i+"_chronological", _timed(slots, visits, probes[1:], all_required=True))
    return views, folds


def evaluate(panel, rows, build, scope, *, source):
    check(source in ("synthetic", "supervised"))
    android = panel == "android"
    plan = schedule(panel)
    anchors = [r["slot"] for r in plan if r["visits"] == "SRP"]
    visits = adjudicate(panel, rows, build, scope)
    positions, counts, states = coverage(visits, android)
    views, folds = _views(plan, visits, anchors, android)
    pool = {s: visits[s+"-S"].reading for s in anchors}
    galleries = {m: enrollment(pool, m) for m in (("C4", "C4M") if android else ("C4", "C3"))}
    ordered = strictly_ordered(visits)
    baseline = counts["comparable"] == len(visits) and ordered
    complete = baseline and (not android or all(v.reading.major for v in visits.values()))
    result = dict(panel=panel, source=source, live="not_run" if source == "synthetic" else "supervised",
                  software_verification="local_consistency_checked", **limits(), complete=complete,
                  baseline_complete=baseline, ordered=ordered, enrollment=galleries,
                  coverage=counts, positions=positions, availability=states, views=views,
                  bands=_bands(views["full"], positions),
                  stability=stability(visits, anchors, android), recommendation="exploratory_only")
    if counts["limited"]:
        extra = adjudicate(panel, rows, build, scope, diagnostic=True)
        result["limited_diagnostic"] = dict(stability=stability(extra, anchors, android),
                                             coverage=coverage(extra, android)[1],
                                             full=_views(plan, extra, anchors, android)[0]["full"])
    if android:
        primary = views["full"]["methods"]
        pairs = classify(visits, primary["C4M"]["cases"])
        controls = {s: {m: v["cases"][s+"-P"] for m, v in primary.items()}
                    for s in anchors if all(s not in pair for pair in PAIRS)}
        decision = assess(views, pairs, complete, source == "synthetic")
        result.update(pairs=pairs, folds=folds, former_singletons=controls,
                      new_collisions=[p for p in galleries["C4"]["collisions"] if tuple(p) not in PAIRS],
                      decision=decision, recommendation=decision["recommendation"])
    else:
        result["differences"] = {s+"-P": {ref: differences(visits[s+"-P"].reading, pool[ref], False)
                                          for ref in anchors} for s in anchors}
    return result
