"""Reconcile from planned queries. Counts never use the number of candidate pairs as searches."""
from collections import Counter
from itertools import combinations
from math import comb

from ops.v6.adjudicate import check_stage
from .types import check


def rate(count, total):
    return count / total if total else None


def reconcile(inputs, submitted, predictions):
    expected = set(inputs)
    check(len(expected) == len(inputs))
    for ids in (submitted, predictions):
        check(len(ids) == len(expected) and set(ids) == expected)


def enrollment(pool, method):
    keys = {h: r.key(method) for h, r in pool.items() if r and r.key(method)}
    sizes = sorted(Counter(keys.values()).values())
    collisions = [[a, b] for a, b in combinations(sorted(keys), 2) if keys[a] == keys[b]]
    check(sum(comb(s, 2) for s in sizes) == len(collisions))
    n, complete, singles = len(pool), len(keys), sizes.count(1)
    return dict(planned=n, complete=complete, incomplete=n-complete, classes=len(sizes),
                class_sizes=sizes, largest=max(sizes, default=0), singletons=singles,
                ambiguous=complete-singles, singleton_coverage=rate(singles, n),
                ceiling=rate(singles, n) if n == complete else None, equal_pairs=len(collisions),
                comparable_pairs=comb(complete, 2), planned_pairs=comb(n, 2), collisions=collisions)


def _comparable(case):
    return case["outcome"] != "excluded" and case["reason"] in ("unique", "tie", "no_match", "threshold", "margin")


def transitions(before, after):
    reconcile(before, after, after)
    changes = {key: [] for key in ("gained_correct", "lost_correct", "new_wrong", "wrong_avoided",
                                  "newly_unknown", "unknown_to_choice", "changed_wrong", "unavailable")}
    matrix = Counter()
    for key in sorted(before):
        left, right = before[key], after[key]
        a, b = left["outcome"], right["outcome"]
        matrix[f"{a} to {b}"] += 1
        for name, flag in (
            ("gained_correct", a != "correct" and b == "correct"),
            ("lost_correct", a == "correct" and b != "correct"),
            ("new_wrong", a in ("correct", "unknown") and b == "wrong"),
            ("wrong_avoided", a == "wrong" and b in ("correct", "unknown")),
            ("newly_unknown", a in ("correct", "wrong") and b == "unknown"),
            ("unknown_to_choice", a == "unknown" and b in ("correct", "wrong")),
            ("changed_wrong", a == b == "wrong" and left["selected"] != right["selected"]),
            ("unavailable", not (_comparable(left) and _comparable(right))),
        ):
            if flag:
                changes[name].append(key)
    return dict(changes, matrix=dict(matrix), counts={k: len(v) for k, v in changes.items()})


def _activity(rows):
    """Count positions once. A withdrawal has no stage and contributes to none of these counts."""
    return dict(issued=sum(row["issued"] is True for row in rows),
                attempted=sum(row["attempted"] is True for row in rows),
                attempts_unknown=sum(row["issued"] is True and row["attempted"] is None for row in rows))


def _comparison(case):
    complete = case["pool_resolved"] and case["actual"] == case["readable"] == case["intended"] > 0
    kind = "unavailable"
    if _comparable(case):
        kind = "complete" if complete else "reduced"
    return dict(case, gallery_complete=complete, comparison=kind)


def _breakdown(cases, kind):
    counts = Counter(c["outcome"] for c in cases.values() if c["comparison"] == kind)
    total = counts.total()
    return dict(queries=total, correct=counts["correct"], wrong=counts["wrong"], unknown=counts["unknown"],
                accuracy=rate(counts["correct"], total))


