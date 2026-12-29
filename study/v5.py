"""Offline comparison on adjudicated positions. Only aggregate results are returned."""
from collections import Counter
from functools import lru_cache
import secrets
from types import MappingProxyType

from .exact import ExactIndex, exact_exhaustive
from .manifest import PLATFORMS
from .metrics import CASES
from .types import Decision, GROUP_NAMES, Group, Observation, Reference
from .v5_stats import assess

_ELIGIBLE = ("valid", "collection_failed")
_UNRESOLVED = ("unverified", "deviation")
_ABSENT = ("withdrawn", "expired", "no_show", "declined")
_EMPTY = Observation(1, (Group("absent"),)*4 + (Group("skipped"),))
_SYSTEMS = {"Android Chrome": ("Android",), "iOS Safari": ("iOS", "iOS 18", "iOS 26"),
            "Windows Chrome": ("Windows",), "macOS Safari": ("macOS",),
            "Desktop Firefox": ("Windows", "macOS")}


def _check(ok):
    if not ok:
        raise ValueError("Evidence does not reconcile")


def _key(row):
    obs = row["observation"]
    if row["status"] == "valid" and all(g.status == "available" for g in obs.groups[:4]):
        return obs.groups[:4]
    return None


def _ratio(a, b):
    return a / b if b else None


