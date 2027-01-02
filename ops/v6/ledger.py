"""Local state machine for one sequential panel. No network, cloud CLI or automatic retries."""
from hashlib import sha256
import re
import secrets
import select
import time

from ops import require
from ops.records import is_hex
from ops.roster import ROOT
from ops.v5.storage import decode, publish
from study.v6 import limits
from study.v6.types import STORAGE, closed
from . import intake, procedure, storage, timing
from .adjudicate import (AMBIGUOUS, PROCEDURE_STARTED, adjudicate, check_context, disposition,
                         matches_device_version, strictly_ordered)
from .protocol import digest, manifest, policy

ACTIONS = ("prepare", "verify-intake", "begin", "unavailable", "issue", "sql", "verify-issue", "reveal", "bindings",
           "uncertain", "reconcile", "check-window", "skip", "import-booking", "verify-cleanup", "status",
           "checkpoint", "freeze-gallery", "close", "evaluate", "withdraw", "browser-cleanup", "recover",
           "retire", "pause", "resume")
TERMINATING = ("retiring", "withdrawing", "restoring")
EXAMPLE = "fieldbook-v6.example.workers.dev"


class ReceiptMismatch(ValueError):
    """The confirmation was received and may no longer be classified as lost."""


def _release(host):
    require(host not in (EXAMPLE, "fieldbook-q7.nika-tchighladze.workers.dev"))
    require(re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.){2}workers\.dev", host))
    release = decode((ROOT/"dist-v6/release.json").read_bytes())
    closed(release, ("host", "schema", "build", "sha256"))
    module = (ROOT/"dist-v6/module/worker.mjs").read_bytes()
    schema = sha256((ROOT/"worker/v6/migrations/0001.sql").read_bytes()).hexdigest()
    require(release["host"] == host and release["schema"] == schema and is_hex(release["build"])
            and release["sha256"] == sha256(module).hexdigest() and host.encode() in module)
    stamp = release["build"].encode()
    require(stamp in module and sha256(module.replace(stamp, b"FIELDBOOK_V6_RELEASE_ID")
                                       + b"\n" + schema.encode()).hexdigest() == release["build"])
    return release


def _prepare(packet, now, mock_release):
    fields = ("panel", "origin", "authorized", "encrypted", "dedicated", "deadline")
    closed(packet, fields if mock_release is not None else (*fields, "operation", "choices"))
    panel = packet["panel"]
    require(packet["encrypted"] is True and packet["dedicated"] is True)
    require(type(packet["origin"]) is str and packet["origin"].startswith("https://"))
    host = packet["origin"][8:]
    if mock_release is not None:
        require(host == EXAMPLE and packet["authorized"] is False and is_hex(mock_release))
        release = dict(host=host, build=mock_release, sha256="synthetic", schema="synthetic")
    else:
        require(packet["authorized"] is True)
        release = _release(host)
    deadline = packet["deadline"] if packet["deadline"] is not None else now+172800
    require(type(deadline) is int and now < deadline <= now+172800)
    plan = manifest(panel)
    source = "synthetic" if mock_release is not None else "supervised"
    proc = procedure.register(plan, "v6-"+secrets.token_hex(8), source,
                              packet.get("operation", "synthetic"), packet.get("choices", "synthetic"))
    state = dict(panel=panel, source=source, procedure=proc, registration=proc["digest"],
                 wave=secrets.token_hex(16), key=secrets.token_hex(32), nonce=secrets.token_hex(16),
                 release=release, policy=policy(panel), schedule=plan["schedule"], planned=plan["positions"],
                 started=now, deadline=deadline, phase="setup", cursor=0, bookings={}, issues=[], records={},
                 classes={}, code=None, gallery=None, closed=None, pause=None, interrupted=False,
                 checkpoint=None, declared_incomplete=False, installation=None, binding=None,
                 cycle=None, deletion_due=False, marker_cleanup_unverified=False,
                 withdrawal_cleanup="not_required")
    return state


def _current(state):
    return state["schedule"][state["cursor"]] if state["cursor"] < len(state["schedule"]) else None


