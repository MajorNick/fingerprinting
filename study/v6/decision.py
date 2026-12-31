"""Prespecified engineering decision for one Android panel. No qualification path."""
from collections import Counter

from ops.v6.protocol import PAIRS, PRIMARY_SCOPES
from .types import check

CATEGORIES = ("baseline_incomplete", "already_separate", "major_unavailable", "still_tied",
              "split_return_unverified", "split_unstable", "split_and_repeated")


def category(a, b, ra, rb):
    if not a or not b or not a.complete or not b.complete:
        return "baseline_incomplete"
    if a.key() != b.key():
        return "already_separate"
    if not a.major or not b.major:
        return "major_unavailable"
    if a.major == b.major:
        return "still_tied"
    if not ra or not rb or not ra.key("C4M") or not rb.key("C4M"):
        return "split_return_unverified"
    if a.key("C4M") != ra.key("C4M") or b.key("C4M") != rb.key("C4M"):
        return "split_unstable"
    return "split_and_repeated"


def classify(visits, enhanced):
    items, counts = {}, Counter()
    for a, b in PAIRS:
        kind = category(*(visits[p].reading for p in (a+"-S", b+"-S", a+"-P", b+"-P")))
        both = kind == "split_and_repeated" and all(
            enhanced[s+"-P"]["outcome"] == "correct" for s in (a, b))
        items[a+"/"+b] = dict(category=kind, both_unique=both)
        counts[kind] += 1
    check(counts.total() == len(items) == 10)
    assessable = ("still_tied", "split_unstable", "split_and_repeated")
    return dict(items=items, planned=len(items), counts={k: counts[k] for k in CATEGORIES},
                reproduced=sum(counts[k] for k in CATEGORIES[2:]),
                assessable=sum(counts[k] for k in assessable),
                assessable_counts={k: counts[k] for k in assessable},
                both_unique=sum(item["both_unique"] for item in items.values()))


def assess(views, pairs, complete, synthetic):
    scopes = PRIMARY_SCOPES
    changes = {s: views[s]["changes"]["C4-C4M"] for s in scopes}
    new = {s: changes[s]["new_wrong"] for s in scopes}
    residual = {s: sorted(p for p, item in views[s]["methods"]["C4M"]["cases"].items()
                          if item["outcome"] == "wrong") for s in scopes}
    wrong_counts = {s: dict(c4=views[s]["methods"]["C4"]["wrong"], new_wrong=len(new[s]),
                            wrong_avoided=changes[s]["counts"]["wrong_avoided"],
                            both_wrong=changes[s]["matrix"].get("wrong to wrong", 0),
                            residual_wrong=len(residual[s])) for s in scopes}
    lost = changes["full"]["lost_correct"]
    gain = views["full"]["methods"]["C4M"]["correct"] - views["full"]["methods"]["C4"]["correct"]
    reasons = []
    if not complete or not pairs["assessable"]:
        result = "inconclusive"
        if not complete:
            reasons.append("incomplete_panel")
        if not pairs["assessable"]:
            reasons.append("no_assessable_collision")
    else:
        if any(new.values()):
            reasons.append("new_wrong")
        if lost:
            reasons.append("lost_correct")
        if not pairs["both_unique"]:
            reasons.append("no_useful_split")
        if gain <= 0:
            reasons.append("no_net_gain")
        result = "do_not_advance" if reasons else "replicate_feature"
    return dict(illustration=result if synthetic else None, recommendation="simulation_only" if synthetic else result,
                new_wrong=new, residual_wrong=residual, wrong_counts=wrong_counts,
                lost_correct=lost, net_correct=gain, reasons=reasons)