def enrollment(rows: list[dict]) -> dict:
    """Count duplicate members globally before splitting by enrollment arm."""
    anchors = [r for r in rows if r["case"] == "anchor"]
    _check(len(anchors) in (8, 40) and len({r["slot"] for r in anchors}) == len(anchors))
    known = [r for r in anchors if r["status"] in _ELIGIBLE]
    keys = {r["slot"]: _key(r) for r in known}
    bins = Counter(k for k in keys.values() if k is not None)
    ready = len(known) == len(anchors)

    def arm(name):
        subset = [r for r in anchors if name == "all" or r["start"] == name]
        assigned = [keys[r["slot"]] for r in subset if r["slot"] in keys]
        usable = [k for k in assigned if k is not None]
        single = sum(bins[k] == 1 for k in usable)
        return dict(planned=len(subset), verified=len(assigned), unique=single,
                    ambiguous=len(usable)-single, incomplete=len(subset)-len(usable),
                    ceiling=_ratio(single, len(subset)) if ready else None)

    result = {name: arm(name) for name in ("all", "normal", "private")}
    count = sum(bins.values())
    pairs = count * (count-1) // 2
    equal = sum(b*(b-1)//2 for b in bins.values())
    total = result["all"]
    total.update(readable=count, distinct=len(bins), pairs=pairs, equal_pairs=equal,
                 pair_rate=_ratio(equal, pairs), distinct_rate=_ratio(len(bins), count),
                 singleton_rate=_ratio(total["unique"], count),
                 duplicate_rate=_ratio(total["ambiguous"], count),
                 incomplete_rate=_ratio(total["incomplete"], total["planned"]))
    arms = (result["normal"], result["private"])
    _check(all(a["planned"]*2 == len(anchors) for a in arms))
    result["can_continue"] = ready and all(10*a["unique"] > 9*a["planned"] for a in arms)
    return result


def _seal(pool, queries):
    """The scorer receives four ephemeral comparison classes and opaque IDs."""
    decide = ExactIndex(pool, canvas=False)
    return MappingProxyType({h: decide(q) if q else Decision(None, "collection_failed")
                             for h, q in queries.items()})


def _blind(rows):
    aliases, classes = {}, {}
    refs, queries = [], {}
    order = list(rows)
    secrets.SystemRandom().shuffle(order)
    for row in order:
        if row["status"] not in _ELIGIBLE:
            continue
        handle = secrets.token_hex(16)
        aliases[row["visit"]] = handle
        masked = None
        if row["status"] == "valid":
            readings = []
            for i, g in enumerate(row["observation"].groups[:4]):
                if g.status == "available":
                    value = classes.setdefault((i, g.token), secrets.token_hex(32))
                    readings.append(Group("available", value))
                else:
                    readings.append(Group("absent"))
            masked = Observation(1, (*readings, Group("skipped")))
        if row["case"] == "anchor":
            refs.append(Reference(handle, masked or _EMPTY))
        else:
            queries[handle] = masked
    _check(len(aliases) == len(set(aliases.values())))
    pool = tuple(refs)
    requests = MappingProxyType(queries)
    sealed = _seal(pool, requests)
    _check(set(sealed) == set(requests))
    for h, q in requests.items():
        expected = exact_exhaustive(q, pool, False) if q else Decision(None, "collection_failed")
        _check(sealed[h] == expected)
    return aliases, sealed


def _cell(rows, key, anchors, bins, handles, decisions):
    subset = [r for r in rows if r["case"] == key]
    statuses = Counter(r["status"] for r in subset)
    reasons = Counter()
    counts = Counter()
    u = key == "U"
    for r in subset:
        if r["status"] not in _ELIGIBLE:
            continue
        decision = decisions[handles[r["visit"]]]
        signature = _key(r)
        counts["compared"] += signature is not None
        if not u:
            own = anchors[r["slot"]]
            own_key = _key(own)
            counts["unique_own"] += own_key is not None and bins[own_key] == 1
            counts["paired"] += own_key is not None and signature is not None
            counts["repeats"] += signature is not None and signature == own_key
        if decision.ref_id is None:
            reasons[decision.reason] += 1
        elif u:
            counts["false_links"] += 1
        else:
            counts["correct" if decision.ref_id == handles[own["visit"]] else "wrong"] += 1
    n = statuses["valid"] + statuses["collection_failed"]
    lost = statuses["unverified"] + statuses["deviation"]
    correct, wrong, false = (counts[k] for k in ("correct", "wrong", "false_links"))
    unknown = sum(reasons.values())
    missing = reasons["missing"] + reasons["collection_failed"]
    compared = counts["compared"]
    return dict(planned=len(subset), attempted=n+lost, eligible=n, scoreable=statuses["valid"],
                compared=compared, dispositions=dict(statuses), reasons=dict(reasons),
                correct=correct, wrong=wrong, unknown=unknown, false_links=false,
                explicit_rejections=unknown-missing if u else 0, unique_own=counts["unique_own"],
                repeats=counts["repeats"], paired=counts["paired"], ambiguous=reasons["tie"],
                possible_harm=wrong+false+lost+missing, unresolved=lost,
                correct_rate=None if u else _ratio(correct, n),
                harm_rate=_ratio(false+wrong, n), unknown_rate=_ratio(unknown, n),
                repeat_rate=None if u else _ratio(counts["repeats"], n),
                paired_repeat_rate=None if u else _ratio(counts["repeats"], counts["paired"]),
                accepted_wrong_rate=None if u else _ratio(wrong, correct+wrong),
                ambiguity_rate=_ratio(reasons["tie"], compared), tie_rate=_ratio(reasons["tie"], n),
                supported_rate=_ratio(false if u else correct, compared),
                adverse_harm_rate=_ratio(false+wrong+lost+missing, n+lost),
                adverse_correct_rate=None if u else _ratio(correct, n+lost),
                planned_coverage=_ratio(n, len(subset)))


def evaluate(rows: list[dict]) -> dict:
    """Reconcile before evaluating a full panel. This interface never confers provenance."""
    _check(len(rows) in (28, 140) and len({r["visit"] for r in rows}) == len(rows))
    anchors = {r["slot"]: r for r in rows if r["case"] == "anchor"}
    _check(len(anchors)*7 == len(rows)*2)
    gallery = enrollment(rows)
    _check(gallery["all"]["verified"] == len(anchors))
    bins = Counter(_key(r) for r in anchors.values())
    for r in rows:
        _check(r["platform"] in PLATFORMS and r["os"] in _SYSTEMS[r["platform"]])
        _check(r["status"] in (*_ELIGIBLE, *_UNRESOLVED, *_ABSENT))
        _check(r["case"] in ("anchor", *CASES))
        if r["status"] == "valid":
            obs = r["observation"]
            _check(type(obs) is Observation and obs.groups[4].status == "skipped"
                   and any(g.status == "available" for g in obs.groups[:4]))
        if r["case"] == "U":
            _check(r["slot"] not in anchors)
        elif r["case"] != "anchor":
            ref = anchors.get(r["slot"])
            _check(ref and r["case"].startswith(ref["start"][0].upper())
                   and (r["platform"], r["os"]) == (ref["platform"], ref["os"]))
    for case in CASES:
        positions = [r["slot"] for r in rows if r["case"] == case]
        _check(len(positions) == len(set(positions)) == len(anchors)//2)
    handles, decisions = _blind(rows)

    def cells(subset):
        return {k: _cell(subset, k, anchors, bins, handles, decisions) for k in CASES}

    strata = {}
    for platform, os in sorted({(r["platform"], r["os"]) for r in rows}):
        strata.setdefault(platform, {})[os] = cells(
            [r for r in rows if (r["platform"], r["os"]) == (platform, os)])
    cases = cells(rows)
    result = dict(enrollment=gallery, cases=cases, strata=strata, **coverage(rows),
                  decision=assess(cases, gallery["all"]["readable"] == len(anchors)))
    validate(result)
    return result


def coverage(rows: list[dict]) -> dict:
    groups = {name: Counter() for name in GROUP_NAMES[:4]}
    network = {"same": Counter(), "changed": Counter()}
    transports = Counter()
    for r in rows:
        if r["status"] in _ABSENT:
            continue
        if r["observation"] is not None:
            for name, group in zip(groups, r["observation"].groups[:4], strict=True):
                groups[name][group.status] += 1
        if r["step"]:
            _check(r["edge"] in ("same", "diff", "unverified", None))
            _check(r["transport"] in ("wifi", "cellular", "hotspot", "unverified", None))
            network["same" if r["case"].endswith("S") else "changed"][r["edge"] or "unverified"] += 1
            transports[r["transport"] or "unverified"] += 1
    return dict(availability={k: dict(v) for k, v in groups.items()},
                network={k: dict(v) for k, v in network.items()}, transport=dict(transports),
                dispositions=dict(Counter(r["status"] for r in rows)),
                warnings=dict(Counter(r["reason"] for r in rows if r["reason"])))
# Only these labels may leave adjudication. Never forward operator text.
ISSUES = frozenset({
    "marker_present", "marker_unverified", "newness_unverified", "newness_failed",
    "continuity_unverified", "closure_failed", "closure_unverified", "mode_mismatch",
    "mode_unverified", "transport_mismatch", "transport_unverified", "edge_mismatch",
    "edge_unverified", "outside_window", "out_of_order", "order_unverified", "before_pool",
    "witnessed_failure", "all_unavailable", "operator_unverified", "operator_deviation",
    "timing_unverified", "missing_anchor", "matched_unverified", "interrupted",
})
_NUMBERS = ("planned", "attempted", "eligible", "scoreable", "compared", "correct", "wrong",
            "unknown", "false_links", "explicit_rejections", "unique_own", "repeats", "paired",
            "ambiguous", "possible_harm", "unresolved")


def _counts(values, allowed, maximum=140):
    _check(type(values) is dict and values.keys() <= set(allowed))
    _check(all(type(v) is int and 0 <= v <= maximum for v in values.values()))


def _validate_cell(cell, case):
    u = case == "U"
    _counts({k: cell[k] for k in _NUMBERS}, _NUMBERS, 20)
    statuses = cell["dispositions"]
    reasons = cell["reasons"]
    _counts(statuses, (*_ELIGIBLE, *_UNRESOLVED, *_ABSENT))
    _counts(reasons, ("missing", "no_match", "collection_failed", "tie"))
    n = cell["eligible"]
    failed = statuses.get("collection_failed", 0)
    missing = reasons.get("missing", 0) + failed
    lost = cell["unresolved"]
    good, wrong, false = cell["correct"], cell["wrong"], cell["false_links"]
    _check(sum(statuses.values()) == cell["planned"])
    _check(cell["scoreable"] == statuses.get("valid", 0) == n-failed)
    _check(lost == sum(statuses.get(k, 0) for k in _UNRESOLVED))
    _check(cell["attempted"] == n + lost)
    _check(cell["compared"] == n-missing)
    _check(reasons.get("collection_failed", 0) == failed)
    _check(cell["ambiguous"] == reasons.get("tie", 0))
    _check(cell["unknown"] == sum(reasons.values()) == n - good - wrong - false)
    _check(cell["possible_harm"] == wrong+false+lost+missing)
    _check(cell["explicit_rejections"] == (cell["unknown"]-missing if u else 0))
    _check(good <= cell["unique_own"] <= n)
    _check(good <= cell["repeats"] <= cell["paired"] <= cell["compared"])
    _check(cell["repeats"] <= good + cell["ambiguous"])
    _check((good == wrong == cell["paired"] == cell["unique_own"] == 0) if u else false == 0)
    rates = dict(correct_rate=None if u else _ratio(good, n), harm_rate=_ratio(false+wrong, n),
                 unknown_rate=_ratio(cell["unknown"], n),
                 repeat_rate=None if u else _ratio(cell["repeats"], n),
                 paired_repeat_rate=None if u else _ratio(cell["repeats"], cell["paired"]),
                 accepted_wrong_rate=None if u else _ratio(wrong, good+wrong),
                 ambiguity_rate=_ratio(cell["ambiguous"], cell["compared"]),
                 tie_rate=_ratio(cell["ambiguous"], n),
                 supported_rate=_ratio(false if u else good, cell["compared"]),
                 adverse_harm_rate=_ratio(cell["possible_harm"], n+lost),
                 adverse_correct_rate=None if u else _ratio(good, n+lost),
                 planned_coverage=_ratio(n, cell["planned"]))
    _check(cell.keys() == {*_NUMBERS, "dispositions", "reasons", *rates})
    _check(all(type(cell[k]) is type(v) and cell[k] == v for k, v in rates.items()))


@lru_cache(maxsize=4096)
def _partition_possible(members, classes, pairs):
    """Can these duplicate classes account for exactly this many equal pairs?"""
    if classes == 0:
        return members == pairs == 0
    if classes < 0 or members < 2*classes or not members <= 2*pairs <= members*(members-1):
        return False
    # At least one class is no larger than the average. Remove that class
    # and check the smaller partition. At most 40 starts are supported.
    return any(_partition_possible(members-b, classes-1, pairs-b*(b-1)//2)
               for b in range(2, members//classes+1))


def validate(report: dict):
    """Reconcile the closed schema, group sums and mathematical ceilings."""
    try:
        _check(report.keys() == {"enrollment", "cases", "decision", "strata", "availability",
                                 "network", "transport", "dispositions", "warnings"})
        _counts(report["warnings"], ISSUES)
        _counts(report["dispositions"], (*_ELIGIBLE, *_UNRESOLVED, *_ABSENT))
        _counts(report["transport"], ("wifi", "cellular", "hotspot", "unverified"))
        _check(report["network"].keys() == {"same", "changed"})
        for c in report["network"].values():
            _counts(c, ("same", "diff", "unverified"))
        _check(report["availability"].keys() == set(GROUP_NAMES[:4]))
        for c in report["availability"].values():
            _counts(c, ("available", "absent", "unsupported", "unstable", "blocked", "timeout", "error"))
        _check(report["cases"].keys() == set(CASES))
        groups = []
        for p, systems in report["strata"].items():
            _check(p in _SYSTEMS and systems and systems.keys() <= set(_SYSTEMS[p]))
            for cells in systems.values():
                _check(cells.keys() == set(CASES))
                groups.append(cells)
        gallery = report["enrollment"]
        _check(gallery.keys() == {"all", "normal", "private", "can_continue"})
        total = gallery["all"]
        count = total["planned"]
        _check(count in (8, 40))
        base = {"planned", "verified", "unique", "ambiguous", "incomplete"}
        for name in ("normal", "private", "all"):
            a = gallery[name]
            _counts({k: a[k] for k in base}, base, count)
            _check(a["verified"] == a["planned"] == a["unique"] + a["ambiguous"] + a["incomplete"])
            _check(type(a["ceiling"]) is float and a["ceiling"] == a["unique"] / a["planned"])
            if name != "all":
                _check(a.keys() == base | {"ceiling"} and a["planned"] == count//2)
        _check(all(total[k] == gallery["normal"][k] + gallery["private"][k] for k in base))
        n, d, b = total["readable"], total["distinct"], total["ambiguous"]
        pairs, eq = total["pairs"], total["equal_pairs"]
        _counts(dict(n=n, d=d, pairs=pairs, eq=eq), ("n", "d", "pairs", "eq"), 780)
        _check(n == count-total["incomplete"] and pairs == n*(n-1)//2)
        _check(total.keys() == base | {"readable", "distinct", "pairs", "equal_pairs", "pair_rate",
                                      "ceiling", "distinct_rate", "singleton_rate", "duplicate_rate",
                                      "incomplete_rate"})
        _check(_partition_possible(b, d-total["unique"], eq))
        rates = dict(pair_rate=_ratio(eq, pairs), distinct_rate=_ratio(d, n),
                     singleton_rate=_ratio(total["unique"], n), duplicate_rate=_ratio(b, n),
                     incomplete_rate=_ratio(count-n, count))
        _check(all(type(total[k]) is type(v) and total[k] == v for k, v in rates.items()))
        _check(gallery["can_continue"] is all(20*gallery[a]["unique"] > 9*count
                                              for a in ("normal", "private")))
        for case, cell in report["cases"].items():
            _validate_cell(cell, case)
            _check(cell["planned"] == count//2)
            if case != "U":
                arm = gallery["normal" if case.startswith("N") else "private"]
                _check(cell["unique_own"] <= arm["unique"])
            for cells in groups:
                _validate_cell(cells[case], case)
            _check(all(cell[f] == sum(g[case][f] for g in groups) for f in _NUMBERS))
            for field in ("reasons", "dispositions"):
                _check(cell[field] == sum((Counter(g[case][field]) for g in groups), Counter()))
        _reconcile_coverage(report, count)
        _check(report["decision"] == assess(report["cases"], n == count))
    except (TypeError, AttributeError, KeyError, ZeroDivisionError):
        raise ValueError("Invalid aggregate study") from None


def _reconcile_coverage(report, count):
    expected = ({"iOS Safari": {"iOS 18": 2, "iOS 26": 2}} if count == 8 else {
        "Android Chrome": {"Android": 4}, "iOS Safari": {"iOS": 4},
        "macOS Safari": {"macOS": 4}, "Windows Chrome": {"Windows": 4},
        "Desktop Firefox": {"macOS": 2, "Windows": 2},
    })
    strata = report["strata"]
    _check(expected.keys() == strata.keys())
    for p, systems in expected.items():
        _check(strata[p].keys() == systems.keys())
        for os, size in systems.items():
            _check(all(c["planned"] == size for c in strata[p][os].values()))
    cases = report["cases"]
    remaining = Counter(report["dispositions"])
    for cell in cases.values():
        remaining.subtract(cell["dispositions"])
    _check(all(v >= 0 and (not v or k in _ELIGIBLE) for k, v in remaining.items()))
    _check(remaining.total() == count)
    statuses = report["dispositions"]
    attempted = sum(statuses.get(k, 0) for k in (*_ELIGIBLE, *_UNRESOLVED))
    valid = statuses.get("valid", 0)
    unresolved = sum(statuses.get(k, 0) for k in _UNRESOLVED)
    readings = {sum(c.values()) for c in report["availability"].values()}
    _check(len(readings) == 1)
    measured = readings.pop()
    _check(valid <= measured <= attempted)
    readable = report["enrollment"]["all"]["readable"]
    _check(readable <= remaining["valid"])
    complete = readable + sum(c["compared"] for c in cases.values())
    partial = valid - complete
    # Every complete row supplies four readings. Partial valid rows each
    # supply one to three. Failed collections supply none. Unresolved rows
    # may contribute readings but cannot rescue a missing primary reading.
    capacity = min(measured, valid + unresolved)
    available = [c.get("available", 0) for c in report["availability"].values()]
    _check(partial >= 0 and all(complete <= n <= capacity for n in available))
    _check(4*complete+partial <= sum(available) <= 4*capacity-partial)
    _reconcile_warnings(report, statuses)
    for label, suffix, actual in (("same", "-S", "same"), ("changed", "-C", "diff")):
        cells = [c for k, c in cases.items() if k.endswith(suffix)]
        counts = report["network"][label]
        _check(sum(counts.values()) == sum(c["attempted"] for c in cells))
        _check(counts.get(actual, 0) >= sum(c["eligible"] for c in cells))
    transports = report["transport"]
    _check(sum(transports.values()) == sum(cases[k]["attempted"] for k in CASES[:-1]))
    required = Counter()
    for platform, systems in strata.items():
        second = "cellular" if platform in ("iOS Safari", "Android Chrome") else "hotspot"
        for cells in systems.values():
            for k in CASES[:-1]:
                required["wifi" if k.endswith("-S") else second] += cells[k]["eligible"]
    _check(all(transports.get(k, 0) >= n for k, n in required.items()))


def _reconcile_warnings(report, statuses):
    # Adjudication emits at most one primary reason per attempted position.
    attributed = Counter()
    for reason, count in report["warnings"].items():
        if reason in ("witnessed_failure", "all_unavailable"):
            status = "collection_failed"
        elif reason == "marker_unverified":
            status = "valid"
        elif reason.endswith("_unverified") or reason in ("missing_anchor", "interrupted"):
            status = "unverified"
        else:
            status = "deviation"
        attributed[status] += count
    _check(all(count <= statuses.get(k, 0) for k, count in attributed.items()))