def _next(state):
    plan = _current(state)
    if plan:
        return next((plan["slot"]+"-"+step for step in plan["visits"]
                     if plan["slot"]+"-"+step not in state["records"]), None)
    return None


def _policy_matches(state):
    # A missing or malformed schedule must block collection but still allow status and removal.
    try:
        return state["policy"] == policy(state["panel"]) and procedure.matches(state)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _checkpoint_status(state, now, *, valid=None):
    """Only disclose aggregate availability at settled Android booking boundaries."""
    if state["panel"] != "android":
        return dict(checkpoint_due=False, checkpoint_bookings=None)
    checkpoint = state["checkpoint"]
    diagnostics = bool(checkpoint and checkpoint.get("diagnostics_only") and not state["interrupted"])
    summary = dict(availability="pending", checkpoint_due=False, checkpoint_bookings=None,
                   finalized_positions=None, strict_core_comparable=None, strict_enhanced_comparable=None,
                   max_possible_enhanced=None, primary_still_possible=None, diagnostics_only=diagnostics)
    if state["phase"] not in ("idle", "closed", "evaluated") or state["deletion_due"] or intake.pending(state):
        return summary
    if _marker_unknown(state) or state["interrupted"] or now >= state["deadline"] or state["declared_incomplete"]:
        return dict(summary, availability="stopped", primary_still_possible=False)
    if state["cursor"] < 2:
        return summary
    if not (valid if valid is not None else _policy_matches(state)):
        return dict(summary, availability="policy_changed")

    # Pad the fixed suffix solely for the adjudicator. Only the settled prefix
    # counts as finalized, including skips and whole unavailable bookings.
    planned = state["planned"]
    finalized = sum(len(r["visits"]) for r in state["schedule"][:state["cursor"]])
    rows = {p: state["records"][p] if i < finalized else disposition("not_attempted", issued=False, attempted=False)
            for i, p in enumerate(planned)}
    args = (state["panel"], rows, state["release"]["build"], state["binding"])
    if checkpoint is None:
        visits = adjudicate(*args, diagnostic=True)
        completed = sum("cleared" in state["bookings"][r["slot"]] and
                        all(visits[r["slot"]+"-"+step].status == "accepted" for step in "SRP")
                        for r in state["schedule"][:2])
    else:
        completed = checkpoint["completed"]
    strict = adjudicate(*args)
    core = [v.reading for v in strict.values() if v.reading and v.reading.complete]
    enhanced = sum(r.major is not None for r in core)
    maximum = enhanced + len(planned) - finalized
    possible = maximum == len(planned) and strictly_ordered(strict)
    due = (state["phase"] == "idle" and not state["pause"] and _current(state) is not None
           and (checkpoint is None or not possible and not diagnostics))
    return dict(summary, availability="ready", checkpoint_due=due, checkpoint_bookings=completed,
                finalized_positions=finalized, strict_core_comparable=len(core),
                strict_enhanced_comparable=enhanced, max_possible_enhanced=maximum,
                primary_still_possible=possible)


def _checkpoint(state, packet, now):
    summary = _checkpoint_status(state, now)
    require(summary["checkpoint_due"] and summary["checkpoint_bookings"])
    first = state["checkpoint"] is None
    fields = ["verified"] if first else []
    if not summary["primary_still_possible"]:
        fields.append("diagnostics_only")
    closed(packet, fields)
    require(all(value is True for value in packet.values()))
    if first:
        state["checkpoint"] = dict(at=now, bookings=digest(state["bookings"]),
                                   completed=summary["checkpoint_bookings"])
    if packet.get("diagnostics_only"):
        state["checkpoint"]["diagnostics_only"] = dict(at=now, finalized_positions=summary["finalized_positions"])


def _marker_unknown(state):
    # Older policies lack this panel-wide proof. Keep deletion and retirement available.
    return (state.get("marker_cleanup_unverified") is not False
            or state.get("withdrawal_cleanup") not in ("not_required", "removed", "closed"))


