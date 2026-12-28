"""Audit the hosted Safari V3 rollout using comparison flags only."""
import csv
import hashlib
import json
from pathlib import Path

from .cloud_review import GROUPS, RELATIONS, STATUSES, STEPS, check, rows, timing, validate_catalog

FOLDER = Path("docs/study/v3-safari")
SCHEDULE = "9855a307a838f07e6f41f3543f053c22f86c9e018ec3a72f0f47c69e9e9b11ec"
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
            check(seconds.isascii() and seconds.isdecimal() and len(seconds) <= 10 and
                  int(seconds) > int(prior[-1]["elapsed_s"] or 0), where, "invalid or reversed time")
            expected = "prior_missing" if prior[-1]["accepted"] != "yes" else timing(row)
            check(row["timing"] == expected, where, "inconsistent timing")
        else:
            check(row["timing"] == "no_start" and not seconds and
                  row["address"] == row["operator"] == "unverified", where, "missing anchor")
        for k in READINGS:
            allowed = COMPARE if prior[0][k] == "available" else {"unpaired"}
            check(row[k] in allowed | UNAVAILABLE, where, "invalid comparison")
        if all(row[k] in COMPARE for k in ("display", "resolution", "depth")):
            check((row["display"] == "same") == (row["resolution"] == row["depth"] == "same"),
                  where, "display disagrees with components")
    check(all(row[k] != "skipped" for k in READINGS if k != "drawing"), where, "only drawing can be skipped")


def _counts(pairs):
    def agree(fields):
        return sum(all(r[k] == "same" for k in fields) for _, r in pairs)

    def split(size, depth):
        return sum(r["display"] == "diff" and r["resolution"] == size and r["depth"] == depth for _, r in pairs)

    return dict(
        n=len(pairs),
        scheduled=sum(r["timing"] == "in_window" and a["native"] == r["native"] == r["prior_closed"] == "yes"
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


def report(folder=FOLDER):
    path = folder / "schedule.csv"
    check(hashlib.sha256(path.read_bytes()).hexdigest() == SCHEDULE, "schedule", "changed after planning")
    with path.open(encoding="utf8", newline="") as source:
        plan = {r["case"]: dict(r, platform="iOS Safari") for r in csv.DictReader(source)}

    sessions = {}
    for row, where in rows("sessions", folder):
        key = row["case"]
        check(key in plan and key not in sessions, where, "unplanned or repeated session")
        validate_catalog(row, where, plan[key])
        check(row["ended"] == row["cleared"] == "yes", where, "verify closure and deletion")
        sessions[key] = row
    check(sessions.keys() == plan.keys(), "sessions", "incomplete session log")

    visits = {key: [] for key in plan}
    with (folder / "visits.csv").open(encoding="utf8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        check(reader.fieldnames == FIELDS, "visits", "unexpected header")
        for row in reader:
            where = f"visits.csv:{reader.line_num}"
            check(None not in row and None not in row.values(), where, "wrong column count")
            key = row["case"]
            check(key in plan, where, "unplanned case")
            prior = visits[key]
            _validate(row, prior, "private" if prior else plan[key]["start"], where)
            prior.append(row)
    check(all(len(seq) == 3 for seq in visits.values()), "visits", "incomplete booking")

    def panels(mode=None, fresh=False):
        return {step: _counts([(seq[0], seq[i]) for seq in visits.values()
                              if (not mode or seq[0]["mode"] == mode)
                              and (not fresh or seq[0]["marker"] == "fresh")])
                for i, step in enumerate(STEPS[1:], 1)}

    seen = [r for seq in visits.values() for r in seq]
    return dict(bookings=len(sessions), visits=len(seen), accepted=sum(r["accepted"] == "yes" for r in seen),
                available=sum(r[k] in ("available", "same", "diff", "unpaired") for k in READINGS for r in seen),
                fresh_starts=sum(seq[0]["marker"] == "fresh" for seq in visits.values()),
                by_mode={mode: panels(mode) for mode in ("normal", "private")}, fresh_only=panels(fresh=True),
                **panels())


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
