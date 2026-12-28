"""Validate the planned V2 phone run and summarize its within-session results."""

import csv
import hashlib
import json
from pathlib import Path

from .cloud_review import GROUPS, PAIRS, check, read_visits, rows, timing, validate_catalog

FOLDER = Path("docs/study/v2-mobile")
SCHEDULE = "ae8b0fcec5efb9c9bfeec9ac4869f03c1481363bc643f813e34b860165f98f07"


def counts(records, step, start, *, fresh_only=False):
    selected = [row["pair"] for row in records if row["step"] == step and row["start"] == start
                and (not fresh_only or row["start_marker"] == "fresh")]
    return dict(n=len(selected),
                basic=sum(all(value == "same" for value in pair[:4]) for pair in selected),
                five=sum(all(value == "same" for value in pair) for pair in selected),
                incomplete=sum("unpaired" in pair for pair in selected))


def report(folder=FOLDER):
    path = folder / "schedule.csv"
    check(hashlib.sha256(path.read_bytes()).hexdigest() == SCHEDULE, "schedule", "changed after planning")
    with path.open(encoding="utf8", newline="") as source:
        plan = {row["case"]: dict(row, visits="3", platform=row["os"].split()[0] + " " + row["browser"])
                for row in csv.DictReader(source)}
    visits = read_visits(plan, folder)
    sessions = {}
    for session, where in rows("sessions", folder):
        key = session["case"]
        check(key in plan and key not in sessions, where, "unplanned or repeated session")
        validate_catalog(session, where, plan[key])
        check(session["ended"] == session["cleared"] == "yes", where, "verify ending and cleanup")
        sessions[key] = session
    check(sessions.keys() == plan.keys(), "sessions", "incomplete session log")

    records = []
    for key, sequence in visits.items():
        check(len(sequence) == 3, key, "incomplete booking")
        session = sessions[key]
        for row in sequence[1:]:
            records.append(dict(case=key, device=session["device"], os=session["os"], browser=session["browser"],
                                start=sequence[0]["mode"], start_marker=sequence[0]["marker"],
                                step=row["step"], seconds=int(row["elapsed_s"]),
                                timing=timing(row), native=row["native"], prior_closed=row["prior_closed"],
                                marker=row["marker"], address=row["address"], operator=row["operator"],
                                pair=[row[group] for group in PAIRS]))
    seen = [row for sequence in visits.values() for row in sequence]

    def panels(fresh_only):
        return {step: {start: counts(records, step, start, fresh_only=fresh_only)
                       for start in ("normal", "private")} for step in ("r1", "r2")}

    return dict(bookings=len(sessions), visits=len(seen),
                available=sum(r[g] == "available" for r in seen for g in GROUPS),
                complete=sum(all(r[g] == "available" for g in GROUPS) for r in seen),
                fresh_starts=sum(seq[0]["marker"] == "fresh" for seq in visits.values()),
                native=sum(r["native"] == "yes" for r in seen),
                counts=panels(False), fresh_only=panels(True),
                returns=records)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