def _observe(home, state, now, *, track_booking=True):
    # Keep the latest operator clock across processes. Reading status or a code
    # must not invalidate a pending audit, advance its freshness bound or erase SQL.
    latest = timing.latest(state)
    if state.get("deadline_reached"):
        return
    if max(now, latest) >= state["deadline"]:
        # Commit before dispatch, even if this command will be refused.
        state["deadline_reached"] = True
        state.pop("last_observed", None)
        state.pop("retention_floor", None)
    elif (track_booking and now > latest and state["phase"] in ("booking", "issued", "ready", "uncertain")
          and not state["interrupted"] and _next(state)):
        state["last_observed"] = now
    else:
        return
    storage.commit(home, state, preserve_sql=True)


def _status(state, now):
    phase = state["phase"]
    as_of = max(now, timing.latest(state))
    expired = as_of >= state["deadline"]
    window = timing.window(state, now)
    ticket_remaining = None
    if phase in ("issued", "ready", "uncertain"):
        ticket_remaining = max(0, state["issues"][-1]["ticket"]["valid_until"] - as_of)
    recovery = []
    marker_unknown = _marker_unknown(state)
    valid = _policy_matches(state)
    checkpoint = _checkpoint_status(state, as_of, valid=valid)
    if phase == "setup" and valid and not expired and not marker_unknown:
        recovery.append("Audit the empty dedicated intake and run verify-intake before starting.")
    if phase in ("cleanup", *TERMINATING):
        recovery.append("Run scoped sql --kind cleanup, then a fresh audit and verify-cleanup for five zeros.")
    revoking = phase in ("issued", "ready", "uncertain") and state["issues"][-1].get("revoking")
    if revoking:
        recovery.append("Revocation pending. Run the scoped revoke, audit again and reconcile any winning receipt.")
    if phase == "uncertain":
        if state["issues"][-1].get("receipt_mismatch"):
            recovery.append("Receipt mismatch. Compare the displayed receipt with a fresh audit or stop. Do not mark lost.")
        else:
            recovery.append("Stop measurement. Audit and reconcile the redemption, or revoke and audit non-use.")
    if expired:
        recovery.append("Expired. Stop, retire and verify scoped removal. Never resume.")
    if state.get("withdrawal_cleanup") == "pending" and not expired and phase != "retiring":
        recovery.append("After withdrawal, record marker cleanup, context closure and catalog return "
                        "with browser-cleanup. If unverifiable, retire without analysis.")
    elif marker_unknown:
        if phase != "retiring":
            recovery.append("Unverified marker cleanup. Stop collection and retire without analysis.")
    elif state["pause"] and state["interrupted"]:
        recovery.append("Withdrawal. Settle the active booking, skip remaining visits, import and clear. Do not resume.")
    elif state["pause"]:
        recovery.append("Paused. Reconcile, skip remaining visits, import and clear before resume or incomplete close.")
    if not valid:
        recovery.append("The study policy or registered procedure changed. Stop and retire.")
    if checkpoint["checkpoint_due"]:
        if not checkpoint["checkpoint_bookings"]:
            recovery.append("Neither booking demonstrated the full visit flow. Close incomplete or retire.")
        elif not checkpoint["primary_still_possible"]:
            recovery.append("Full comparison impossible. Close incomplete or run checkpoint to continue "
                            "for diagnostics only. Keep all 48 positions. Never repeat a measurement.")
        else:
            recovery.append("Verify consent, storage, native mode, receipts, cleanup and catalog return. Run checkpoint.")
    if state["interrupted"] and phase == "idle" and valid and not marker_unknown and not expired:
        recovery.append("Collection ended. Close incomplete for a partial review or retire.")
    stopped = not valid or marker_unknown or expired or checkpoint.get("availability") == "stopped"
    position = None if stopped else _next(state)
    blocked = bool(recovery) or ticket_remaining == 0
    if not expired and ticket_remaining == 0:
        recovery.append("Expired ticket. Check delivery, revoke if unused, then audit and reconcile.")
    elif not blocked:
        blocked, guidance = timing.guidance(window, position, phase)
        if now < as_of and phase in ("booking", "issued", "ready", "uncertain"):
            blocked = True
            recovery.append("Local clock moved backwards. Verify clock agreement before new invitations.")
        if guidance:
            recovery.append(guidance)
        if not blocked and phase == "issued":
            recovery.append("Use the saved issue statement, audit, then verify-issue before reveal.")
        elif not blocked and phase == "ready":
            recovery.append("After entry, audit then reconcile. Use uncertain immediately for any lost delivery.")
    return dict(panel=state["panel"], source=state["source"], phase=phase, next=position,
                procedure=procedure.summary(state["procedure"]) if valid else None,
                withdrawal_cleanup=state.get("withdrawal_cleanup"),
                return_window=window, ticket_remaining_seconds=ticket_remaining,
                retention_remaining_seconds=max(0, state["deadline"]-as_of),
                planned=len(state["planned"]), reconciled=len(state["records"]),
                finished_bookings=state["cursor"], expired=expired, blocked=blocked,
                recovery=recovery, deadline=state["deadline"], **checkpoint,
                gallery_frozen=state["gallery"] is not None, paused=state["pause"] is not None,
                outstanding=len(intake.pending(state)), **limits())


