"""Offline Safari comparison counts for supervised, consenting visits."""

from collections import Counter, defaultdict
import json
import sys

from . import cloud_review, mobile_rollout
from .cloud_review import PAIRS, RELATIONS, check


def _earlier():
    plan, visits, sessions = cloud_review.read_records()
    check(plan.keys() == sessions.keys() and
          all(len(visits[key]) == int(case["visits"]) for key, case in plan.items()),
          "earlier cohort", "complete visits and session closures required")
    for key, sequence in visits.items():
        session = sessions[key]
        for row in sequence[1:]:
            yield dict(os=session["os"], browser=session["browser"], start=sequence[0]["mode"],
                       start_marker=sequence[0]["marker"], step=row["step"], address=row["address"],
                       pair=[row[field] for field in PAIRS])


def _counts(rows):
    pairs = [row["pair"] for row in rows]
    return dict(n=len(pairs),
                five=sum(all(flag == "same" for flag in pair) for pair in pairs),
                four=sum(all(flag == "same" for flag in pair[:4]) for pair in pairs),
                three=sum(all(pair[i] == "same" for i in (0, 2, 3)) for pair in pairs),
                incomplete=sum("unpaired" in pair for pair in pairs),
                display_diff=sum(pair[1] == "diff" for pair in pairs),
                drawing_diff=sum(pair[4] == "diff" for pair in pairs))


def report():
    """Return agreement with each booking's original start, never between bookings."""
    cells = defaultdict(list)
    for cohort, visits in (("earlier", _earlier()), ("v2", mobile_rollout.report()["returns"])):
        for visit in visits:
            if visit["browser"].partition(" ")[0] == "Safari":
                platform = visit["os"].partition(" ")[0]
                cells[cohort, platform, visit["start"], visit["step"]].append(visit)

    rows = []
    for (cohort, platform, start, step), visits in sorted(cells.items()):
        for fresh_only in (False, True):
            selected = [v for v in visits if not fresh_only or v["start_marker"] == "fresh"]
            address = {key: _counts([v for v in selected if v["address"] == key]) for key in RELATIONS}
            rows.append(dict(cohort=cohort, platform=platform, start=start, step=step,
                             fresh_only=fresh_only, **_counts(selected), address=address))
    return {"rows": rows}


ORDERS = {"same-first": ("same", "diff"), "changed-first": ("diff", "same")}
PROOF = ("yes", "no", "unverified")
START_FIELDS = {"anchor", "platform", "start", "order", "native", "prior_closed", "marker", "attempts"}
RETURN_FIELDS = {"step", "status", "elapsed_s", "native", "prior_closed", "marker", "restart",
                 "continuity", "intervention", "edge", "net"}


def _fields(record, expected):
    check(type(record) is dict and record.keys() == expected, "input", "missing or unexpected fields")


def _context(visit, *, normal=False):
    check(visit["native"] in PROOF and visit["prior_closed"] in (("na",) if normal else PROOF)
          and visit["marker"] in ("fresh", "present", "unverified"),
          "visit", "invalid mode, closure or marker")


def _validate_sequence(anchor):
    _fields(anchor, START_FIELDS)
    check(type(anchor["anchor"]) is int and anchor["anchor"] > 0, "anchor", "expected positive integer")
    check(anchor["platform"] in ("iOS", "macOS") and anchor["start"] in ("normal", "private")
          and anchor["order"] in tuple(ORDERS), "anchor", "invalid assignment")
    _context(anchor, normal=anchor["start"] == "normal")
    attempts = anchor["attempts"]
    check(type(attempts) is list and len(attempts) == 2, "attempts", "require both scheduled returns")
    prior = None
    for step, visit in zip(("r1", "r2"), attempts, strict=True):
        _fields(visit, RETURN_FIELDS)
        check(visit["step"] == step and visit["status"] in ("completed", "failed"),
              "return", "invalid attempt order or status")
        _context(visit)
        check(type(visit["restart"]) is bool and visit["continuity"] in ("verified", "unverified"),
              "return", "invalid restart or continuity")
        check(visit["intervention"] in ("original", "switched", "unverified")
              and visit["edge"] in RELATIONS and visit["net"] in RELATIONS,
              "return", "invalid network evidence")
        seconds = visit["elapsed_s"]
        check(seconds is None or (type(seconds) is int and seconds >= 0 and
                                  (prior is None or seconds > prior)),
              "return", "invalid elapsed seconds or reversed order")
        prior = seconds


