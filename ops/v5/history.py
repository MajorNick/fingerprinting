"""Recount the fixed public artifacts. Export only categorical aggregate cells."""
from collections import Counter
import csv
from functools import lru_cache
import hashlib
import math
import io

from ops import require, v4
from ops.roster import ROOT
from study.manifest import PLATFORMS
from study.qualification import upper_error
from .protocol import CASES
from .rehearsal import rehearse

_SERIES = [
    ("V1", "planned", "cloud-pilot"),
    ("V2", "planned", "v2-mobile"),
    ("V3", "planned", "v3-safari"),
    ("V3", "additional", "v3-safari/exploratory"),
    ("V4", "planned", "v4-safari"),
    ("V4", "additional", "v4-safari"),
]
_INPUTS = ["docs/research/study-grid.csv", "docs/research/collision-counts.csv"] + [
    f"docs/study/{folder}/{f}.csv" for version, _, folder in _SERIES[:-1]
    for f in (("visits",) if version == "V4" else ("schedule", "sessions", "visits"))]
_PIN = "c9e74ebad72b0532c506924dd6c20b9328584c9dd3f7e7a3646f75a2f8fb55c4"
_SIZES = [100, 1000, 10000, 100000]
_GAPS = ["5-30 min", "24h +/-4h", "7d +/-1d", "30d +/-3d"]


def _source(name):
    return (ROOT/name).read_bytes()


def _tables():
    raw = {name: _source(name) for name in _INPUTS}
    require(hashlib.sha256(b"".join(raw.values())).hexdigest() == _PIN)
    return {k: list(csv.DictReader(io.StringIO(v.decode("utf8")))) for k, v in raw.items()}


def _field(grid):
    keys = [(int(r["enrolled"]), r["checkpoint"], r["case"]) for r in grid]
    require(len(keys) == 80 and set(keys) == {
        (n, gap, case) for n in _SIZES for gap in _GAPS for case in CASES})
    for r in grid:
        require(r["status"] == "unmeasured")
        require(not any(r[k] for k in ("planned", "attempted", "eligible", "unresolved",
                                       "correct_links", "wrong_links", "unknown", "estimate",
                                       "one_sided_bound")))
    return dict(galleries=list(_SIZES), gaps=list(_GAPS), measured=0, total=len(grid), wrong_limit=None)


def _bookings(tables, version, group, folder):
    prefix = f"docs/study/{folder}/"
    visits = [r for r in tables[prefix+"visits.csv"] if r.get("set", group) == group]
    if version == "V4":
        starts = {r["case"]: {"start": r["mode"]} for r in visits if r["step"] == "start"}
        sessions = {r["case"]: dict(os="iOS "+r["ios"], browser="Safari") for r in visits}
    else:
        starts = {r["case"]: r for r in tables[prefix+"schedule.csv"]}
        sessions = {r["case"]: r for r in tables[prefix+"sessions.csv"]}
    require(starts.keys() == sessions.keys() == {v["case"] for v in visits})
    expected = [(k, step) for k, r in starts.items()
                for step in (("start",) if r["start"] == "standalone" else ("start", "r1", "r2"))]
    require(sorted(expected) == sorted((v["case"], v["step"]) for v in visits))
    categories = {}
    accepted = 0
    for v in visits:
        observed = v.get("accepted", "yes") == "yes" and v.get("outcome", "accepted") == "accepted"
        accepted += observed
        if v["step"] == "start":
            continue
        assignment = starts[v["case"]]
        s = sessions[v["case"]]
        os, browser = s["os"], s["browser"]
        family = browser.split()[0]
        platform = "Desktop Firefox" if family == "Firefox" else f"{os.split()[0]} {family}"
        require(platform in PLATFORMS)
        plan = assignment.get("planned_"+v["step"], "unspecified")
        actual = {"same": "same", "diff": "changed", "": "missing"}[v["address"]]
        require(observed == (actual != "missing"))
        key = (platform, os, browser, assignment["start"], v["step"], plan, actual)
        cell = categories.setdefault(key, Counter())
        cell["planned"] += 1
        if observed:
            require(300 <= int(v["elapsed_s"]) <= 1800)
            flags = [v[g+("_pair" if version in ("V1", "V2") else "")]
                     for g in ("environment", "display", "hardware", "region", "drawing")]
            cell["observed"] += 1
            cell["complete"] += all(x in ("same", "diff") for x in flags[:4])
            cell["equal"] += flags[:4] == ["same"]*4
            cell["five"] += flags == ["same"]*5

    cells = []
    matrix = {}
    for key, counts in sorted(categories.items()):
        cell = dict(zip(("platform", "os", "browser", "start", "order", "plan", "edge"), key))
        cell.update({k: counts[k] for k in ("planned", "observed", "complete", "equal", "five")})
        if version == "V4":
            cell["five"] = None
        cells.append(cell)
        matrix.setdefault(cell["plan"], Counter())[cell["edge"]] += cell["planned"]
    totals = dict(version=version, set=group, planned=len(visits), accepted=accepted,
                  standalone=sum(r["start"] == "standalone" for r in starts.values()),
                  cells=cells, matrix={k: dict(v) for k, v in matrix.items()})
    for order, label in (("r1", "first"), ("r2", "second")):
        part = [c for c in cells if c["order"] == order]
        totals[label] = sum(c["observed"] for c in part)
        totals[label+"_equal"] = sum(c["equal"] for c in part)
        totals[label+"_five"] = None if version == "V4" else sum(c["five"] for c in part)
    return totals


