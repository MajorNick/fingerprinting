"""Only the coordinator sees configuration, quality and receipt times."""
from dataclasses import dataclass
import re

from study.v6.types import FIELDS, Reading, check, closed, parse, validate_quality
from .protocol import positions

ABSENT = ("collection_failed", "private_unavailable", "storage_rejected", "continuity_lost",
          "declined", "withdrawn", "unavailable_configuration", "not_attempted", "cancelled",
          "launch_failed", "expired", "interrupted", "missed_window")
PROCEDURE_STARTED = ("accepted", "collection_failed", "storage_rejected")
AMBIGUOUS = ("continuity_lost", "cancelled", "interrupted", "expired")
MIN_GAP, MAX_GAP = 30, 600


def preflight(endpoint):
    return "diagnostic" if endpoint == "short_return" else "unmeasured"


@dataclass(frozen=True, slots=True)
class Visit:
    status: str
    issued: bool | None
    attempted: bool | None
    at: int | None = None
    reading: Reading | None = None
    limited: bool = False
    elapsed: int | None = None
    states: tuple[str, ...] = ()
    phase: str | None = None
    unavailable_storage: tuple[str, ...] = ()

    @property
    def eligible(self):
        return self.status in ("accepted", "collection_failed")

    def summary(self):
        band = None
        if self.elapsed is not None and MIN_GAP <= self.elapsed <= MAX_GAP:
            band = "30–299" if self.elapsed < 300 else "300–600"
        return dict(status=self.status, issued=self.issued, attempted=self.attempted, eligible=self.eligible,
                    comparable=bool(self.reading and self.reading.complete), band=band,
                    visibility="limited" if self.limited else "strict" if self.states else None,
                    phase=self.phase, unavailable_storage=list(self.unavailable_storage),
                    missing={k: s for k, s in zip(FIELDS, self.states) if s != "available"})


def check_context(context):
    closed(context, ("mode", "model", "browser", "version", "continuity", "teardown"))
    check(context["mode"] in ("normal", "private", "unverified"))
    check(all(type(context[k]) is bool for k in ("continuity", "teardown")))
    check(all(type(context[k]) is str and 1 <= len(context[k]) <= 80
              for k in ("model", "browser", "version")))


def matches_device_version(plan, version):
    """Keep the displayed version verbatim. Only Android may omit the minor."""
    if type(version) is not str or len(version) > 80:
        return False
    if version == plan["major"]:
        return plan["system"] == "Android"
    return re.fullmatch(plan["major"] + r"\.[0-9]+(?:\.[0-9]+)?", version) is not None


def _status(rows, results, plan, step, context, at, limited, diagnostic):
    slot = plan["slot"]
    expected = plan["start"] if step in "SR" else "private"
    if (context["model"] != plan["model"] or context["browser"] != plan["browser"]
            or not matches_device_version(plan, context["version"])):
        return "configuration_mismatch"
    if context["mode"] != expected:
        return "mode_mismatch"
    if not context["continuity"]:
        return "continuity_lost"
    if (step in "PH" or step == "S" and expected == "private") and not context["teardown"]:
        return "teardown_unverified"
    if limited and not diagnostic:
        return "limited_visibility"
    if step in "RP":
        start = results[slot+"-S"]
        if not start.eligible or start.at is None:
            return "missing_start"
        if rows[slot+"-S"]["context"]["version"] != context["version"]:
            return "configuration_mismatch"
        if at <= start.at:
            return "clock_unresolved"
        if step == "P":
            reload = results[slot+"-R"]
            if reload.at is not None and not start.at < reload.at < at:
                return "clock_unresolved"
            if not MIN_GAP <= at - start.at <= MAX_GAP:
                return "off_window"
    return "accepted"


def strictly_ordered(visits):
    # Compare server times in adjudicated schedule order, including across bookings.
    times = [v.at for v in visits.values() if v.at is not None]
    return all(a < b for a, b in zip(times, times[1:]))


def check_stage(status, issued, attempted):
    """An unknown start is possible only after issue. Withdrawal erases both fields."""
    if status == "withdrawn":
        check(issued is None and attempted is None)
        return
    check(type(issued) is bool and (type(attempted) is bool or attempted is None))
    # Adjudicated exclusions and comparison outcomes also require a delivered visit.
    if status not in ABSENT or status in PROCEDURE_STARTED:
        check(issued and attempted is True)
    elif not issued or status not in AMBIGUOUS:
        check(attempted is False)
    if status == "missed_window":
        check(not issued)
    if status == "expired":
        check(issued)


def disposition(status, *, issued, attempted):
    check(status == "accepted" or status in ABSENT and status != "withdrawn")
    check_stage(status, issued, attempted)
    return dict(status=status, issued=issued, attempted=attempted)


def adjudicate(panel, rows, build, scope, *, diagnostic=False):
    planned = positions(panel)
    closed(rows, planned)
    check(all(type(s) is str and re.fullmatch("[a-f0-9]{64}", s) for s in (build, scope)))
    visits = {}
    for p, (plan, step) in planned.items():
        row = rows[p]
        check(type(row) is dict)
        if row.get("status") == "withdrawn":
            closed(row, ("status",))
            visits[p] = Visit("withdrawn", None, None)
            continue
        keys = ("status", "issued", "attempted")
        if row.get("status") == "accepted":
            keys += ("at", "build", "scope", "context", "consent", "quality", "observation")
        closed(row, keys)
        check_stage(row["status"], row["issued"], row["attempted"])
        if row["status"] in ABSENT:
            check(row["status"] != "missed_window" or step == "P")
            visits[p] = Visit(**row)
            continue
        check(row["status"] == "accepted" and row["build"] == build and row["scope"] == scope)
        at, context, consent = row["at"], row["context"], row["consent"]
        check(type(at) is int and at > 0)
        check_context(context)
        closed(consent, ("accepted", "revision", "androidMajor"))
        check(consent["accepted"] is True and consent["revision"] == "study-v6")
        check(panel == "android" or consent["androidMajor"] is False)
        reading = parse(row["observation"], consent["androidMajor"])
        fields, quality = row["observation"]["fields"], row["quality"]
        limited = validate_quality(quality, "reload" if step == "R" else "fresh",
                                   panel != "android" or step in "PH", fields)
        status = _status(rows, visits, plan, step, context, at, limited, diagnostic)
        if status == "accepted" and not any(reading.values[:8]):
            status = "collection_failed"
        start = visits.get(plan["slot"]+"-S")
        gap = at - start.at if step == "P" and start and start.at else None
        visits[p] = Visit(status, row["issued"], row["attempted"], at,
                          reading if status == "accepted" else None, limited, gap,
                          tuple(fields[k]["status"] for k in FIELDS), quality["phase"],
                          tuple(k for k in sorted(quality["storage"]) if quality["storage"][k] == "unavailable"))
    return visits
