"""Offline, aggregate-only coordinator for the supervised Safari challenge."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import secrets
import sqlite3
import sys

from . import require
from .commands import Parser
from .records import unique_fields

FORMAT = "fieldbook-v4"
MAX_BYTES = 128 * 1024
ISSUES = frozenset({
    "before_pool", "outside_window", "out_of_order", "order_unverified",
    "missing_anchor", "continuity_unverified", "timing_unverified",
    "marker_present", "marker_unverified", "operator_deviation", "operator_unverified",
    "connection_mismatch", "connection_unverified", "edge_mismatch", "edge_unverified",
    *(f"{check}_{state}" for check in ("matched", "consent", "native", "closed", "newness")
      for state in ("failed", "unverified")),
})


def template():
    from .v4_protocol import template as blank
    data = blank()
    return dict(format=FORMAT, **data, bindings={r["visit"]: None for r in data["visits"]})


def _schedule():
    from .v4_protocol import schedule
    plan = schedule()
    writer = csv.DictWriter(sys.stdout, fieldnames=list(plan[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(plan)


def _operator(data, database, preflight):
    """Check the private join before opening the scoped, read-only study copy."""
    from . import v4_lab
    from .v4_protocol import schedule
    require(type(data) is dict and data.keys() == {"format", "inventory", "visits", "bindings"})
    require(data["format"] == FORMAT and type(data["bindings"]) is dict)
    require(type(data["visits"]) is list and len(data["visits"]) == 28)
    plan = {r["visit"]: r for r in schedule()}
    require(data["bindings"].keys() == plan.keys())
    raw = {r["visit"]: dict(r) for r in data["visits"] if type(r) is dict}
    require(raw.keys() == plan.keys())
    placeholders = {r["visit"]: r for r in template()["visits"]}
    selected = {}
    withdrawn = {plan[k]["slot"] for k, row in raw.items() if row["outcome"] == "withdrawn"}
    for key, row in raw.items():
        require(row.keys() == placeholders[key].keys())
        if preflight and plan[key]["case"] != "anchor":
            # Only the eight anchors enter preflight. Never drop an existing query.
            require(row == placeholders[key])
            row["outcome"] = "no_show"
        elif plan[key]["slot"] in withdrawn:
            require(row["outcome"] == "withdrawn")
        digest = data["bindings"][key]
        if row["outcome"] == "observed":
            require(row["consent"] is True)
            require(all(row[name] is None for name in ("second", "marker", "edge")))
            selected[key] = digest
        else:
            require(digest is None)
    measurements = v4_lab.read(database, selected) if selected else {}
    require(measurements.keys() == selected.keys())
    evidence = {}
    for key, measurement in measurements.items():
        row = raw[key]
        for name in ("second", "marker", "edge"):
            row[name] = measurement[name]
        groups = measurement["groups"]
        if all(value is None for value in groups):
            row["outcome"] = "collection_failed"
        else:
            evidence[key] = groups
    return dict(inventory=data["inventory"], visits=list(raw.values())), evidence


def _example():
    """Made-up groups. Identical pairs within a trio and across the pool."""
    from .v4_protocol import example
    panel = example()
    classes = {
        "T1A": 1, "T1B": 1, "T1C": 1,
        "T2A": 2, "T2B": 3, "T2C": 2,
        "T3A": 4, "T3B": 5, "T3C": 7,
        "T4A": 5, "T4B": 6, "T4C": 8,
    }
    readings = {r["visit"]: [1, classes[r["visit"][:3]], 1, 1] for r in panel["visits"]}
    readings["T2A-2"][1] = 3       # wrong return
    readings["T3A-2"][1] = 9       # no candidate
    readings["T4B-2"][1] = None    # unavailable display
    return panel, readings


def _observations(rows, evidence):
    # The scorer only needs equality within one group and one wave. Give it a
    # new random representation per class, without any meaningful ordinals.
    classes, observations = {}, {}
    for row in rows:
        if row["status"] != "valid":
            continue
        key = row["visit"]
        values = evidence[key]
        require(len(values) == 4)
        groups = []
        for pos, value in enumerate(values):
            if value is None:
                groups.append({"status": "absent"})
                continue
            require(type(value) is int and 1 <= value <= 28)
            token = classes.setdefault((pos, value), secrets.token_hex(32))
            groups.append(dict(status="available", token=token))
        observations[key] = dict(version=1, groups=groups + [{"status": "skipped"}])
    return observations


def _report(panel, evidence, source, preflight):
    from .v4_protocol import adjudicate
    from study import v4
    rows = adjudicate(panel)
    if preflight:
        rows = [r for r in rows if r["case"] == "anchor"]
    observations = _observations(rows, evidence)
    if preflight:
        enrolled = v4.enrollment(rows, observations)
        result = dict(pool_complete=enrolled["all"]["verified"] == 8,
                      enrollment=enrolled, cases=None)
    else:
        result = v4.audit(rows, observations)
    coverage, issues = {}, {}
    for row in rows:
        counts = coverage.setdefault(row["case"], Counter())
        counts[row["status"]] += 1
        if row["reason"]:
            require(row["reason"] in ISSUES)
            issues.setdefault(row["case"], Counter())[row["reason"]] += 1
    return dict(source=source, verdict="unqualified", **result, coverage=coverage, issues=issues)


def example():
    return _report(*_example(), "synthetic", False)


def summary(data):
    lines = ["Fieldbook V4 · Safari challenge",
             "Synthetic rehearsal" if data["source"] == "synthetic" else "Operator review",
             "Exploratory only · Recognition off", "",
             "Enrollment    Verified   Unique   Ambiguous   Incomplete    Ceiling"]
    for name in ("all", "normal", "private"):
        row = data["enrollment"][name]
        ceiling = "unmeasured" if row["ceiling"] is None else f"{row['ceiling']:.1%}"
        lines.append(f"{name:<12} {row['verified']:>5}/{row['planned']} {row['unique']:>8} "
                     f"{row['ambiguous']:>11} {row['incomplete']:>12} {ceiling:>10}")
    if not data["pool_complete"]:
        lines.append("\nIncomplete enrollment. No decisions were scored.")
    if data["cases"] is None:
        lines.append("\nEnrollment check only. Return and unseen visits remain unmeasured.")
    else:
        lines.extend(["", "Case   Valid   Correct   Wrong   Unknown   Unseen links"])
        for key, row in data["cases"].items():
            counts = f"{key:<5} {row['valid']:>3}/{row['planned']}"
            if not data["pool_complete"] or not row["valid"]:
                lines.append(counts + "   unmeasured")
                continue
            unseen = key == "U"
            lines.append(f"{counts} "
                         f"{'-' if unseen else row['correct']:>9} "
                         f"{'-' if unseen else row['wrong']:>7} {row['unknown']:>9} "
                         f"{row['false_links'] if unseen else '-':>14}")
        lines.append("N/P = normal/private start. S/C = same/changed address. U = unseen.")
    lines.append("\nVisit coverage")
    for key, counts in data["coverage"].items():
        totals = ", ".join(f"{k.replace('_', ' ')} {n}" for k, n in sorted(counts.items()))
        lines.append(f"{key} · {totals}")
    if data["issues"]:
        lines.append("\nProtocol findings")
        for key, reasons in data["issues"].items():
            for reason, n in reasons.items():
                lines.append(f"{key} · {reason.replace('_', ' ')} · {n}")
    return "\n".join(lines)


def _read_input():
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--schedule", action="store_true", help="blank CSV visit order")
    action.add_argument("--template", action="store_true", help="empty coordinator JSON")
    action.add_argument("--preflight", action="store_true", help="eight anchors only, JSON on stdin")
    action.add_argument("--audit", action="store_true", help="complete challenge, JSON on stdin")
    parser.add_argument("--database", type=Path, help="absolute path to a restricted local V3 intake copy")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--summary", action="store_true", help="print a short summary")
    view.add_argument("--html", action="store_true", help="write a standalone aggregate report to stdout")
    try:
        args = parser.parse_args(argv)
        operator = args.preflight or args.audit
        require(operator == (args.database is not None))
        if args.schedule or args.template:
            require(not args.html and not args.summary)
            if args.schedule:
                _schedule()
            else:
                print(json.dumps(template(), indent=2))
            return 0
        if operator:
            panel, evidence = _operator(_read_input(), args.database, args.preflight)
            report = _report(panel, evidence, "operator", args.preflight)
        else:
            report = example()
        if args.html:
            from .v4_report import html
            sys.stdout.write(html(report))
        elif args.summary:
            print(summary(report))
        else:
            print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (ValueError, KeyError, TypeError, OSError, OverflowError, RecursionError, sqlite3.Error):
        print("V4 review refused. Check the template, visit scope and restricted intake copy.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