def _pause_on_restriction(state):
    restricted = {p.split("-")[0] for p, row in state["records"].items()
                  if row["status"] == "private_unavailable"}
    if len(restricted) >= 2 and len(restricted) > state.get("reviewed_restrictions", 0):
        state["pause"] = "private_unavailable"
        state["reviewed_restrictions"] = len(restricted)


def _start(state, packet, now, unavailable):
    plan = _current(state)
    require(state["phase"] == "idle" and plan and packet.get("slot") == plan["slot"])
    require(plan["visits"] != "H" or state["gallery"] is not None)
    require(not state["interrupted"] and not intake.pending(state))
    require(not _marker_unknown(state))
    slot = plan["slot"]
    if unavailable:
        closed(packet, ("slot", "reason", "catalog", "actual"))
        reason = packet["reason"]
        require(packet["catalog"] is True and reason in ("unavailable_configuration", "private_unavailable",
                                                        "launch_failed", "declined"))
        actual = packet["actual"]
        if actual is not None:
            closed(actual, ("model", "browser", "version"))
            require(all(type(v) is str and 0 < len(v) <= 80 for v in actual.values()))
        state["bookings"][slot] = dict(packet, at=now)
        for step in plan["visits"]:
            state["records"][slot+"-"+step] = disposition(reason, issued=False, attempted=False)
        state["cursor"] += 1
        _pause_on_restriction(state)
        return
    checks = ("no_sim", "persistence_off", "sharing_off", "native", "private_closed", "origin_verified")
    closed(packet, ("slot", "model", "browser", "version", "launch_failures", *checks))
    require(all(packet[k] is True for k in checks) and packet["model"] == plan["model"]
            and packet["browser"] == plan["browser"] and matches_device_version(plan, packet["version"]))
    require(type(packet["launch_failures"]) is list and all(f in ("launch", "navigation", "allocation")
            for f in packet["launch_failures"]))
    state["bookings"][slot] = dict(packet, at=now)
    state["phase"] = "booking"


def _issue(state, now):
    p = _next(state)
    require(state["phase"] == "booking" and p)
    slot, step = p.split("-")
    if step in "RP":
        require(state["records"][slot+"-S"]["status"] == "accepted")
        prior = [i for i in intake.pending(state) if i["state"] == "accepted"]
        mode = _current(state)["start"]
        require(all(i["context"]["continuity"] and i["context"]["mode"] == mode for i in prior))
        if mode == "private":
            require(all(i["context"]["teardown"] for i in prior if i["position"].endswith("-S")))
        require(all(state["records"].get(slot+"-"+s, {}).get("status") not in
                    ("interrupted", "continuity_lost", "withdrawn") for s in "SR"))
    timing.invitation_limit(state, p, now)
    intake.issue(state, p, now)
    state["phase"] = "issued"


def _audit_booking(state, snapshot, now):
    verified = intake.audit(state, snapshot, now)
    if "return_clock" in state:
        state["return_clock"]["audit"] = snapshot["at"]
    return verified


