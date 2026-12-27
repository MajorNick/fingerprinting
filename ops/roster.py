"""Expand the pilot schedule using independent anonymous inventory aliases."""

import csv
import re
from dataclasses import replace
from pathlib import Path

from study.manifest import Manifest, Slot, validate_roster
from . import require

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs/research/pilot-roster.csv"
SLOTS = tuple(f"P{i:02}" for i in range(1, 61))


def pilot_manifest(inventory: dict | None = None) -> Manifest:
    """Only a disposable rehearsal may use the default placeholder aliases."""
    if inventory is None:
        inventory = {slot: dict(profile_id=slot, device_id="d-" + slot, household_id="h-" + slot)
                     for slot in SLOTS}
    require(type(inventory) is dict and inventory.keys() == set(SLOTS))
    visits = []
    with TEMPLATE.open(newline="", encoding="utf8") as file:
        for slot, row in zip(SLOTS, csv.DictReader(file), strict=True):
            require(row["slot"] == slot)
            item = inventory[slot]
            require(type(item) is dict and item.keys() == {"device_id", "profile_id", "household_id"})
            for alias in item.values():
                require(type(alias) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", alias))
            unseen = row["role"] == "unseen"
            first = Slot(
                slot + "-0", item["profile_id"], item["device_id"], item["household_id"],
                "pilot", row["platform"], row["role"], "5-30 min" if unseen else None,
                firefox_os=row["desktop_Firefox_OS"] or None,
            )
            visits.append(first)
            if not unseen:
                for i, key in enumerate(("first_return", "second_return"), 1):
                    visits.append(replace(first, visit_id=f"{slot}-{i}", network=row[key],
                                          checkpoint="5-30 min"))
    return validate_roster(visits)


if __name__ == "__main__":
    from .commands import run
    raise SystemExit(run(create=True))