def _pairs():
    # Released two-reference marginals in the V5 evidence review. The separate
    # local working logs are not a build dependency or a field source.
    return [dict(start=mode, n=n, repeat=correct+tie, correct=correct, wrong=0, tie=tie,
                 unknown=tie+miss, no_match=miss, pairs=n//2, identical=identical,
                 other_alone=tie, address_changed=0)
            for mode, n, correct, tie, miss, identical in (
                ("normal", 16, 5, 3, 8, 3), ("private", 6, 2, 4, 0, 2))]


def _external(rows):
    results = []
    for row in rows:
        pop = row["population"]
        require(pop in ("All", "Android", "WINNT", "Darwin", "Linux"))
        n, blocks, starts, distinct, single, held, unique_hit, any_hit = (
            int(row[k]) for k in ("gallery_size", "blocks", "enrollments", "distinct_in_galleries",
                                  "singleton_enrollments", "heldout_rows", "heldout_hit_singleton",
                                  "heldout_hit_any"))
        require(n in _SIZES and blocks > 0 and starts == held == n*blocks)
        require(0 <= single <= distinct <= starts and 0 <= unique_hit <= any_hit <= held)
        for value, key in zip((distinct, single, unique_hit, any_hit),
                              ("distinct", "singleton", "heldout_hit_singleton", "heldout_hit_any")):
            require(abs(100*value/starts-float(row[key+"_pct"])) <= 0.0000051)
        results.append(dict(population=pop, gallery=n, blocks=blocks, enrolled=starts,
                            distinct=distinct, singleton=single, heldout=held,
                            hit_single=unique_hit, hit_any=any_hit))
    require(len({(r["population"], r["gallery"]) for r in results}) == len(results) == 18)
    return results


@lru_cache(maxsize=7)
def _perfect(family):
    # Strict inequalities. Verify both neighboring integers independently.
    def need(rate):
        n = math.floor(math.log(.05/family)/math.log1p(-rate))+1
        require(upper_error(n, 0, family) < rate <= upper_error(n-1, 0, family))
        return n

    low, high = 0, 500
    while high-low > 1:
        mid = (low+high)//2
        if upper_error(500, 500-mid, family) < .10:
            high = mid
        else:
            low = mid
    return need(.1), need(.001), high


def evidence() -> dict:
    tables = _tables()
    control = {k: {metric: cell[metric] for metric in ("correct", "wrong", "unknown", "false_links")}
               for k, cell in v4.example()["cases"].items()}
    return dict(field=_field(tables[_INPUTS[0]]), external=_external(tables[_INPUTS[1]]),
                supervised=[_bookings(tables, *series) for series in _SERIES], pairs=_pairs(),
                control=control,
                synthetic={s: rehearse(s) for s in ("challenge", "pilot")},
                planning={str(f): dict(zip(("returns", "unseen", "out_of_500"), _perfect(f)))
                          for f in (1, 5, 9, 20, 25, 80, 400)})
