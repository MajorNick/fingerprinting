"""Audit the hosted Safari V3 rollout using comparison flags only."""
import csv
import hashlib
import json
from pathlib import Path
import sys

from .cloud_review import GROUPS, RELATIONS, STATUSES, STEPS, check, timing, validate_catalog

FOLDER = Path("docs/study/v3-safari")
SCHEDULE = "9855a307a838f07e6f41f3543f053c22f86c9e018ec3a72f0f47c69e9e9b11ec"
EXPLORATORY = "30834a1d790683bce1fad29dde7f8e796651dc6690762e0978698365d305ad9a"
READINGS = (*GROUPS, "resolution", "depth")
FIELDS = ["case", "step", "mode", "native", "prior_closed", "accepted", "elapsed_s", "timing",
          "marker", "address", "operator", *READINGS]
COMPARE = {"same", "diff"}
UNAVAILABLE = STATUSES - {"available"}


def _validate(row, prior, mode, where):
    check(len(prior) < 3 and row["step"] == STEPS[len(prior)], where, "unexpected or repeated step")
    check(row["mode"] == mode, where, "wrong mode")
    check(row["native"] in ("yes", "unverified"), where, "invalid browser evidence")
    closure = ("na",) if mode == "normal" else ("yes", "unverified")
    check(row["prior_closed"] in closure, where, "invalid closure evidence")
    check(row["accepted"] in ("yes", "no"), where, "invalid receipt evidence")
    if row["accepted"] == "no":
        check(row["timing"] == "missing" and not any(row[k] for k in ("elapsed_s", "marker", "address", "operator"))
              and all(row[k] == "missing" for k in READINGS), where, "unconfirmed submission has evidence")
        return
    check(row["marker"] in ("fresh", "present", "unverified"), where, "invalid marker")
    if not prior:
        check(row["timing"] == "start" and not any(row[k] for k in ("elapsed_s", "address", "operator")),
              where, "unexpected comparison for start")
        check(all(row[k] in STATUSES for k in READINGS), where, "invalid starting status")
    else:
        check(row["address"] in RELATIONS and row["operator"] in RELATIONS, where, "invalid network evidence")
        check(row["address"] != "unverified" or row["operator"] == "unverified", where, "operator without address")
        seconds = row["elapsed_s"]
        if prior[0]["accepted"] == "yes":
            check(seconds.isascii() and seconds.isdecimal() and len(seconds) <= 3 and
                  int(prior[-1]["elapsed_s"] or 0) < int(seconds) < 900, where, "invalid or reversed time")
            expected = "prior_missing" if prior[-1]["accepted"] != "yes" else timing(row)
            check(row["timing"] == expected, where, "inconsistent timing")
        else:
            check(row["timing"] == "no_start" and not seconds and
                  row["address"] == row["operator"] == "unverified", where, "missing anchor")
        for k in READINGS:
            allowed = COMPARE if prior[0][k] == "available" else {"unpaired"}
            check(row[k] in allowed | UNAVAILABLE, where, "invalid comparison")
        if row["display"] == "same":
            check("diff" not in (row["resolution"], row["depth"]), where, "component contradicts display")
        elif row["display"] == "diff":
            check(not (row["resolution"] == row["depth"] == "same"), where, "display contradicts components")
    check(all(row[k] != "skipped" for k in READINGS if k != "drawing"), where, "only drawing can be skipped")


def _counts(pairs, sessions):
    def agree(fields):
        return sum(all(r[k] == "same" for k in fields) for _, r in pairs)

    def split(size, depth):
        return sum(r["display"] == "diff" and r["resolution"] == size and r["depth"] == depth for _, r in pairs)

    return dict(
        n=len(pairs),
        accepted=sum(r["accepted"] == "yes" for _, r in pairs),
        missing=sum(r["accepted"] == "no" for _, r in pairs),
        scheduled=sum(sessions[r["case"]]["continuous"] == "yes" and r["timing"] == "in_window"
                      and a["native"] == r["native"] == r["prior_closed"] == "yes"
                      and a["prior_closed"] != "unverified" for a, r in pairs),
        fresh=sum(r["marker"] == "fresh" for _, r in pairs),
        complete=sum(all(r[k] in COMPARE for k in READINGS) for _, r in pairs),
        address={rel: sum(r["address"] == rel for _, r in pairs) for rel in RELATIONS},
        operator={rel: sum(r["operator"] == rel for _, r in pairs) for rel in RELATIONS},
        five=agree(GROUPS), four=agree(GROUPS[:4]), three=agree(("environment", "hardware", "region")),
        display_diff=sum(r["display"] == "diff" for _, r in pairs),
        drawing_diff=sum(r["drawing"] == "diff" for _, r in pairs),
        dimensions_only=split("diff", "same"), depth_only=split("same", "diff"), both=split("diff", "diff"),
    )