def _non_delivery(state, packet, item):
    """Revocation establishes non-delivery. Only the operator can resolve an ambiguous start."""
    status, snapshot = packet["status"], packet["snapshot"]
    verified = state["phase"] != "issued"
    if status == "expired_unused":
        closed(packet, ("status", "snapshot", "not_started"))
        require(packet["not_started"] is True and snapshot["at"] >= item["ticket"]["valid_until"]
                and state["phase"] != "uncertain")
        return False
    if status == "expired":
        require(snapshot["at"] >= item["ticket"]["valid_until"])
    if verified and status in AMBIGUOUS:
        closed(packet, ("status", "snapshot", "attempted"))
        return packet["attempted"]
    require(verified or status not in PROCEDURE_STARTED)
    if status == "storage_rejected" and "storage_stop" in packet:
        closed(packet, ("status", "snapshot", "storage_stop"))
        stop = packet["storage_stop"]
        closed(stop, ("reason", "checks"))
        labels = stop["checks"]
        require(stop["reason"] in ("unavailable", "unexpected", "marker", "unverified")
                and type(labels) is list and all(label in STORAGE for label in labels)
                and len(set(labels)) == len(labels) and (labels or stop["reason"] == "unverified"))
        p = item["position"]
        booking = state["bookings"][p.split("-")[0]]
        booking.setdefault("storage_stops", {})[p] = stop
    else:
        closed(packet, ("status", "snapshot"))
    return status in PROCEDURE_STARTED


def _reconcile(state, packet, now):
    require(state["phase"] in ("issued", "ready", "uncertain"))
    item = state["issues"][-1]
    ticket, p = item["ticket"], item["position"]
    require(p == _next(state))
    snapshot = packet["snapshot"]
    match = _audit_booking(state, snapshot, now)[ticket["digest"]]
    status = packet["status"]
    if item.get("receipt_mismatch"):
        require(status == "accepted" and packet.get("delivery") == "confirmed")
    if status == "accepted":
        attempted = True
        closed(packet, ("status", "snapshot", "context", "receipt", "delivery"))
        require("record" in match and state["phase"] in ("ready", "uncertain"))
        context = packet["context"]
        check_context(context)
        booking = state["bookings"][p.split("-")[0]]
        require(all(context[k] == booking[k] for k in ("model", "browser", "version")))
        if packet["delivery"] == "lost":
            require(packet["receipt"] is None and state["phase"] == "uncertain")
        else:
            require(packet["delivery"] == "confirmed")
            if packet["receipt"] != match["receipt"]:
                raise ReceiptMismatch("Receipt mismatch")
        require(all(i.get("receipt") != match["receipt"] for i in state["issues"]))
        if p.endswith("-S") and not state["interrupted"]:
            state["return_clock"] = dict(start=match["record"]["at"], audit=snapshot["at"])
        elif p.endswith("-R") and "return_clock" in state:
            clock = state["return_clock"]
            clock["after_reload"] = match["record"]["at"] - clock["start"] + 1
        item.update(state="accepted", receipt=match["receipt"], seal=digest(match["record"]),
                    context=context, delivery=packet["delivery"])
    else:
        require("record" not in match and match["revoked_at"] is not None)
        attempted = _non_delivery(state, packet, item)
        item.update(state="expired_unused" if status == "expired_unused" else "revoked",
                    revoked_at=match["revoked_at"])
    if p.endswith("-P"):
        state.pop("return_clock", None)
        # A P ticket's full 900-second lifetime exceeds the return window.
        if status == "expired_unused":
            status = "expired"
    if status != "expired_unused":
        state["records"][p] = disposition(status, issued=True, attempted=attempted)
    item.pop("revoking", None)
    state.update(phase="booking", code=None, deletion_due=True)


def _import(state, packet, now):
    require(state["phase"] == "booking" and _next(state) is None)
    closed(packet, ("snapshot", "catalog", "contexts_closed", "marker_cleanup"))
    require(packet["catalog"] is True and packet["contexts_closed"] is True
            and packet["marker_cleanup"] in ("removed", "closed", "unverified"))
    source = intake.audit(state, packet["snapshot"], now)
    plan = _current(state)
    slot = plan["slot"]
    for item in intake.pending(state):
        p = item["position"]
        require(p.startswith(slot+"-") and item["state"] in ("accepted", "expired_unused", "revoked"))
        if item["state"] == "accepted":
            record = source[item["ticket"]["digest"]]["record"]
            state["records"][p].update(intake.remask(state, record), context=item["context"])
    booking = state["bookings"][slot]
    booking.update(catalog=True, contexts_closed=True, marker_cleanup=packet["marker_cleanup"],
                   imported=digest({s:state["records"][slot+"-"+s] for s in plan["visits"]}))
    # Withdrawal erases the booking. A database audit cannot establish browser cleanup.
    if packet["marker_cleanup"] == "unverified":
        state["marker_cleanup_unverified"] = True
    _pause_on_restriction(state)
    state["phase"] = "cleanup"