def summarize(cases):
    cases = {p: _comparison(case) for p, case in cases.items()}
    for case in cases.values():
        check("issued" in case and "attempted" in case)
        check_stage(case["reason"], case["issued"], case["attempted"])
        check(case["attempted"] is True or case["outcome"] == "excluded")
    counts = Counter(c["outcome"] for c in cases.values())
    reasons = Counter(c["reason"] for c in cases.values() if c["outcome"] == "unknown")
    correct, wrong, unknown = (counts[k] for k in ("correct", "wrong", "unknown"))
    planned, selected = len(cases), correct+wrong
    eligible = planned-counts["excluded"]
    activity = _activity(cases.values())
    comparisons = {kind: _breakdown(cases, kind) for kind in ("complete", "reduced")}
    comparable = sum(part["queries"] for part in comparisons.values())
    check(selected+unknown == eligible <= activity["attempted"] <= activity["issued"] <= planned
          and selected <= comparable)
    per_attempt = None if activity["attempts_unknown"] else rate(selected, activity["attempted"])
    return dict(planned=planned, **activity, eligible=eligible, comparable=comparable,
                missing=planned-comparable, excluded=planned-eligible,
                unresolved=sum(c["reason"] == "clock_unresolved" or not c["pool_resolved"] for c in cases.values()),
                correct=correct, wrong=wrong, unknown=unknown, reasons=dict(reasons),
                selected=selected, correct_rate=rate(correct, eligible), wrong_rate=rate(wrong, eligible),
                unknown_rate=rate(unknown, eligible), wrong_per_selected=rate(wrong, selected),
                selected_per_attempt=per_attempt, selected_per_comparable=rate(selected, comparable),
                coverage=rate(comparable, planned), comparisons=comparisons, complete_gallery=bool(cases) and
                all(c["gallery_complete"] for c in cases.values()), cases=cases)


def differences(left, right, android):
    from .types import COMPONENTS, FIELDS
    names = FIELDS if android else FIELDS[:-1]
    labels = [*names, *COMPONENTS, "C4"] + (["C4M"] if android else [])
    if not left or not right:
        return dict.fromkeys(labels, "unavailable")

    def parts(r):
        return [*r.values[:len(names)], *r.groups, r.key()] + ([r.key("C4M")] if android else [])

    return {k: "unavailable" if a is None or b is None else "same" if a == b else "different"
            for k, a, b in zip(labels, parts(left), parts(right), strict=True)}


def stability(visits, slots, android):
    from .types import COMPONENTS
    out = {}
    for step in "RP":
        comparisons = {s: differences(visits[s+"-S"].reading, visits[s+"-"+step].reading, android)
                       for s in slots}
        stats = {}
        for label in next(iter(comparisons.values())):
            counts = Counter(d[label] for d in comparisons.values())
            same, diff = counts["same"], counts["different"]
            stats[label] = dict(same=same, different=diff, unavailable=counts["unavailable"],
                                same_planned=rate(same, len(slots)), same_comparable=rate(same, same+diff))
            if label in COMPONENTS:
                a, b = COMPONENTS[label]
                splits = Counter((d[a], d[b]) for d in comparisons.values())
                stats[label].update(first_only=splits["different", "same"],
                                    second_only=splits["same", "different"],
                                    both=splits["different", "different"])
        out[step] = stats
    return out


def coverage(visits, android):
    from .types import FIELDS
    positions = {p: v.summary() for p, v in visits.items()}
    for p, visit in visits.items():
        positions[p]["option"] = ("inapplicable" if not android else "not_recorded" if not visit.states
                                  else "declined" if visit.states[-1] == "skipped" else "opted_in")
    statuses = Counter(v.status for v in visits.values())
    comparable = sum(v.reading is not None and v.reading.complete for v in visits.values())
    eligible = sum(v.eligible for v in visits.values())
    result = dict(planned=len(visits), **_activity(positions.values()),
                  eligible=eligible, comparable=comparable, excluded=len(visits)-eligible,
                  missing=len(visits)-comparable, unresolved=statuses["clock_unresolved"],
                  limited=sum(v.limited for v in visits.values()), dispositions=dict(statuses))
    if android:
        enhanced = sum(bool(v.reading and v.reading.key("C4M")) for v in visits.values())
        result.update(enhanced_comparable=enhanced, enhanced_missing=len(visits)-enhanced)
    availability = {k: dict(Counter(v.states[i] if v.states else "not_collected" for v in visits.values()))
                    for i, k in enumerate(FIELDS) if android or i < 8}
    return positions, result, availability
