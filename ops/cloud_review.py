"""Read the de-identified BrowserStack compatibility logs from the project root."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys
from textwrap import fill

FOLDER = Path("docs/study/cloud-pilot")
STEPS = ("start", "r1", "r2")
FAMILIES = {
    ("iOS", "Safari"): "iOS Safari", ("Android", "Chrome"): "Android Chrome",
    ("Windows", "Chrome"): "Windows Chrome", ("macOS", "Safari"): "macOS Safari",
    ("Windows", "Firefox"): "Desktop Firefox", ("macOS", "Firefox"): "Desktop Firefox",
}
PLATFORMS = tuple(dict.fromkeys(FAMILIES.values()))
# Only catalog labels can appear in the report. Notes remain outside the displayed fields.
DEVICES = {
    "iOS": (r"(?:Apple )?iPhone (?:Air|SE(?: \(20[0-9]{2}\))?|X[RS]?|[0-9]{1,2}[ces]?)"
            r"(?: Pro(?: Max)?| Plus| Max| mini| Mini| Air)?"),
    "Android": (r"(?:(?:Google )?Pixel (?:Fold|[0-9]{1,2}a?(?: Pro(?: XL| Fold)?| XL)?)"
                r"|(?:Samsung )?Galaxy (?:(?:[ASMFJ]|Note )[0-9]{1,3}[es+]?|Z (?:Fold|Flip) ?[0-9])"
                r"(?: Ultra| FE| Plus| Edge)?)(?: 5G)?"),
    "Windows": "Desktop", "macOS": "Desktop",
}
VERSION = r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}"
MAC_NAME = r"Golden Gate|Tahoe|Sequoia|Sonoma|Ventura|Monterey|Big Sur|Catalina|Mojave|High Sierra"
MAC_RELEASE = rf"(?:{MAC_NAME})(?: {VERSION})?"
CHROME_BUILD = r"[0-9]{1,3}\.0\.[0-9]{4,5}\.[0-9]{1,4}"
GROUPS = ("environment", "display", "hardware", "region", "drawing")
PAIRS = tuple(g + "_pair" for g in GROUPS)
STATUSES = {"available", "absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error"}
RELATIONS = ("same", "diff", "unverified")
HEADERS = {
    "schedule": "case platform device os browser start planned_r1 planned_r2 visits".split(),
    "sessions": "case device os browser ended cleared note".split(),
    "visits": [*"case step mode native prior_closed elapsed_s marker address operator".split(),
               *GROUPS, *PAIRS],
}


class InvalidLog(ValueError):
    """Report the field or row, without echoing input values."""


def check(ok, where, reason):
    if not ok:
        raise InvalidLog(f"{where}: {reason}")


def rows(name, folder=None):
    filename = name + ".csv"
    try:
        with ((folder or FOLDER) / filename).open(encoding="utf8", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            check(reader.fieldnames == HEADERS[name], filename, "unexpected header")
            for row in reader:
                where = f"{filename}:{reader.line_num}"
                check(None not in row and None not in row.values(), where, "wrong column count")
                yield row, where
    except (OSError, csv.Error, UnicodeError):
        raise InvalidLog(f"{filename}: cannot read CSV") from None


def validate_catalog(row, where, planned=None):
    """Check public catalog labels and keep substitutions within the scheduled families."""
    target = row if planned is None else planned
    system, _, release = row["os"].partition(" ")
    browser, separator, version = row["browser"].partition(" ")
    check(FAMILIES.get((system, browser)) == target["platform"], where, "wrong platform or browser family")
    check(system == target["os"].partition(" ")[0], where, "wrong operating system family")
    check(re.fullmatch(DEVICES[system], row["device"]), where, "invalid device label")
    check(re.fullmatch(VERSION, release) or (system == "macOS" and re.fullmatch(MAC_RELEASE, release)),
          where, "invalid OS label")
    check((not separator and system in ("iOS", "Android")) or re.fullmatch(VERSION, version)
          or (browser == "Chrome" and re.fullmatch(CHROME_BUILD, version)), where, "invalid browser label")
    if planned is not None and any(row[k] != planned[k] for k in ("device", "os", "browser")):
        check(row["note"].strip(), where, "configuration change needs a note")


def schedule():
    plan = {}
    for row, where in rows("schedule"):
        case = row["case"]
        check(case not in plan, where, "duplicate case")
        validate_catalog(row, where)
        if row["start"] == "standalone":
            valid = row["visits"] == "1" and not (row["planned_r1"] or row["planned_r2"])
        else:
            valid = row["visits"] == "3" and {row["planned_r1"], row["planned_r2"]} == {"same", "changed"}
        check(valid, where, "inconsistent return plan")
        plan[case] = row
    check(plan.keys() == {f"B{i:02}" for i in range(1, 61)}, "schedule.csv", "expected B01–B60")
    for platform in PLATFORMS:
        counts = Counter((r["start"], r["planned_r1"]) for r in plan.values() if r["platform"] == platform)
        check(counts == {("normal", "same"): 2, ("normal", "changed"): 2, ("private", "same"): 2,
                         ("private", "changed"): 2, ("standalone", ""): 4},
              "schedule.csv", f"incorrect roles or return orders for {platform}")
    firefox = Counter((r["start"], r["os"].partition(" ")[0]) for r in plan.values()
                      if r["platform"] == "Desktop Firefox")
    check(len(firefox) == 6 and set(firefox.values()) == {2}, "schedule.csv", "incorrect Firefox OS split")
    return plan


def read_visits(plan, folder=None):
    cases = {case: [] for case in plan}
    for row, where in rows("visits", folder):
        case = row["case"]
        check(case in plan, where, "unscheduled case")
        prior = cases[case]
        check(len(prior) < int(plan[case]["visits"]) and row["step"] == STEPS[len(prior)],
              where, "unexpected or repeated step")
        mode = "normal" if not prior and plan[case]["start"] == "normal" else "private"
        check(row["mode"] == mode, where, "wrong mode")
        check(row["native"] in ("yes", "unverified"), where, "invalid native status")
        check(row["marker"] in ("fresh", "present", "unverified"), where, "invalid marker")
        check(all(row[g] in STATUSES for g in GROUPS), where, "invalid group status")
        check(all(row[g] != "skipped" for g in GROUPS[:-1]), where, "only drawing may be skipped")
        if not prior:
            check(row["prior_closed"] == "na" and
                  not any(row[k] for k in ("elapsed_s", "address", "operator", *PAIRS)),
                  where, "unexpected comparison on start")
        else:
            check(row["prior_closed"] in ("yes", "unverified"), where, "invalid closure status")
            check(row["address"] in RELATIONS and row["operator"] in RELATIONS, where, "invalid relation")
            check(row["address"] != "unverified" or row["operator"] == "unverified",
                  where, "operator comparison requires a verified address relation")
            seconds = row["elapsed_s"]
            check(seconds.isascii() and seconds.isdecimal() and len(seconds) <= 10 and
                  int(seconds) >= int(prior[-1]["elapsed_s"] or 0), where, "invalid or decreasing elapsed_s")
            for group in GROUPS:
                available = prior[0][group] == row[group] == "available"
                allowed = ("same", "diff") if available else ("unpaired",)
                check(row[group + "_pair"] in allowed, where, f"inconsistent {group} comparison")
        prior.append(row)
    return cases


def timing(row):
    seconds = int(row["elapsed_s"])
    return "early" if seconds < 300 else "late" if seconds > 1800 else "in_window"


def step_counts(plan, visits, step):
    records = [r for r in visits if r["step"] == step]
    data = dict(visits=len(records), markers=Counter(r["marker"] for r in records),
                unexpected_markers=[r["case"] for r in records if r["marker"] == "present"],
                native_unverified=sum(r["native"] == "unverified" for r in records))
    if step != "start":
        data["closure_unverified"] = sum(r["prior_closed"] == "unverified" for r in records)
        data["operator"] = Counter(r["operator"] for r in records)
        data["timing"] = {k: sum(timing(r) == k for r in records) for k in ("early", "in_window", "late")}
        data["planned"] = {}
        for intended in ("same", "changed"):
            scheduled = {c for c, p in plan.items() if p["planned_" + step] == intended}
            actual = Counter(r["address"] for r in records if r["case"] in scheduled)
            data["planned"][intended] = {k: actual[k] for k in RELATIONS}
            data["planned"][intended]["missing"] = len(scheduled) - sum(actual.values())
    return data


def agreement(plan, visits):
    cells = defaultdict(list)
    for row in visits:
        if row["step"] != "start":
            cells[row["step"], plan[row["case"]]["start"], row["address"]].append(row)
    for (step, start, address), records in sorted(cells.items()):
        yield dict(step=step, start=start, address=address, returns=len(records),
                   in_window=sum(timing(r) == "in_window" for r in records),
                   basic_same=sum(all(r[g] == "same" for g in PAIRS[:-1]) for r in records),
                   all_same=sum(all(r[g] == "same" for g in PAIRS) for r in records),
                   basic_unpaired=sum(any(r[g] == "unpaired" for g in PAIRS[:-1]) for r in records),
                   all_unpaired=sum(any(r[g] == "unpaired" for g in PAIRS) for r in records),
                   groups={g: Counter(r[g + "_pair"] for r in records) for g in GROUPS})


def read_records():
    """Load one validated snapshot for the console and offline HTML report."""
    plan = schedule()
    cases = read_visits(plan)
    sessions = {}
    for row, where in rows("sessions"):
        case = row["case"]
        check(case in plan and case not in sessions, where, "unscheduled or duplicate case")
        validate_catalog(row, where, plan[case])
        check(row["ended"] == row["cleared"] == "yes", where, "verify ending and cleanup")
        check(len(cases[case]) == int(plan[case]["visits"]) or row["note"].strip(),
              where, "incomplete case needs a note")
        sessions[case] = row
    return plan, cases, sessions


def review():
    plan, cases, records = read_records()
    sessions = records.keys()
    missing = {c: STEPS[len(v):int(plan[c]["visits"])] for c, v in cases.items()}
    visits = [row for seq in cases.values() for row in seq]
    platforms = {}
    for platform in PLATFORMS:
        keys = {c for c, p in plan.items() if p["platform"] == platform}
        platforms[platform] = dict(sessions=len(keys & sessions), accepted_visits=sum(len(cases[c]) for c in keys),
                                   completed_cases=sum(not missing[c] for c in keys & sessions))
    return dict(sessions=len(sessions), missing_sessions=sorted(plan.keys() - sessions),
                completed_cases=sum(not missing[c] for c in sessions),
                standalone=sum(plan[r["case"]]["start"] == "standalone" for r in visits),
                accepted_visits=len(visits), missing_visits=sum(map(len, missing.values())),
                missing_steps={case: steps for case, steps in missing.items() if steps},
                visits_basic_available=sum(all(r[g] == "available" for g in GROUPS[:-1]) for r in visits),
                visits_all_available=sum(all(r[g] == "available" for g in GROUPS) for r in visits),
                visits_none_available=sum(all(r[g] != "available" for g in GROUPS) for r in visits),
                unavailable=Counter(r[g] for r in visits for g in GROUPS if r[g] != "available"),
                platforms=platforms, steps={s: step_counts(plan, visits, s) for s in STEPS},
                agreement=list(agreement(plan, visits)))


def display(report):
    def tally(values):
        return ", ".join(f"{n} {key.replace('_', ' ')}" for key, n in values.items()) or "none recorded"

    def case_list(label, cases):
        if cases:
            print(fill(label + " · " + " ".join(cases), width=92, subsequent_indent="  "))

    print("BrowserStack compatibility · repeated checks within bookings")
    print("{sessions}/60 reported ended and cleared · {completed_cases} complete cases".format(**report))
    print("{accepted_visits}/140 accepted · {missing_visits} missing · {standalone}/20 standalone".format(**report))
    for name, counts in report["platforms"].items():
        print(f"  {name:16} {counts['sessions']:2}/12 ended  {counts['completed_cases']:2}/12 complete  "
              f"{counts['accepted_visits']:2}/28 visits")
    print("Visits with readings available for all four basic groups {visits_basic_available}, "
          "all five {visits_all_available}, none {visits_none_available}".format(**report))
    print("Unavailable readings by group status ·", tally(report["unavailable"]))
    for step, counts in report["steps"].items():
        print(f"\n{step.upper()} · visits {counts['visits']} · markers {tally(counts['markers'])} · "
              f"{counts['native_unverified']} unverified native modes")
        case_list("  Unexpected marker present", counts["unexpected_markers"])
        if step != "start":
            print(f"  300–1800 s from start · {tally(counts['timing'])} · "
                  f"{counts['closure_unverified']} unverified closures")
            print("  Network operator ·", tally(counts["operator"]))
            for planned, actual in counts["planned"].items():
                print(f"  Address planned {planned:7} · {tally(actual)}")
    if report["agreement"]:
        print("\nAll recorded returns, including timing deviations and incomplete readings")
        print("Group counts in order · " + ", ".join(GROUPS))
        print("Step Start   Address      N  In window  Same 4  Same 5  Missing 4  Missing 5  Same by group")
        for cell in report["agreement"]:
            print("{step:4} {start:7} {address:10} {returns:3} {in_window:10} "
                  "{basic_same:7} {all_same:7} {basic_unpaired:10} {all_unpaired:10} ".format(**cell),
                  *(cell["groups"][g]["same"] for g in GROUPS))
    missing = defaultdict(list)
    for case, steps in report["missing_steps"].items():
        missing[steps].append(case)
    for steps, cases in missing.items():
        case_list("Missing " + ", ".join(steps), cases)
    case_list("Missing session records", report["missing_sessions"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--complete", action="store_true", help="Require all 60 session records")
    parser.add_argument("--json", action="store_true", help="Print machine-readable counts")
    args = parser.parse_args()
    try:
        report = review()
    except InvalidLog as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report))
    else:
        display(report)
    if args.complete and report["missing_sessions"]:
        print(f"{len(report['missing_sessions'])} session records missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