def _gallery(state):
    anchors = [p for p in state["planned"] if p.endswith("-S")]
    require(len(anchors) == 15 and all(p in state["records"] for p in anchors))
    return dict(members={p: dict(status=state["records"][p]["status"], seal=digest(state["records"][p]))
                         for p in anchors}, inputs=digest({p:r for p,r in state["records"].items()
                                                         if not p.endswith("-H")}))


def _seal(state):
    return digest({k: state[k] for k in ("wave", "source", "policy", "release", "schedule", "planned",
                                         "procedure", "registration",
                                         "gallery", "issues", "bookings", "records", "binding", "installation",
                                         "checkpoint", "declared_incomplete", "marker_cleanup_unverified",
                                         "withdrawal_cleanup")})


def _close(state, packet):
    closed(packet, ("incomplete",))
    require(state["phase"] == "idle" and type(packet["incomplete"]) is bool and not intake.pending(state))
    require(packet["incomplete"] or (not state["interrupted"] and _current(state) is None))
    for p in state["planned"]:
        state["records"].setdefault(p, disposition("not_attempted", issued=False, attempted=False))
    if state["gallery"] and not state["interrupted"]:
        require(state["gallery"] == _gallery(state))
    require(not _marker_unknown(state))
    require(not state["pause"] or packet["incomplete"])
    state.update(pause=None, declared_incomplete=packet["incomplete"])
    state.update(phase="closed", closed=_seal(state))


def _report(home, state):
    from study.v6.diagnostics import diagnose
    from study.v6.evaluate import evaluate
    require(not _marker_unknown(state) and _policy_matches(state))
    require(state["phase"] in ("closed", "evaluated") and _seal(state) == state["closed"])
    inputs = state["records"], state["release"]["build"], state["binding"]
    result = evaluate(state["panel"], *inputs, source=state["source"])
    # Operator-only context is joined after scoring. Never copy tag maps, receipts or timestamps.
    review = {}
    for slot, booking in state["bookings"].items():
        actual = booking.get("actual", booking) or {}
        start = state["records"].get(slot+"-S", {}).get("at")
        end = state["records"].get(slot+"-P", {}).get("at")
        review[slot] = dict(actual_version=actual.get("version"), reason=booking.get("reason"),
                            marker_cleanup=booking.get("marker_cleanup"), cleared="cleared" in booking,
                            storage_stops=booking.get("storage_stops", {}),
                            launch_failures=booking.get("launch_failures", []),
                            elapsed_seconds=end-start if end and start else None)
    result["booking_review"] = review
    result["procedure"] = state["procedure"]
    result["withdrawal_cleanup"] = state["withdrawal_cleanup"]
    incomplete = state["interrupted"] or state["declared_incomplete"]
    if incomplete:
        recommendation = "inconclusive" if state["source"] == "supervised" else result["recommendation"]
        result.update(complete=False, recommendation=recommendation)
        if "decision" in result:
            result["decision"].update(recommendation=recommendation,
                                      illustration="inconclusive" if state["source"] == "synthetic" else None)
            result["decision"]["reasons"].append("interrupted" if state["interrupted"] else "declared_incomplete")
    # The primary decision is final. Reuse the same sealed input for a separate private report.
    if state["panel"] == "android":
        extra = diagnose(*inputs, source=state["source"], incomplete=incomplete)
        extra["procedure"] = state["procedure"]
        publish(home/"diagnostics.json", extra)
    publish(home/"analysis.json", result)
    state["phase"] = "evaluated"
    return dict(complete=result["complete"], recommendation=result["recommendation"])