def _read(path, fields):
    with path.open(encoding="utf8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        check(reader.fieldnames == fields, path.name, "unexpected header")
        for row in reader:
            where = f"{path.name}:{reader.line_num}"
            check(None not in row and None not in row.values(), where, "wrong column count")
            yield row, where


def _managed(folder, visits):
    path = folder / "availability.csv"
    if not path.exists():
        return []
    cases = set()
    for row, where in _read(path, "case device os stage private action ended cleared".split()):
        key = row["case"]
        check(key in visits and row["private"] == "managed_restriction", where, "unrecognized restriction")
        check(row["ended"] == row["cleared"] == "yes", where, "unclosed preflight")
        start, r1, r2 = visits[key]
        check(r1["accepted"] == r2["accepted"] == "no", where, "private return despite restriction")
        phase = (row["stage"], row["action"])
        if start["accepted"] == "yes":
            check(phase == ("after_normal_start", "stop_and_keep_missing_returns") and start["mode"] == "normal",
                  where, "unexpected measured start")
        else:
            check(phase == ("before_start", "no_codes_issued"), where, "unexpected missing start")
        cases.add(key)
    return sorted(cases)


def report(folder=FOLDER, *, exploratory=False):
    if exploratory:
        folder = folder / "exploratory"
    path = folder / "schedule.csv"
    expected = EXPLORATORY if exploratory else SCHEDULE
    check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, "schedule", "changed after planning")
    with path.open(encoding="utf8", newline="") as source:
        plan = {r["case"]: dict(r, platform="iOS Safari") for r in csv.DictReader(source)}

    sessions = {}
    columns = "case device os browser ended cleared continuous note".split()
    for row, where in _read(folder / "sessions.csv", columns):
        key = row["case"]
        check(key in plan and key not in sessions, where, "unplanned or repeated session")
        validate_catalog(row, where, plan[key])
        check(row["ended"] == row["cleared"] == "yes", where, "verify closure and deletion")
        check(row["continuous"] in ("yes", "no", "unverified"), where, "invalid continuity evidence")
        sessions[key] = row
    check(sessions.keys() == plan.keys(), "sessions", "incomplete session log")

    visits = {key: [] for key in plan}
    for row, where in _read(folder / "visits.csv", FIELDS):
        key = row["case"]
        check(key in plan, where, "unplanned case")
        prior = visits[key]
        _validate(row, prior, "private" if prior else plan[key]["start"], where)
        prior.append(row)
    check(all(len(seq) == 3 for seq in visits.values()), "visits", "incomplete booking")

    def panels(mode=None, fresh=False):
        return {step: _counts([(seq[0], seq[i]) for seq in visits.values()
                              if (not mode or seq[0]["mode"] == mode)
                              and (not fresh or seq[0]["marker"] == "fresh")], sessions)
                for i, step in enumerate(STEPS[1:], 1)}

    seen = [r for seq in visits.values() for r in seq]
    cases = [dict(case=key, device=sessions[key]["device"], os=sessions[key]["os"],
                  continuous=sessions[key]["continuous"], start=seq[0], r1=seq[1], r2=seq[2])
             for key, seq in visits.items()]
    return dict(bookings=len(sessions), visits=len(seen), accepted=sum(r["accepted"] == "yes" for r in seen),
                available=sum(r[k] in ("available", "same", "diff", "unpaired") for k in READINGS for r in seen),
                fresh_starts=sum(seq[0]["marker"] == "fresh" for seq in visits.values()),
                by_mode={mode: panels(mode) for mode in ("normal", "private")},
                fresh_starts_only=panels(fresh=True), cases=cases, managed=_managed(folder, visits), **panels())


def studies(folder=FOLDER):
    main = report(folder)
    follow_up = folder / "exploratory"
    logs = [(follow_up / name).is_file() for name in ("sessions.csv", "visits.csv")]
    if any(logs):
        check(all(logs), "exploratory", "incomplete follow-up logs")
        main["exploratory"] = report(folder, exploratory=True)
    return main


def render(folder=FOLDER):
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    data = json.dumps(studies(folder), separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("__OBSERVATIONS__", data)


if __name__ == "__main__":
    if sys.argv[1:] == ["--html"]:
        sys.stdout.write(render())
    elif not sys.argv[1:]:
        print(json.dumps(studies(), indent=2))
    else:
        raise SystemExit("Usage: python3 -m ops.v3_safari [--html]")
