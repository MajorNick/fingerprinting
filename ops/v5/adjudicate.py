"""Keep physical evidence and experimental assignments out of the comparison."""
from ops import require
from ops.records import INTAKE_LIMIT
from study.types import parse_observation
from .protocol import VISIT, schedule

ABSENT = ("no_show", "declined", "expired", "withdrawn")


def _observation(position, state, row, record, now):
    """A missing receipt is admissible only once redemption is impossible."""
    require(type(row) is dict and row.keys() == set(VISIT))
    outcome = row["outcome"]
    v, slot = position["visit"], position["slot"]
    ticket = state["issues"].get(v)
    require((slot in state["withdrawn"]) == (outcome == "withdrawn"))
    require((outcome == "observed") == (record is not None))
    if outcome in ABSENT:
        require(all(value is None or
                    (outcome == "declined" and k == "consent" and value is False)
                    for k, value in row.items() if k != "outcome"))
        require(outcome != "expired" or ticket is not None)
        require(not ticket or ticket["valid_until"] <= now)
        return None, None, None
    require(ticket and type(ticket["released"]) is int)
    require(outcome in ("observed", "collection_failed", "unverified", "deviation"))
    require(row["consent"] is True and row["continuity"] is True)
    require(row["connection"] in ("wifi", "cellular", "hotspot", "unverified"))
    require(row["mode"] in ("private", "normal", "unverified"))
    for name in ("device", "profile"):
        require(row[name] == state["inventory"][slot][name] == ticket[name])
    for k in ("closed", "newness"):
        require(row[k] is None or type(row[k]) is bool)
    require(position["case"] == "U" or row["newness"] is None)
    if record:
        require(row["receipt"] == record["receipt"])
        require(all(row[k] is None for k in ("at", "marker", "edge")))
        at = record["received_at"]
        marker = record["freshness"]
        obs = parse_observation(record["observation"])
    else:
        require(row["receipt"] is None and ticket["valid_until"] <= now)
        at, marker, obs = row["at"], row["marker"], None
        require(marker in ("fresh", "present", "unverified"))
        require(row["edge"] in ("same", "diff", "unverified") if position["step"]
                else row["edge"] is None)
        require(at is None or type(at) is int and ticket["released"] <= at < ticket["valid_until"])
    require(at is None or type(at) is int and state["started"] <= at <= now < at + INTAKE_LIMIT)
    if position["case"] != "anchor":
        require(state["preflight"]["at"] < ticket["released"])
        require(at is None or at > state["preflight"]["at"])
    return at, marker, obs


def _issue(p, row, marker, edge, times, ordering, study):
    """Known departures are never resolved by the recognition result."""
    if marker == "present":
        return "deviation", "marker_present"
    if row["outcome"] == "deviation":
        return "deviation", "operator_deviation"
    for field, actual in (("mode", "mode"), ("transport", "connection")):
        if row[actual] not in (p[actual], "unverified"):
            return "deviation", field+"_mismatch"
    if p["step"] and edge not in ("unverified", "same" if p["case"].endswith("-S") else "diff"):
        return "deviation", "edge_mismatch"
    checks = {}
    if p["mode"] == "private" or marker == "unverified":
        checks["closure"] = row["closed"]
    if p["case"] == "U":
        checks["newness"] = row["newness"]
    for key, val in checks.items():
        if val is False:
            return "deviation", key+"_failed"
    when = times[p["visit"]]
    if when is None:
        return "unverified", "timing_unverified"
    if p["step"]:
        start = times[p["slot"]+"-0"]
        if start is None:
            return "unverified", "missing_anchor"
        if not 300 <= when-start <= 1800:
            return "deviation", "outside_window"
        if p["step"] == 2:
            previous = p["slot"]+"-1"
            if previous in ordering:
                if times[previous] is None:
                    return "unverified", "order_unverified"
                if when <= times[previous]:
                    return "deviation", "out_of_order"
    if study == "challenge" and p["case"] == "U":
        if any(times[k] is None for k in ordering):
            return "unverified", "order_unverified"
        if any(times[k] >= when for k in ordering):
            return "deviation", "out_of_order"
    for key, val in checks.items():
        if val is None:
            return "unverified", key+"_unverified"
    for field, val in (("mode", row["mode"]), ("transport", row["connection"]), ("edge", edge)):
        if val == "unverified":
            return "unverified", field+"_unverified"
    if row["outcome"] == "unverified":
        return "unverified", "operator_unverified"
    return None


def adjudicate(state: dict, packet: dict, records: dict, now: int) -> list[dict]:
    require(type(packet) is dict and packet.keys() == {"collector", "key_scope", "scoped", "visits"})
    require(packet["scoped"] is True and packet["collector"] == state["collector"]
            and packet["key_scope"] == state["key_scope"])
    plans = [p for p in schedule(state["study"]) if state["preflight"] or p["case"] == "anchor"]
    visits = packet["visits"]
    require(type(visits) is dict and visits.keys() == {p["visit"] for p in plans})
    require(records.keys() <= visits.keys())
    times, observations, markers, ordering = {}, {}, {}, set()
    for p in plans:
        k = p["visit"]
        times[k], markers[k], observations[k] = _observation(p, state, visits[k], records.get(k), now)
        if p["step"] and visits[k]["outcome"] not in ABSENT:
            ordering.add(k)
        if p["case"] == "anchor" and state["preflight"] and times[k] is not None:
            require(times[k] <= state["preflight"]["at"])

    rows = []
    for p in plans:
        k = p["visit"]
        row, marker, obs = visits[k], markers[k], observations[k]
        outcome = row["outcome"]
        edge, reason = None, None
        if outcome in ABSENT:
            status = outcome
        else:
            if p["step"]:
                if k in records:
                    first = records.get(p["slot"]+"-0", {}).get("address_tag")
                    actual = records[k]["address_tag"]
                    edge = ("same" if actual == first else "diff") if first and actual else "unverified"
                else:
                    edge = row["edge"]
            issue = _issue(p, row, marker, edge, times, ordering, state["study"])
            if issue:
                status, reason = issue
            elif obs is None or not any(g.status == "available" for g in obs.groups[:4]):
                status = "collection_failed"
                reason = "witnessed_failure" if obs is None else "all_unavailable"
            else:
                status = "valid"
                reason = "marker_unverified" if marker == "unverified" else None
        rows.append(dict(p, observation=obs, status=status, reason=reason,
                         edge=edge, transport=row["connection"]))
    return rows