def _display(state, action, since, until):
    # Never return the key, nonce or code through stdout, exceptions, arguments or a URL.
    if action == "reveal":
        text = state["code"]
    else:
        require(state["phase"] == "idle" and not state["issues"] and state["key"])
        text = "V6_KEY  " + state["key"] + "\nV6_NONCE  " + state["nonce"]
    with open("/dev/tty", "w", encoding="utf8") as terminal, open("/dev/tty", encoding="utf8") as prompt:
        now = time.time()
        require(terminal.isatty() and since <= now < until)
        timeout = min(45, until-now)
        try:
            terminal.write("\x1b[?1049h\x1b[2J\x1b[H" + text + "\nPress Enter to hide.\n")
            terminal.flush()
            if select.select([prompt], [], [], timeout)[0]:
                prompt.readline()
        finally:
            terminal.write("\x1b[2J\x1b[?1049l")
            terminal.flush()


def operate(home, action, packet, *, now=None, mock_release=None):
    """Every call opens, locks and checks the last durable generation before taking a step."""
    from . import cleanup
    require(action in ACTIONS and type(packet) is dict)
    live_clock = now is None
    now = int(time.time()) if live_clock else now
    require(type(now) is int and now > 0)
    result = {}
    with storage.locked(home):
        if action == "prepare":
            require(not any(home.iterdir()))
            state = _prepare(packet, now, mock_release)
        else:
            state = storage.load(home)
            if state is None:
                require(action in ("status", "retire") and not packet)
                if action == "retire":
                    storage.discard(home)
                return dict(retired=True, **limits())
            track_booking = action in ("status", "issue", "reveal", "sql")
            _observe(home, state, now, track_booking=track_booking)
            if track_booking:
                closed(packet, ("kind",) if action == "sql" else ())
            if action == "status":
                return _status(state, now)
            require(now >= state["updated"] or action in ("withdraw", "retire"))
            if now >= state.get("retention_floor", 0):
                state.pop("retention_floor", None)
            if state["phase"] == "setup":
                if action == "retire":
                    closed(packet, ())
                    require(not state["issues"])
                    storage.discard(home)
                    return dict(retired=True, **limits())
                require(action == "verify-intake" or action == "sql" and packet.get("kind") == "audit")
            removing = action in ("retire", "withdraw", "recover", "verify-cleanup", "browser-cleanup") or (
                action == "sql" and packet.get("kind") in ("cleanup", "audit", "revoke"))
            if not removing:
                require(state["deadline"] > max(now, timing.latest(state)) and _policy_matches(state))
                require(state["phase"] not in TERMINATING)
                if action not in ("uncertain", "reconcile", "skip", "import-booking"):
                    require(not _marker_unknown(state) and (not state["pause"] or action in ("resume", "close")))
            if (action in ("begin", "unavailable", "freeze-gallery") and state["panel"] == "android"
                    and state["cursor"] >= 2):
                checkpoint = _checkpoint_status(state, now)
                require(checkpoint["availability"] == "ready" and not checkpoint["checkpoint_due"])
            if action in ("reveal", "bindings"):
                until = state["deadline"]
                if action == "reveal":
                    require(state["phase"] == "ready" and state["code"])
                    item = state["issues"][-1]
                    until = min(item["ticket"]["valid_until"],
                                timing.invitation_limit(state, item["position"], now, reveal=True))
                    require(now < until)
                else:
                    closed(packet, ())
                _display(state, action, now, until)
                if live_clock:
                    now = int(time.time())
                    _observe(home, state, now)
                return _status(state, now)
            if action == "sql":
                statement = intake.sql(state, packet["kind"])
                if packet["kind"] == "issue":
                    item = state["issues"][-1]
                    require(now < item["ticket"]["valid_until"])
                    timing.invitation_limit(state, item["position"], now)
                if packet["kind"] == "revoke":
                    # Hide the ticket and invalidate outstanding audits before making
                    # the revocation statement available, even across a process loss.
                    state["issues"][-1]["revoking"] = True
                    state.update(code=None, updated=now, proof=secrets.token_hex(16))
                    storage.commit(home, state)
                storage.write_sql(home, statement)
                return _status(state, now)
            if action == "verify-intake":
                closed(packet, ("snapshot",))
                require(state["phase"] == "setup")
                intake.audit(state, packet["snapshot"], now, zero=True)
                state["installation"] = packet["snapshot"]["installation"]
                state["cycle"] = packet["snapshot"]["cycle"]
                state["binding"] = intake.tag(state, "binding", state["release"]["build"], state["installation"])
                state["phase"] = "idle"
            elif action in ("retire", "withdraw", "recover"):
                cleanup.stop(home, state, action, packet)
                # Use the corrected clock for the new proof without extending retention.
                if now < timing.latest(state) and not state.get("deadline_reached"):
                    state["retention_floor"] = timing.latest(state)
            elif action == "browser-cleanup":
                cleanup.browser_cleanup(state, packet)
            elif action == "verify-cleanup":
                if cleanup.verify(home, state, packet, now):
                    return dict(retired=True, **limits())
            elif action in ("begin", "unavailable"):
                _start(state, packet, now, action == "unavailable")
            elif action == "issue":
                _issue(state, now)
            elif action == "verify-issue":
                closed(packet, ("snapshot",))
                require(state["phase"] == "issued")
                item = state["issues"][-1]
                require(not item.get("revoking"))
                found = _audit_booking(state, packet["snapshot"], now)[item["ticket"]["digest"]]
                require(found == dict(revoked_at=None) and now < item["ticket"]["valid_until"])
                state.update(phase="ready", deletion_due=True)
            elif action == "check-window":
                closed(packet, ("snapshot",))
                require(state["phase"] == "booking" and "return_clock" in state)
                _audit_booking(state, packet["snapshot"], now)
            elif action == "uncertain":
                closed(packet, ())
                require(state["phase"] in ("ready", "uncertain"))
                state["issues"][-1]["state"] = "uncertain"
                state.update(phase="uncertain", code=None)
            elif action == "reconcile":
                try:
                    _reconcile(state, packet, now)
                except ReceiptMismatch:
                    # Persist the conflict before reporting failure. Never retain the entered value.
                    state["issues"][-1].update(state="uncertain", receipt_mismatch=True)
                    state.update(phase="uncertain", code=None, updated=now, proof=secrets.token_hex(16))
                    storage.commit(home, state)
                    raise
            elif action == "skip":
                closed(packet, ("status",))
                position = _next(state)
                require(state["phase"] == "booking" and position)
                prior = [i for i in intake.pending(state) if i["position"] == position]
                require(all(i["state"] == "expired_unused" for i in prior))
                if packet["status"] == "missed_window":
                    require(position.endswith("-P") and "return_clock" in state
                            and timing.window(state, now)["state"] == "closed")
                if position.endswith("-P"):
                    state.pop("return_clock", None)
                state["records"][position] = disposition(packet["status"], issued=bool(prior), attempted=False)
            elif action == "import-booking":
                _import(state, packet, now)
            elif action == "checkpoint":
                _checkpoint(state, packet, now)
            elif action == "freeze-gallery":
                closed(packet, ())
                require(state["phase"] == "idle" and state["panel"] == "android" and state["cursor"] == 15
                        and not state["gallery"] and not intake.pending(state) and not state["interrupted"]
                        and state["checkpoint"] and not _marker_unknown(state))
                state["gallery"] = _gallery(state)
            elif action == "close":
                _close(state, packet)
            elif action == "evaluate":
                closed(packet, ())
                result = _report(home, state)
            elif action == "pause":
                closed(packet, ("reason",))
                require(state["phase"] not in ("closed", "evaluated"))
                require(packet["reason"] in ("infrastructure", "private_unavailable", "clock", "interruption"))
                state["pause"] = packet["reason"]
            elif action == "resume":
                closed(packet, ("resolved",))
                require(packet["resolved"] is True and state["pause"] and state["phase"] == "idle"
                        and not state["interrupted"] and not _marker_unknown(state))
                state["pause"] = None
            else:
                raise ValueError("Unknown operation")
        if now >= state.get("last_observed", 0) or state["interrupted"] or not _next(state):
            state.pop("last_observed", None)
        state.update(updated=now, proof=secrets.token_hex(16))
        storage.commit(home, state)
        return dict(_status(state, now), **result)
