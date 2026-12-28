"""Independent, in-memory operator checks for the exploratory Safari panel.

Use a separate random 16-character lowercase hexadecimal alias for each device
and each profile (24 distinct aliases). Keep their meaning offline. `matched`
confirms the trio's planned model, OS, language, time zone and common Wi-Fi.
The blank template supplies position IDs only. Fill every outcome and alias.

For an attempt, `second` is a normalized integer offset in [0, 172800)
from the earliest known event, or null when unknown. The CLI shifts signed
operator offsets and receipt times together before adjudication. Without a
selected acceptance it passes null times. Use `unverified` for missing marker,
connection and return edge proof. Only returns have an edge relation. All
other edge fields must be null. Checks use true, false or null for missing
evidence. Require consent, same device/profile continuity and native Safari
in the planned mode on every attempt. Require `closed` for every private
visit or unverified marker, `newness` only for U. Inapplicable checks are
null. For no_show, declined and withdrawn leave all evidence null, except
that declined may explicitly set consent to false.

All queries must follow the last recorded enrollment strictly. A return
also needs an eligible anchor on its own slot and 300 to 1800 elapsed
seconds inclusive. The second return must follow any attempted first
return strictly. Unknown time on that attempt leaves the order unverified.
Missing enrollments block the separate full-pool audit. This step still
records independent checks on other slots for coverage.

A withdrawal excludes the entire slot. Missing proof leaves an attempt
unverified, and a known protocol error is a deviation. A continuity loss
excludes that attempt and all later ones on the same slot by either schedule
or recorded time, including ties. A present marker is a deviation. Independently
witnessed teardown can substitute for an unavailable marker, with a visible
warning. A witnessed collection failure needs the same checks as a successful
collection and remains eligible as an empty reference or an unknown query.
"""

import re

from . import require


_TRIOS = (("T1", 18, "normal"), ("T2", 18, "private"),
          ("T3", 26, "normal"), ("T4", 26, "private"))
_SLOTS = tuple(trio + letter for trio, _, _ in _TRIOS for letter in "ABC")
_ALIAS = re.compile("[0-9a-f]{16}")
_CHECKS = ("consent", "continuity", "native", "closed", "newness")
_EVIDENCE = ("second", "marker", "edge", "connection", *_CHECKS)
_ABSENT = ("no_show", "declined", "withdrawn")
_OUTCOMES = ("observed", "collection_failed", "unverified", "deviation", *_ABSENT)
ISSUES = frozenset({
    "before_pool", "outside_window", "out_of_order", "order_unverified",
    "missing_anchor", "continuity_unverified", "timing_unverified",
    "marker_present", "marker_unverified", "operator_deviation", "operator_unverified",
    "connection_mismatch", "connection_unverified", "edge_mismatch", "edge_unverified",
    *(f"{check}_{state}" for check in ("matched", "consent", "native", "closed", "newness")
      for state in ("failed", "unverified")),
})


def schedule() -> list[dict]:
    """The fixed assignments, independent of attendance and collection results."""
    rows = []
    for step, letters in ((0, "AB"), (1, "AB"), (2, "AB"), (0, "C")):
        for trio, ios, arm in _TRIOS:
            for letter in letters:
                slot = trio + letter
                start = "unseen" if letter == "C" else arm
                case = "U" if letter == "C" else "anchor"
                if step:
                    condition = ("SC" if letter == "A" else "CS")[step - 1]
                    case = arm[0].upper() + "-" + condition
                rows.append(dict(visit=f"{slot}-{step}", slot=slot, trio=trio, ios=ios,
                                 start=start, step=step, case=case,
                                 mode=arm if case == "anchor" else "private",
                                 connection="cellular" if case.endswith("-C") else "wifi"))
    return rows


def template() -> dict:
    """An unfilled operator form with no implicit consent or checks."""
    return {
        "inventory": [dict(slot=s, device=None, profile=None, matched=None) for s in _SLOTS],
        "visits": [dict(visit=p["visit"], outcome=None, **dict.fromkeys(_EVIDENCE))
                   for p in schedule()],
    }


def _edge(plan):
    if plan["step"]:
        return "same" if plan["case"].endswith("-S") else "diff"
    return None


def example() -> dict:
    """A deterministic, wholly fabricated rehearsal with complete proof."""
    data = template()
    for i, item in enumerate(data["inventory"], 1):
        item.update(device=f"{i:016x}", profile=f"{i + 12:016x}", matched=True)
    for i, (plan, row) in enumerate(zip(schedule(), data["visits"], strict=True)):
        unseen = plan["case"] == "U"
        offset = 720 if unseen else (0, 360, 600)[plan["step"]]
        row.update(outcome="observed", second=offset + (i % 8) * 10, marker="fresh",
                   edge=_edge(plan), connection=plan["connection"], consent=True,
                   continuity=True, native=True, closed=True if plan["mode"] == "private" else None,
                   newness=True if unseen else None)
    return data


def _index(rows, fields, key, expected):
    require(type(rows) is list and len(rows) == len(expected))
    indexed = {}
    for row in rows:
        require(type(row) is dict and row.keys() == fields)
        value = row[key]
        require(type(value) is str and value in expected and value not in indexed)
        indexed[value] = row
    return indexed


def _inventory(rows):
    items = _index(rows, {"slot", "device", "profile", "matched"}, "slot", _SLOTS)
    aliases = set()
    for item in items.values():
        require(item["matched"] is None or type(item["matched"]) is bool)
        for key in ("device", "profile"):
            value = item[key]
            require(type(value) is str and _ALIAS.fullmatch(value) and value not in aliases)
            aliases.add(value)
    return items