def _outcome(anchor, visit, planned, continuous):
    if visit["status"] == "failed":
        return "failed"
    if not continuous:
        return "unverified"
    for context in (anchor, visit):
        if context["marker"] == "present" or "no" in (context["native"], context["prior_closed"]):
            return "deviation"
    seconds = visit["elapsed_s"]
    intervention = "original" if planned == "same" else "switched"
    if (seconds is not None and not 300 <= seconds <= 1800
            or visit["intervention"] not in (intervention, "unverified")
            or visit["edge"] not in (planned, "unverified")):
        return "deviation"
    if (seconds is None or "unverified" in (visit["edge"], visit["intervention"])
            or any("unverified" in (item["marker"], item["native"], item["prior_closed"])
                   for item in (anchor, visit))):
        return "unverified"
    return "verified"


def adjudicate(data):
    """Count assigned attempts and actual edge relations independently, without scoring."""
    _fields(data, {"anchors"})
    anchors = data["anchors"]
    check(type(anchors) is list and anchors, "anchors", "require one or more sequences")
    seen, cells = set(), {}
    for anchor in anchors:
        _validate_sequence(anchor)
        check(anchor["anchor"] not in seen, "anchor", "repeated sequence")
        seen.add(anchor["anchor"])
        continuous = True
        for planned, visit in zip(ORDERS[anchor["order"]], anchor["attempts"], strict=True):
            # Once the original physical unit/profile is uncertain, a subsequent visit cannot repair it.
            continuous = continuous and visit["continuity"] == "verified"
            key = (anchor["platform"], anchor["start"], visit["step"], planned)
            if key not in cells:
                cells[key] = dict(platform=key[0], start=key[1], step=key[2], planned=planned,
                                  n=0, verified=0, deviation=0, unverified=0, failed=0, restarts=0,
                                  address=dict.fromkeys(RELATIONS, 0))
            row = cells[key]
            row["n"] += 1
            row["restarts"] += visit["restart"]
            row["address"][visit["edge"]] += 1
            row[_outcome(anchor, visit, planned, continuous)] += 1
    return {"anchors": len(anchors), "rows": [cells[key] for key in sorted(cells)]}


def _summary(result):
    """Pool both orders by assigned condition, retaining every scheduled attempt."""
    cells = defaultdict(Counter)
    for row in result["rows"]:
        cell = cells[row["platform"], row["start"], row["planned"]]
        for field in ("n", "verified", "unverified", "deviation", "failed"):
            cell[field] += row[field]
        cell["observed"] += row["address"]["diff"]

    columns = "{:<8} {:<4} {:>18} {:>10} {:>10} {:>6} {:>16}"
    lines = [
        "Safari network coverage by planned condition",
        "N = normal start, P = private start. S = same address, C = changed address.",
        "",
        columns.format("Platform", "Case", "Verified/scheduled", "Unverified", "Deviations",
                       "Failed", "Observed changes"),
    ]
    conditions = (("N-S", "normal", "same"), ("N-C", "normal", "diff"),
                  ("P-S", "private", "same"), ("P-C", "private", "diff"))
    for platform in ("iOS", "macOS"):
        for case, start, planned in conditions:
            cell = cells[platform, start, planned]
            coverage = f"{cell['verified']}/{cell['n']}" if cell["n"] else "unmeasured"
            counts = (cell[k] if cell["n"] else "-" for k in ("unverified", "deviation", "failed", "observed"))
            lines.append(columns.format(platform, case, coverage, *counts))
    lines.append("Observed changes count address differences across all outcomes.")
    return "\n".join(lines)


def _unique_object(items):
    obj = dict(items)
    check(len(obj) == len(items), "input", "duplicate field")
    return obj


def main():
    args = sys.argv[1:]
    if args in (["--help"], ["-h"]):
        print("python3 -m ops.safari [--adjudicate [--summary]]\n"
              "Print historical counts, or review supervised comparisons from JSON on stdin.\n"
              "Add --summary to show network coverage by platform and planned condition.\n"
              "See docs/study/v3-network.md for the schema.")
        return 0
    supervised = args in (["--adjudicate"], ["--adjudicate", "--summary"])
    try:
        if supervised:
            result = adjudicate(json.load(sys.stdin, object_pairs_hook=_unique_object))
        elif not args:
            result = report()
        else:
            raise ValueError
    except (OSError, ValueError, RecursionError) as error:
        # Supervised checks use fixed field descriptions. Historical validators
        # can mention a booking, so keep all historical errors out of the CLI.
        detail = "Invalid Safari review input"
        if supervised and isinstance(error, cloud_review.InvalidLog):
            detail = str(error)
        print(f"{detail}. See docs/study/v3-network.md.", file=sys.stderr)
        return 2
    print(_summary(result) if "--summary" in args else json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
