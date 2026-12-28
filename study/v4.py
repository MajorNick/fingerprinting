"""Aggregate-only, exploratory audit of the fixed Safari lookalike challenge."""

import secrets
from collections import Counter
from types import MappingProxyType

from .exact import ExactIndex
from .metrics import Trial, summarize_cases
from .types import Decision, Group, Observation, Reference, parse_observation


_FIELDS = {"visit", "slot", "trio", "ios", "start", "step", "case", "mode", "connection",
           "status", "reason"}
_VERIFIED = ("valid", "collection_failed")
_ATTEMPTS = (*_VERIFIED, "unverified", "deviation")
_STATUSES = (*_ATTEMPTS, "no_show", "declined", "withdrawn", "expired")
_EMPTY = Observation(1, (Group("absent"),) * 4 + (Group("skipped"),))


def _expected(anchors_only):
    """Only the fixed truth fields cross the boundary from adjudication."""
    visits = {}
    for trio, start in (("T1", "normal"), ("T2", "private"), ("T3", "normal"), ("T4", "private")):
        for letter, order in (("A", "SC"), ("B", "CS")):
            slot = trio + letter
            visits[slot + "-0"] = (slot, start, "anchor")
            if not anchors_only:
                for step, network in enumerate(order, 1):
                    visits[f"{slot}-{step}"] = (slot, start, start[0].upper() + "-" + network)
        if not anchors_only:
            visits[trio + "C-0"] = (trio + "C", "unseen", "U")
    return visits


def _validate(rows, observations, *, anchors_only):
    expected = _expected(anchors_only)
    if type(rows) is not list or len(rows) != len(expected) or type(observations) is not dict:
        raise ValueError("Expected a complete adjudicated schedule and observation mapping")
    valid = set()
    for row in rows:
        if (type(row) is not dict or row.keys() != _FIELDS
                or any(type(row[k]) is not str for k in ("visit", "slot", "start", "case", "status"))
                or expected.pop(row["visit"], None) != (row["slot"], row["start"], row["case"])
                or row["status"] not in _STATUSES):
            raise ValueError("Invalid adjudicated visit")
        if row["status"] == "valid":
            valid.add(row["visit"])
    if observations.keys() != valid:
        raise ValueError("Observations must cover exactly the valid visits")
    parsed = {visit: parse_observation(value) for visit, value in observations.items()}
    if any(obs.groups[4].status != "skipped" for obs in parsed.values()):
        raise ValueError("Drawing must be skipped for this challenge")
    return parsed


def _enrollment(anchors, parsed):
    # Count duplicates once across both arms before breaking down their members.
    verified = [r for r in anchors if r["status"] in _VERIFIED]
    signatures = {}
    for row in verified:
        groups = parsed.get(row["visit"], _EMPTY).groups[:4]
        if all(g.status == "available" for g in groups):
            signatures[row["visit"]] = groups
    counts = Counter(signatures.values())
    complete = len(verified) == len(anchors)

    def totals(arm):
        planned = sum(arm == "all" or r["start"] == arm for r in anchors)
        visits = [r["visit"] for r in verified if arm == "all" or r["start"] == arm]
        sizes = [counts[signatures[v]] for v in visits if v in signatures]
        unique = sizes.count(1)
        return dict(planned=planned, verified=len(visits), ambiguous=len(sizes) - unique,
                    incomplete=len(visits) - len(sizes), unique=unique,
                    ceiling=unique / planned if complete else None)

    return {arm: totals(arm) for arm in ("all", "normal", "private")}


def enrollment(rows: list[dict], observations: dict[str, dict]) -> dict:
    """Preflight the eight adjudicated anchors before collecting any queries."""
    parsed = _validate(rows, observations, anchors_only=True)
    return _enrollment(rows, parsed)


def _seal(pool, queries):
    """Only shuffled opaque handles and immutable observations reach this stage."""
    score = ExactIndex(pool, canvas=False)
    return MappingProxyType({
        handle: score(query) if query is not None else Decision(None, "collection_failed")
        for handle, query in queries.items()
    })


def _trial(row, handles):
    status, case = row["status"], row["case"]
    eligible = status in _VERIFIED
    return Trial(id=handles[row["visit"]] if eligible else None, case=case,
                 platform="iOS Safari", status=status, reason=None, attempted=status in _ATTEMPTS,
                 expected_ref=handles[row["slot"] + "-0"] if eligible and case != "U" else None)


def _case(table, complete):
    observed, conservative = table.observed, table.conservative
    outcomes = dict(correct=observed.correct, wrong=observed.wrong,
                    unknown=observed.return_unknown + observed.u_unknown,
                    false_links=observed.false_links,
                    conservative_errors=(conservative.wrong + conservative.return_unknown
                                         + conservative.false_links),
                    conservative_total=conservative.returns + conservative.unseen)
    if not complete:
        outcomes = dict.fromkeys(outcomes)
    # Keep the aggregate stable even though the order of scoring is randomized.
    reasons = dict(sorted(table.unknown_reasons.items())) if complete else {}
    return dict(planned=table.planned, attempted=table.attempted, valid=table.valid,
                scoreable=table.scoreable, reasons=reasons, **outcomes)


def audit(rows: list[dict], observations: dict[str, dict]) -> dict:
    """Evaluate the frozen pool once, returning coverage alone for an unverified pool."""
    parsed = _validate(rows, observations, anchors_only=False)
    shuffled = rows.copy()
    secrets.SystemRandom().shuffle(shuffled)
    handles = {r["visit"]: secrets.token_hex(16) for r in shuffled}
    if len(set(handles.values())) != len(handles):
        raise ValueError("Repeated scoring handle")
    anchors = [r for r in shuffled if r["case"] == "anchor"]
    queries = [r for r in shuffled if r["case"] != "anchor"]
    summary = _enrollment(anchors, parsed)
    complete = summary["all"]["verified"] == summary["all"]["planned"]
    decisions = {}
    if complete:
        pool = tuple(Reference(handles[r["visit"]], parsed.get(r["visit"], _EMPTY)) for r in anchors)
        blinded = {handles[r["visit"]]: parsed.get(r["visit"]) for r in queries
                   if r["status"] in _VERIFIED}
        decisions = _seal(pool, blinded)
    counts = summarize_cases([_trial(r, handles) for r in queries], decisions)
    return dict(pool_complete=complete, enrollment=summary,
                cases={case: _case(count.total, complete) for case, count in counts.items()})
