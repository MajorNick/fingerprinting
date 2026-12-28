"""Explore which groups repeat within the completed, de-identified cloud pilot."""

import argparse
import itertools
import json
from pathlib import Path

from .cloud_review import GROUPS, PLATFORMS, InvalidLog, read_records

BASIC = (0, 1, 2, 3)
STEPS = ("r1", "r2")
STARTS = ("normal", "private")
ADDRESS = ("all", "same", "diff")
CHOICES = tuple(itertools.chain.from_iterable(
    itertools.combinations(range(len(GROUPS)), n) for n in (5, 4, 3)
))


def counts(flags, selected):
    """Scheduled returns, equal, any unavailable, gains and losses vs four basic groups."""
    same = missing = gains = losses = 0
    for row in flags:
        before = all(row[i] == "same" for i in BASIC)
        after = all(row[i] == "same" for i in selected)
        same += after
        missing += any(row[i] == "unpaired" for i in selected)
        gains += after and not before
        losses += before and not after
    return [len(flags), same, missing, gains, losses]


def _panel(rows, selected):
    def cell(start=None, platform=None):
        flags = [entry for arm, family, entry in rows
                 if (start is None or arm == start) and (platform is None or family == platform)]
        return counts(flags, selected)

    return dict(total=cell(), normal=cell("normal"), private=cell("private"),
                platforms={p: {arm: cell(arm, p) for arm in STARTS} for p in PLATFORMS})


def results():
    """No visit metadata, identifiers or raw tokens enter the interactive report."""
    plan, visits, closed = read_records()
    if closed.keys() != plan.keys() or any(len(visits[k]) != int(row["visits"]) for k, row in plan.items()):
        raise InvalidLog("The comparison requires all pilot visits and session closures.")
    report = {}
    for step in STEPS:
        report[step] = {}
        for relation in ADDRESS:
            rows = [(plan[k]["start"], plan[k]["platform"],
                     tuple(row[g + "_pair"] for g in GROUPS))
                    for k, sequence in visits.items() for row in sequence
                    if row["step"] == step and (relation == "all" or row["address"] == relation)]
            report[step][relation] = {
                "".join(map(str, selected)): _panel(rows, selected) for selected in CHOICES
            }
    return report


def html(data):
    template = Path(__file__).with_name("sensitivity.html").read_text(encoding="utf8")
    return template.replace("/* AGGREGATES */", json.dumps(data, separators=(",", ":")).replace("<", r"\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", action="store_true", help="Write a standalone offline page to stdout")
    args = parser.parse_args()
    try:
        report = results()
    except (OSError, ValueError):
        parser.error("A complete, validated pilot log is required.")
    if args.html:
        print(html(report), end="")
        return
    print("Cloud pilot · Within-booking agreement only. Identification and false links are unmeasured.")
    for step, label in zip(STEPS, ("First", "Second"), strict=True):
        print(f"\n{label} private return versus the original start. Gains and losses use the four basic groups.")
        print(f"{'Required groups':50} {'Normal':>7} {'Private':>8} {'Total':>7} {'Missing':>8} {'Gain':>5} {'Loss':>5}")
        for selected, cells in report[step]["all"].items():
            label = ", ".join(GROUPS[int(i)] for i in selected)
            cells_text = " ".join(f"{str(cells[key][1]) + '/' + str(cells[key][0]):>{width}}"
                                  for key, width in [("normal", 7), ("private", 8), ("total", 7)])
            _, _, missing, gained, lost = cells["total"]
            print(f"{label:50} {cells_text} {missing:8} {gained:5} {lost:5}")


if __name__ == "__main__":
    main()
