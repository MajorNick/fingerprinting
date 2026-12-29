"""Witnessed offline study operations. Never issues codes, sends data or serves decisions."""
import hashlib
import os
import secrets
import time

from ops import StudyError, require
from ops.records import DAY, INTAKE_LIMIT, is_hex
from ops.roster import ROOT
from study.v5 import coverage, enrollment, evaluate
from . import storage
from .adjudicate import adjudicate
from .intake import snapshot
from .protocol import ACTIONS, CASES, ISSUE, VISIT, baseline, checksum, encode, schedule, template

# SHA-256 of the reviewed lab module in docs/study/v4-safari/release.md.
COLLECTOR = "7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f"
# Local pilot rehearsal assets only. No field deployment has been cleared.
REHEARSAL = "46a606ccfaf33b157593e2c6a50dce836c4b94affeae4084579fb5b0bafb7a4b"
_TICKET = ("digest", "valid_from", "valid_until")
_PAUSES = ("clock", "delivery", "custody", "evidence")
_STOPS = ("custody_broken", "no_consent", "conflict", "altered", "unauthorized", "deletion_failed")
_REFUSALS = (OSError, ValueError, KeyError, TypeError, OverflowError, AttributeError, RuntimeError)


def _policy(study):
    paths = ("ops/v5/protocol.py", "ops/v5/wave.py", "ops/v5/adjudicate.py", "ops/v5/intake.py",
             "ops/v5/storage.py", "ops/records.py", "worker/migrations/0001.sql",
             "worker/edge.ts", "worker/index.ts", "worker/store.ts",
             "study/v5.py", "study/v5_stats.py", "study/qualification.py")
    sources = {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
    return checksum(dict(control=baseline(), sources=sources, plan=schedule(study), bounds=CASES,
                         wrong_limit=None, purpose="diagnostic", window=[300, 1800]))


def _guard(state):
    frozen = None
    if state["preflight"] is not None:
        frozen = checksum({k: state[k] for k in ("wave", "study", "collector", "key_scope",
                                                 "policy", "inventory", "preflight")})
    return dict(wave=state["wave"], generation=state["generation"], phase=state["phase"],
                pending=state["pending"], withdrawn=state["withdrawn"], seal=checksum(state),
                preflight=frozen)


def _witness(paths, guard, action, packet):
    expected = dict(wave=guard.get("wave"), generation=guard.get("generation", 0),
                    seal=guard.get("seal"), preflight=guard.get("preflight"),
                    action=action, packet=packet)
    witness = storage.read(paths.witness)
    source = None
    if action in ("preflight", "close"):
        source = witness.pop("snapshot")
        _matches(source, ("sha256", "captured_at"))
        require(is_hex(source["sha256"]) and type(source["captured_at"]) is int)
    require(encode(witness) == encode(expected))
    return source


def _matches(actual, fields):
    require(type(actual) is dict and actual.keys() == set(fields))


def _attest(packet, *fields):
    _matches(packet, fields)
    require(all(packet[k] is True for k in fields))


def _ticket(state, row, now, *, releasing):
    first, last = row["valid_from"], row["valid_until"]
    max_life = 900 if state["collector"] == COLLECTOR else INTAKE_LIMIT
    require(is_hex(row["digest"]) and type(first) is int and type(last) is int)
    require(0 < first < last <= state["expires"] and last-first <= max_life)
    require(now < last and (not releasing or first <= now))
    if state["collector"] == COLLECTOR:
        require(first >= state["started"])


def _register(packet, now):
    study = packet["study"]
    blank = template(study, "register")
    _matches(packet, blank)
    require(all(packet[k] is True for k in ("encrypted", "independent", "disjoint")))
    is_lab = packet["collector"] == COLLECTOR
    require(is_lab or (study == "pilot" and packet["collector"] == REHEARSAL))
    require(is_hex(packet["key_scope"], 16))
    inventory = packet["inventory"]
    _matches(inventory, blank["inventory"])
    ids = {packet["key_scope"]}
    households = set()
    for slot, row in inventory.items():
        _matches(row, blank["inventory"][slot])
        require(row["permission"] is True and row["matched"] is True)
        for k in ("device", "profile"):
            require(is_hex(row[k], 16) and row[k] not in ids)
            ids.add(row[k])
        require(is_hex(row["household"], 16))
        households.add(row["household"])
    require(not households.intersection(ids))
    cutoff = now + (INTAKE_LIMIT if is_lab else 45*DAY)
    if packet["expires"] is not None:
        require(type(packet["expires"]) is int and now < packet["expires"] <= cutoff)
        cutoff = packet["expires"]
    state = dict(packet, wave=secrets.token_hex(16), generation=0, policy=_policy(study),
                 started=now, last=now, expires=cutoff, phase="enrollment", paused=False,
                 pending=False, withdrawn=[], issues={}, sequence=0, preflight=None, closed=None)
    provisioned = state.pop("provisioned")
    require(type(provisioned) is dict)
    if provisioned:
        require(study == "pilot" and not is_lab)
        plan = {p["visit"]: p for p in schedule(study)}
        _matches(provisioned, plan)
        for v, ticket in provisioned.items():
            _matches(ticket, _TICKET)
            _ticket(state, ticket, now, releasing=False)
            unit = inventory[plan[v]["slot"]]
            state["issues"][v] = dict(ticket, device=unit["device"], profile=unit["profile"],
                                      released=None, sequence=None)
        _distinct(state)
    return state


def _distinct(state):
    require(len({t["digest"] for t in state["issues"].values()}) == len(state["issues"]))


def _issue(state, packet, now):
    _matches(packet, ("issues",))
    during_start = state["phase"] == "enrollment"
    if not during_start:
        require(state["phase"] == "queries" and now > state["preflight"]["at"])
    requests = packet["issues"]
    require(type(requests) is dict and requests)
    order = {p["visit"]: p for p in schedule(state["study"])}
    require(requests.keys() <= order.keys())
    for v, p in order.items():
        if v not in requests:
            continue
        require((p["case"] == "anchor") == during_start)
        if p["step"]:
            cut = state["preflight"]
            key = p["slot"]+"-0"
            start = (cut["records"][key]["received_at"] if key in cut["records"]
                     else cut["packet"]["visits"][key]["at"])
            require(type(start) is int and now <= start + 1800)
        ticket = requests[v]
        _matches(ticket, ISSUE)
        _ticket(state, ticket, now, releasing=True)
        unit = state["inventory"][p["slot"]]
        require(all(ticket[k] == unit[k] for k in ("device", "profile")))
        earlier = state["issues"].get(v)
        if earlier:
            require(earlier["released"] is None and all(earlier[k] == ticket[k] for k in ISSUE))
        state["sequence"] += 1
        state["issues"][v] = dict(ticket, released=now, sequence=state["sequence"])
    _distinct(state)


def _anchors_unchanged(state, packet, records):
    saved = state["preflight"]
    for key, expected in saved["packet"]["visits"].items():
        require(encode(packet["visits"][key]) == encode(expected))
        require(encode(records.get(key)) == encode(saved["records"].get(key)))
        require(encode(state["issues"].get(key)) == encode(saved["bindings"].get(key)))


def _readout(paths, state, packet, now, source, *, initial):
    require(state["phase"] == ("enrollment" if initial else "queries"))
    require((state["preflight"] is None) == initial and state["closed"] is None)
    require(packet["scoped"] is True and packet["collector"] == state["collector"]
            and packet["key_scope"] == state["key_scope"])
    captured = source["captured_at"]
    require(state["last"] <= captured <= now)
    records = snapshot(paths.intake, state["issues"], now, digest=source["sha256"])
    rows = adjudicate(state, packet, records, now)
    # An old export never gains authority as an unused ticket ages. The
    # independently checked source cut must already establish nonredemption.
    for key, row in packet["visits"].items():
        if key in records:
            require(records[key]["received_at"] <= captured)
        elif key in state["issues"]:
            require(state["issues"][key]["valid_until"] <= captured)
    # Seal the canonical content and acquisition time. The binary digest is
    # consumed with the witness so no obsolete copy survives a withdrawal.
    cut = dict(at=now, captured_at=captured, records=records, packet=packet)
    if initial:
        starts = packet["visits"]
        require(all(k in starts or t["released"] is None for k, t in state["issues"].items()))
        gallery = enrollment(rows)
        state["preflight"] = dict(cut, bindings=dict(state["issues"]))
        state["phase"] = "queries" if gallery["can_continue"] else "stopped"
        return dict(enrollment=gallery, **coverage(rows))
    _anchors_unchanged(state, packet, records)
    state["closed"] = cut
    state["phase"] = "closed"
    return {}


def _verify(state, packet):
    _attest(packet, "independent_review")
    require(state["phase"] == "closed")
    closed = state["closed"]
    _anchors_unchanged(state, closed["packet"], closed["records"])
    rows = adjudicate(state, closed["packet"], closed["records"], closed["at"])
    result = evaluate(rows)
    state["phase"] = "reviewed"
    inv = state["inventory"]
    clustered = len({x["household"] for x in inv.values()}) < len(inv)
    return dict(result, clustered=clustered, review_next_stage=(
        state["collector"] == COLLECTOR and not clustered
        and result["decision"]["stage"] == "review_only"))
def _status(state):
    source = "synthetic" if state["collector"] == REHEARSAL else "witnessed_diagnostic"
    return dict(phase=state["phase"], source=source, paused=state["paused"], pending=state["pending"],
                removed_slots=len(state["withdrawn"]), qualification="blocked")


def _load(paths):
    paths.intact()
    guard = storage.read(paths.guard)
    state = storage.read(paths.state)
    require(encode(guard) == encode(_guard(state)))
    return state, guard


def _erase(paths, successor=None):
    # The independent marker outlives a damaged guard and a torn publication.
    # A partial cleanup never leaves an earlier version eligible for review.
    paths.mark_removal()
    try:
        abandoned = paths.guard.with_suffix(".next")
        if os.path.lexists(abandoned):
            storage.remove(abandoned)
        storage.publish(paths.guard, dict(phase="deleting", pending=True), barrier=True)
        paths.discard(all_data=successor is None)
        if successor is None:
            tombstone = dict(phase="retired", generation=secrets.randbits(63)+1, pending=True)
            storage.publish(paths.guard, tombstone)
        else:
            paths.commit(successor, _guard(successor))
    except _REFUSALS:
        # No trustworthy successor exists. Even when one path is unsafe,
        # attempt every remaining deletion, leaving the stop marker in place.
        paths.discard(all_data=True)
        raise
    storage.remove(paths.pending)


def _retire(paths):
    _erase(paths)
    return dict(phase="retired", pending=True, qualification="blocked")


def _retired(paths, guard, action, packet):
    _matches(guard, ("phase", "generation", "pending"))
    require(type(guard["pending"]) is bool and type(guard["generation"]) is int)
    require(not any(paths.state.parent.iterdir()))
    paths.intact()
    if action == "confirm":
        require(guard["pending"])
        _attest(packet, "source_removed", "copies_removed", "restore_checked")
        _witness(paths, guard, action, packet)
        storage.remove(paths.witness)
        storage.publish(paths.guard, dict(guard, pending=False))
    else:
        require(action == "status" and not packet)
    return dict(phase="retired", pending=action != "confirm" and guard["pending"],
                qualification="blocked")


def _withdraw(paths, packet, now):
    _matches(packet, ("slot",))
    slot = packet["slot"]
    require(type(slot) is str and slot in (
        {f"T{i}{letter}" for i in range(1, 5) for letter in "ABC"} |
        {f"P{i:02}" for i in range(1, 61)}))
    try:
        state, _ = _load(paths)
        plan = schedule(state["study"])
        require(state["policy"] == _policy(state["study"]) and 0 < now < state["expires"])
    except _REFUSALS:
        return _retire(paths)
    subset = [p for p in plan if p["slot"] == slot]
    require(subset)
    repeated = slot in state["withdrawn"]
    if not repeated:
        state["withdrawn"].append(slot)
        del state["inventory"][slot]
    for p in subset:
        v = p["visit"]
        state["issues"].pop(v, None)
        for cut in (state["preflight"], state["closed"]):
            if cut is None:
                continue
            cut.get("bindings", {}).pop(v, None)
            cut["records"].pop(v, None)
            if v in cut["packet"]["visits"]:
                cut["packet"]["visits"][v] = dict(dict.fromkeys(VISIT), outcome="withdrawn")
    if any(p["case"] == "anchor" for p in subset):
        state["phase"] = "stopped"
    elif state["phase"] == "reviewed" and not repeated:
        state["phase"] = "closed"
    state.update(pending=True, paused=True, last=max(now, state["last"]),
                 generation=state["generation"]+1)
    _erase(paths, state)
    return _status(state)


def _transition(paths, state, action, packet, now, source):
    if action == "confirm":
        require(state["pending"])
        _attest(packet, "source_removed", "copies_removed", "restore_checked")
        state["pending"] = False
    elif action == "pause":
        _matches(packet, ("reason",))
        require(packet["reason"] in (*_PAUSES, *_STOPS))
        state["paused"] = True
        if packet["reason"] in _STOPS:
            state["phase"] = "stopped"
    else:
        require(not state["pending"] and state["phase"] != "stopped")
        if action == "resume":
            require(state["paused"])
            _attest(packet, "reconciled", "custody", "clock")
            state["paused"] = False
        else:
            require(not state["paused"])
            if action == "verify":
                require(now < state["started"]+42*DAY)
                return _verify(state, packet)
            require(now < state["started"]+37*DAY)
            if action == "issue":
                _issue(state, packet, now)
            else:
                require(action in ("preflight", "close"))
                return _readout(paths, state, packet, now, source, initial=action == "preflight")
    return {}


def _operate(paths, action, packet):
    require(action in (*ACTIONS, "status") and type(packet) is dict)
    if action == "retire":
        require(not packet)
        return _retire(paths)
    if action == "withdraw":
        try:
            now = int(time.time())
        except _REFUSALS:
            now = 0
        return _withdraw(paths, packet, now)
    if os.path.lexists(paths.pending):
        _retire(paths)
        raise StudyError("Interrupted removal")
    guard = storage.read(paths.guard) if os.path.lexists(paths.guard) else {}
    if guard.get("phase") == "deleting":
        _retire(paths)
        raise StudyError("Interrupted removal")
    now = int(time.time())
    require(now > 0)
    if action == "register":
        require(paths.pristine())
        _witness(paths, {}, action, packet)
        state = _register(packet, now)
        result = {}
    else:
        if guard["phase"] == "retired":
            return _retired(paths, guard, action, packet)
        state, guard = _load(paths)
        if now >= state["expires"]:
            _retire(paths)
            raise StudyError("Expired wave")
        require(state["last"] <= now or action == "pause")
        require(state["policy"] == _policy(state["study"]))
        if action not in ("preflight", "close", "pause"):
            require(not os.path.lexists(paths.intake))
        if action == "status":
            require(not packet)
            return _status(state)
        source = None if action == "pause" else _witness(paths, guard, action, packet)
        result = _transition(paths, state, action, packet, now, source)
    state.update(last=max(now, state["last"]), generation=state["generation"]+1)
    paths.commit(state, _guard(state), consumed=action in ("preflight", "close"))
    return dict(_status(state), **result)


def operate(action: str, packet: dict) -> dict:
    """No caller-supplied paths or clock. Suppress all private input on error."""
    try:
        body = storage.decode(encode(packet))
        with storage.locked() as paths:
            return _operate(paths, action, body)
    except _REFUSALS:
        raise StudyError("Study operation unavailable") from None
