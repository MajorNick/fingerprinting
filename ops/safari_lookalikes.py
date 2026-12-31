"""Review pairwise agreement flags from the controlled Safari device lab."""

from collections import Counter
import csv
import json
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import re
import sys

from .cloud_review import GROUPS, RELATIONS, VERSION, check

FOLDER = Path("docs/study/safari-lookalikes")
SCHEDULE = "fe3a05db899540067d9d10e8863f88add09715c5c2bfaf26c0355533e8a5cb08"
PRIVATE_SCHEDULE = "e774fd3968d5f0eefce47bb98f9490ba1a4beb52c09eea5bff34dbb1e495501d"
HEADERS = {
    "schedule": "pair listed_ios first_model second_model".split(),
    "visits": "pair visit reported_ios marker drawing session_ended tickets_cleared".split(),
    "comparisons": ["pair", "earlier", "later", "elapsed_s", "later_marker", "address", "operator", *GROUPS],
}
VISITS = ("an", "ap", "bn", "bp")
POLICIES = {"five": GROUPS, "four": GROUPS[:-1], "three": ("environment", "hardware", "region")}


def differences(own, other, groups):
    """Which comparisons change when we switch candidates for the same query?"""
    if any(row[g] not in ("same", "diff") for row in (own, other) for g in groups):
        return None
    return [g for g in groups if own[g] != other[g]]


def compare(own, other, groups):
    """Describe a two-phone comparison without choosing between tied phones."""
    if differences(own, other, groups) is None:
        return "incomplete"
    same_phone = all(own[g] == "same" for g in groups)
    other_phone = all(other[g] == "same" for g in groups)
    if same_phone:
        return "both" if other_phone else "own"
    return "other" if other_phone else "neither"


def rows(folder, table):
    with (folder / (table + ".csv")).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        check(reader.fieldnames == HEADERS[table], table, "unexpected columns")
        for row in reader:
            check(None not in row and None not in row.values(), table, "incorrect row width")
            yield row


def validate_group(edges, group, pair):
    # If two visits equal a third, they cannot disagree with each other.
    for a, b, c in combinations(VISITS, 3):
        flags = [edges[u, v][group] for u, v in ((a, b), (b, c), (a, c))]
        check(not (flags.count("same") == 2 and "diff" in flags), pair, "contradictory comparisons")


def review(plan, visits, edges):
    pair = plan["pair"]
    check(set(visits) == set(VISITS) and set(edges) == set(combinations(VISITS, 2)), pair, "incomplete pair")
    for key, visit in visits.items():
        version = visit["reported_ios"]
        check(re.fullmatch(VERSION, version) and version.split(".")[0] == plan["listed_ios"]
              and visits[key[0] + "n"]["reported_ios"] == version, pair, "inconsistent iOS")
        check(visit["marker"] in ("fresh", "present", "unverified")
              and visit["drawing"] in ("included", "skipped"), pair, "unexpected visit flags")
        check(visit["tickets_cleared"] == visit["session_ended"] == "yes", pair, "unconfirmed removal")
    for (a, b), row in edges.items():
        check(row["later_marker"] == visits[b]["marker"], pair, "inconsistent marker")
        check(row["address"] in RELATIONS and row["operator"] in RELATIONS, pair, "invalid network flag")
        check(all(row[g] in ("same", "diff", "unpaired") for g in GROUPS), pair, "invalid comparison")
        if any(visits[k]["drawing"] == "skipped" for k in (a, b)):
            check(row["drawing"] == "unpaired", pair, "skipped drawing used")
        check(re.fullmatch("[1-9][0-9]{0,4}", row["elapsed_s"]), pair, "invalid time")
    times = {"an": 0, **{k: int(edges["an", k]["elapsed_s"]) for k in VISITS[1:]}}
    check(all(times[b] - times[a] == int(row["elapsed_s"]) for (a, b), row in edges.items()),
          pair, "time mismatch")
    for group in (*GROUPS, "address", "operator"):
        validate_group(edges, group, pair)
    candidates = [(edges["an", "ap"], edges["ap", "bn"]), (edges["bn", "bp"], edges["an", "bp"])]

    def apply(function):
        return {policy: [function(own, other, groups) for own, other in candidates]
                for policy, groups in POLICIES.items()}

    return dict(**plan, visits=visits, comparisons=list(edges.values()), outcomes=apply(compare),
                different_flags=apply(differences),
                same_version=visits["an"]["reported_ios"] == visits["bn"]["reported_ios"],
                same_region=edges["an", "bn"]["region"] == "same")


def read(folder=FOLDER, *, private=False):
    # Keep the raw visit labels explicit in the CSV. Use common position keys
    # only inside each isolated report so that both analyses run identical checks.
    digest = PRIVATE_SCHEDULE if private else SCHEDULE
    check(sha256((folder / "schedule.csv").read_bytes()).hexdigest() == digest, "schedule", "plan changed")
    positions = dict(zip(("a1", "a2", "b1", "b2") if private else VISITS, VISITS, strict=True))
    plan = {r["pair"]: r for r in rows(folder, "schedule")}
    visits, edges = {}, {}
    for name, target, fields in [("visits", visits, ("visit",)), ("comparisons", edges, ("earlier", "later"))]:
        for row in rows(folder, name):
            pair = row["pair"]
            check(pair in plan, name, "unknown pair")
            for field in fields:
                check(row[field] in positions, name, "unexpected visit label")
                row[field] = positions[row[field]]
            key = row[fields[0]] if len(fields) == 1 else tuple(row[f] for f in fields)
            group = target.setdefault(pair, {})
            check(key not in group, pair, "duplicate row")
            group[key] = row
    check(visits.keys() == edges.keys(), "study", "mismatched pairs")
    return dict(scheduled=len(plan), pairs=[review(plan[p], visits[p], edges[p]) for p in plan if p in visits])


def summary(pairs):
    subsets = {"controls": {"anap", "bnbp"}, "other_alone": {"anbp", "apbn"},
               "start_pairs": {"anbn"}, "return_pairs": {"apbp"}}
    stats = {}
    for name, groups in POLICIES.items():
        outcomes = Counter(outcome for pair in pairs for outcome in pair["outcomes"][name])
        record = {"outcomes": {key: outcomes[key] for key in ("own", "both", "other", "neither", "incomplete")}}
        flags = [s for pair in pairs for s in pair["different_flags"][name] if s is not None]
        record["same_flags"] = [flags.count([]), len(flags)]
        record["separators"] = dict(Counter(" + ".join(s) for s in flags if s))
        for label, keys in subsets.items():
            available = [row for pair in pairs for row in pair["comparisons"]
                         if row["earlier"] + row["later"] in keys and all(row[g] != "unpaired" for g in groups)]
            record[label] = [sum(all(row[g] == "same" for g in groups) for row in available), len(available)]
        stats[name] = record
    return stats


def render(folder=FOLDER):
    data = read(folder)
    data["summary"] = summary(data["pairs"])
    private = folder / "private-starts"
    if (private / "visits.csv").exists() or (private / "comparisons.csv").exists():
        extra = read(private, private=True)
        data["private"] = {**extra, "summary": summary(extra["pairs"])}
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    return template.replace("{{DATA}}", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"))


if __name__ == "__main__" and sys.argv[1:] == ["--html"]:
    sys.stdout.write(render())
elif __name__ == "__main__":
    data = read(FOLDER / "private-starts", private=True) if sys.argv[1:] == ["--private"] else read()
    print(json.dumps({"scheduled": data["scheduled"], "complete": len(data["pairs"]),
                      "summary": summary(data["pairs"])}, indent=2))