def _needs_closure(plan, row):
    return plan["mode"] == "private" or row["marker"] == "unverified"


def _validate_visit(plan, row):
    outcome = row["outcome"]
    require(type(outcome) is str and outcome in _OUTCOMES)
    if outcome in _ABSENT:
        for key in _EVIDENCE:
            require(row[key] is None or
                    (key == "consent" and outcome == "declined" and row[key] is False))
        return
    second = row["second"]
    require(second is None or (type(second) is int and 0 <= second < 48 * 3600))
    require(type(row["marker"]) is str and row["marker"] in ("fresh", "present", "unverified"))
    require(type(row["connection"]) is str and row["connection"] in ("wifi", "cellular", "unverified"))
    if plan["step"]:
        require(type(row["edge"]) is str and row["edge"] in ("same", "diff", "unverified"))
    else:
        require(row["edge"] is None)
    require(all(row[k] is None or type(row[k]) is bool for k in _CHECKS))
    require(_needs_closure(plan, row) or row["closed"] is None)
    require(plan["case"] == "U" or row["newness"] is None)


def _sequence_issue(plan, visits, enrolled, losses, last_anchor):
    """Check the unit, the global enrollment cut and this slot's return order."""
    slot = plan["slot"]
    second = visits[plan["visit"]]["second"]
    if second is None:
        return "unverified", "timing_unverified"
    if plan["case"] != "anchor" and second <= last_anchor:
        return "deviation", "before_pool"
    if plan["step"]:
        anchor_time = visits[slot + "-0"]["second"]
        if anchor_time is not None and not 300 <= second - anchor_time <= 1800:
            return "deviation", "outside_window"
        if plan["step"] == 2:
            first = visits[slot + "-1"]
            if first["outcome"] not in _ABSENT:
                if first["second"] is None:
                    return "unverified", "order_unverified"
                if second <= first["second"]:
                    return "deviation", "out_of_order"
        if slot not in enrolled:
            return "unverified", "missing_anchor"
    for lost_step, lost_time in losses[slot]:
        if plan["step"] >= lost_step or (lost_time is not None and second >= lost_time):
            return "unverified", "continuity_unverified"
    return None


def _assess(plan, row, matched, sequence_issue):
    """Keep known deviations visible even if another check is unavailable."""
    if row["marker"] == "present":
        return "deviation", "marker_present"
    if row["outcome"] == "deviation":
        return "deviation", "operator_deviation"
    checks = dict(matched=matched, consent=row["consent"], native=row["native"])
    if _needs_closure(plan, row):
        checks["closed"] = row["closed"]
    if plan["case"] == "U":
        checks["newness"] = row["newness"]
    for key, value in checks.items():
        if value is False:
            return "deviation", key + "_failed"
    if row["connection"] not in (plan["connection"], "unverified"):
        return "deviation", "connection_mismatch"
    if row["edge"] not in (_edge(plan), "unverified"):
        return "deviation", "edge_mismatch"
    if sequence_issue:
        return sequence_issue
    for key, value in checks.items():
        if value is None:
            return "unverified", key + "_unverified"
    if row["connection"] == "unverified":
        return "unverified", "connection_unverified"
    if row["edge"] == "unverified":
        return "unverified", "edge_unverified"
    if row["outcome"] == "unverified":
        return "unverified", "operator_unverified"
    reason = "marker_unverified" if row["marker"] == "unverified" else None
    return ("valid" if row["outcome"] == "observed" else "collection_failed"), reason


def adjudicate(data: dict) -> list[dict]:
    """Validate the complete panel and return only public assignments and findings."""
    require(type(data) is dict and data.keys() == {"inventory", "visits"})
    plans = schedule()
    inventory = _inventory(data["inventory"])
    visits = _index(data["visits"], {"visit", "outcome", *_EVIDENCE},
                    "visit", {p["visit"] for p in plans})
    withdrawn = set()
    # A later scheduled attempt may have occurred first, or at the same second.
    losses = {slot: [] for slot in _SLOTS}
    for plan in plans:
        row = visits[plan["visit"]]
        _validate_visit(plan, row)
        if row["outcome"] == "withdrawn":
            withdrawn.add(plan["slot"])
        elif row["outcome"] not in _ABSENT and row["continuity"] is not True:
            losses[plan["slot"]].append((plan["step"], row["second"]))

    # A known later enrollment invalidates earlier queries, even across trios.
    # Missing enrollments still block scoring in the separate full-pool audit.
    times = (visits[p["visit"]]["second"] for p in plans
             if p["case"] == "anchor" and p["slot"] not in withdrawn)
    last_anchor = max((t for t in times if t is not None), default=-1)
    enrolled = set()
    results = []
    for plan in plans:
        slot = plan["slot"]
        row = visits[plan["visit"]]
        if slot in withdrawn:
            status, reason = "withdrawn", None
        elif row["outcome"] in _ABSENT:
            status, reason = row["outcome"], None
        else:
            issue = _sequence_issue(plan, visits, enrolled, losses, last_anchor)
            status, reason = _assess(plan, row, inventory[slot]["matched"], issue)
        if plan["case"] == "anchor" and status in ("valid", "collection_failed"):
            enrolled.add(slot)
        results.append(dict(plan, status=status, reason=reason))
    return results
