"""Recount public relationships. Catalog refinement exists only in this module."""
from collections import Counter
import csv
from itertools import combinations
from math import comb

from ops import require, safari_lookalikes
from ops.v5.history import _pairs
from ops.v6.protocol import PAIRS, STUDIES, schedule
from study.exact import ExactIndex
from study.types import Group, Observation, Reference
from . import limits


def _rows(folder, name):
    with (folder / f"{name}.csv").open(encoding="utf8", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        require(len(set(reader.fieldnames)) == len(reader.fieldnames))
        rows = list(reader)
    require(all(None not in r and None not in r.values() for r in rows))
    return rows


def _android_sources(root):
    folder = root/"android-models-30"
    plan, visits = (_rows(folder, name) for name in ("schedule", "visits"))
    models = {r["slot"]: r for r in plan}
    require(len(models) == len(plan) == len(visits) == 30)
    keys = {}
    for visit in visits:
        s = visit["slot"]
        require(s in models and s not in keys)
        row = models[s]
        require(visit["live_model"] == row["model"] and visit["android"] == row["android"]+".0"
                and visit["browser"] == row["browser"] and visit["mode"] == row["mode"]
                and visit["groups_available"] == "4" and visit["joined"] == "yes"
                and visit["marker"] == "fresh")
        rivals = visit["tied_with"].split()
        require(len(rivals) == len(set(rivals)) and s not in rivals and set(rivals) <= models.keys())
        keys[s] = tuple(sorted([s, *rivals]))
    require(all(keys[t] == group for group in keys.values() for t in group))
    require({(s, t) for s in keys for t in keys[s] if s < t} == set(PAIRS))

    groups = {}
    for row in _rows(folder, "group-counts"):
        pool, name = row.pop("pool"), row.pop("group")
        selected = [s for s, m in models.items() if pool in
                    ("All", m["manufacturer"], "Android " + m["android"])]
        counts = Counter(keys[s] for s in selected)
        equal = sum(comb(n, 2) for n in counts.values())
        values = {k: int(v) for k, v in row.items()}
        require(selected and values["pairs"] == comb(len(selected), 2)
                and 1 <= values["distinct_values"] <= len(counts)
                and 0 <= values["only_difference"] <= values["pairs"] - values["equal_pairs"]
                and values["equal_pairs"] >= equal
                and values["without_group_pairs"] == equal + values["only_difference"]
                and 0 <= values["without_group_singletons"] <= list(counts.values()).count(1))
        by_group = groups.setdefault(pool, {})
        require(name not in by_group)
        by_group[name] = values
    expected = {"All", *(m["manufacturer"] for m in plan), *("Android "+m["android"] for m in plan)}
    require(groups.keys() == expected and all(g.keys() == {"Environment", "Display", "Hardware", "Region"}
                                             for g in groups.values()))
    return models, keys, groups["All"]


def _panel(keys):
    # Fabricated classes carry only whole-key equality, never component information.
    symbols = {key: Group("available", f"{i:064x}") for i, key in enumerate(sorted(set(keys.values())))}
    observations = {s: Observation(1, (symbols[key],)*4 + (Group("skipped"),)) for s, key in keys.items()}
    repeats, removals = {}, {}
    for slot in sorted(keys):
        for dest, excluding in ((repeats, None), (removals, slot)):
            pool = tuple(Reference(s, obs) for s, obs in observations.items() if s != excluding)
            answer = ExactIndex(pool, canvas=False)(observations[slot])
            hits = [s for s in keys if s != excluding and keys[s] == keys[slot]]
            expected = hits[0] if len(hits) == 1 else ("tie" if hits else "no_match")
            require((answer.ref_id or answer.reason) == expected)
            dest[slot] = expected
    n = len(keys)
    sizes = Counter(Counter(keys.values()).values())
    collisions = [[s, t] for s, t in combinations(sorted(keys), 2) if keys[s] == keys[t]]
    require(sum(comb(size, 2)*count for size, count in sizes.items()) == len(collisions))
    return dict(models=n, pairs=comb(n, 2), equal_pairs=len(collisions), collisions=collisions,
                classes=sum(sizes.values()), singletons=sizes[1], size_counts=dict(sizes),
                ceiling=[sizes[1], n], repeats=repeats, removals=removals,
                wrong=sum(r in keys for r in removals.values()),
                tie=sum(r == "tie" for r in removals.values()),
                no_match=sum(r == "no_match" for r in removals.values()))


def _android(root):
    anchors = {r["slot"] for r in schedule("android", root) if r["visits"] == "SRP"}
    models, keys, groups = _android_sources(root)
    # This is a hypothetical perfect catalog split. No version was measured.
    refined = {s: (key, models[s]["android"]) for s, key in keys.items()}
    full, imagined = _panel(keys), _panel(refined)
    before, after = full["removals"], imagined["removals"]
    transitions = dict(new_wrong=[s for s in before if before[s] not in keys and after[s] in keys],
                       wrong_avoided=[s for s in before if before[s] in keys and after[s] not in keys])
    return dict(full=full, catalog_counterfactual=imagined,
                anchors=_panel({s: k for s, k in keys.items() if s in anchors}),
                anchor_counterfactual=_panel({s: k for s, k in refined.items() if s in anchors}),
                groups=groups, transitions=transitions, returns_measured=0)


def _summary(rows):
    hist = Counter(row["outcome"] for row in rows)
    return dict(n=len(rows), repeat=sum(r["own"] for r in rows), correct=hist["correct"],
                wrong=hist["wrong"], tie=hist["tie"], no_match=hist["no_match"],
                unknown=hist["tie"] + hist["no_match"] + hist["incomplete"],
                incomplete=hist["incomplete"], other_alone=sum(r["other"] for r in rows),
                identical_flags=sum(r["same_flags"] for r in rows),
                address_leaks=sum(r["leak"] for r in rows),
                address_changed=sum(r["address_changed"] for r in rows))


def _safari(root, released):
    mode = released["start"]
    folder = root/"safari-lookalikes"
    if mode == "private":
        folder /= "private-starts"
    # Reuse schedule digest, clock, marker and triangle checks. Recount each direction independently.
    source = safari_lookalikes.read(folder, private=mode == "private")
    require(len(source["pairs"]) == source["scheduled"])
    queries = []
    identical = 0
    for pair in source["pairs"]:
        edges = {frozenset((r["earlier"], r["later"])): r for r in pair["comparisons"]}

        def flags(x, y):
            return tuple(edges[frozenset((x, y))][g] for g in ("environment", "display", "hardware", "region"))

        identical += flags("an", "bn") == ("same",)*4
        clean = all(v["marker"] == "fresh" for v in pair["visits"].values())
        for q, a, b in (("ap", "an", "bn"), ("bp", "bn", "an")):
            own, rival = (edges[frozenset((q, ref))] for ref in (a, b))
            f, g = flags(q, a), flags(q, b)
            yes, other = f == ("same",)*4, g == ("same",)*4
            complete = "unpaired" not in f+g
            outcome = { (True, True): "tie", (True, False): "correct",
                        (False, True): "wrong", (False, False): "no_match"}[yes, other]
            queries.append(dict(pair=pair["pair"], side=q[0], clean=clean, own=yes, other=other,
                                both_earlier=own["later"] == rival["later"] == q,
                                outcome=outcome if complete else "incomplete",
                                same_flags=complete and f == g, address_changed=own["address"] == "diff",
                                leak=own["address"] == "same" and rival["address"] == "diff"))
    full = dict(_summary(queries), pairs=source["scheduled"], identical=identical)
    discrepancies = {k: dict(released=v, recalculated=full[k]) for k, v in released.items()
                     if k != "start" and v != full[k]}
    chronological = [r for r in queries if r["both_earlier"]]
    return dict(full=full, chronological=_summary(chronological),
                clean_chronological=_summary([r for r in chronological if r["clean"]]),
                discrepancies=discrepancies, queries=queries)


def replay(root=STUDIES):
    return dict(source="historical", live="not_run", new_measurements=0, **limits(),
                android=_android(root), safari={p["start"]: _safari(root, p) for p in _pairs()})
