"""Source cleanup is a manual, scoped operation. Retain a barrier until a fresh zero audit."""
from ops import require
from ops.v5.storage import remove
from study.v6.types import closed
from . import intake, storage


def _prune_classes(state):
    surviving = {}
    for record in state["records"].values():
        for name, field in record.get("observation", {}).get("fields", {}).items():
            if field["status"] == "available":
                surviving.setdefault(name, set()).add(field["token"])
    for name, index in state["classes"].items():
        state["classes"][name] = {token: label for token, label in index.items()
                                 if label in surviving.get(name, set())}


def stop(home, state, action, packet):
    """Withdrawal closes collection. A backup or interrupted delivery cannot reopen the wave."""
    settle_other = False
    if action == "withdraw":
        closed(packet, ("slot",))
        slot = packet["slot"]
        positions = [p for p in state["planned"] if p.split("-")[0] == slot]
        require(positions and state["phase"] != "retiring")
        # A different booking may still own an unconfirmed delivery. Stop new issues
        # but keep its audit scope and import barrier until that booking is cleared.
        settle_other = (state["phase"] in ("booking", "issued", "ready", "uncertain", "cleanup")
                        and state["schedule"][state["cursor"]]["slot"] != slot)
        for p in positions:
            state["records"][p] = dict(status="withdrawn")
        state["bookings"][slot] = dict(withdrawn=True)
        for item in state["issues"]:
            if item["position"] in positions:
                item["state"] = "withdrawn"
                if settle_other:
                    require(item["cleaned"])
                else:
                    item["cleaned"] = False
                for key in ("receipt", "context", "seal", "delivery"):
                    item.pop(key, None)
        _prune_classes(state)
        if not settle_other:
            state["phase"] = "withdrawing"
    else:
        closed(packet, ())
        require(action == "retire" or action == "recover" and state["phase"] in
                ("idle", "closed", "evaluated", "cleanup", "restoring"))
        for item in state["issues"]:
            item["cleaned"] = False
        if action == "retire":
            state.update(phase="retiring", records={}, classes={}, bookings={}, key=None, binding=None)
            state["issues"] = [dict(ticket=dict(digest=i["ticket"]["digest"]), cleaned=False)
                               for i in state["issues"]]
        else:
            state["phase"] = "restoring"
    state.pop("return_clock", None)
    remove(home/"analysis.json")
    state.update(code=None, closed=None, interrupted=True, pause="interruption" if settle_other else None)
    if state["gallery"]:
        state["gallery"]["invalidated"] = True


def verify(home, state, packet, now):
    closed(packet, ("snapshot",))
    phase = state["phase"]
    require(phase in ("cleanup", "retiring", "withdrawing", "restoring"))
    intake.audit(state, packet["snapshot"], now, zero=True)
    state.update(cycle=packet["snapshot"]["cycle"], deletion_due=False)
    if phase == "retiring":
        storage.discard(home)
        return True
    for item in intake.pending(state):
        item["cleaned"] = True
    if phase == "cleanup":
        plan = state["schedule"][state["cursor"]]
        state["bookings"][plan["slot"]]["cleared"] = now
        state["cursor"] += 1
        if state["interrupted"]:
            state["pause"] = None
    else:
        # Reconciled survivors remain eligible only if their complete import survived.
        for p in state["planned"]:
            row = state["records"].get(p)
            if row and row["status"] == "accepted" and "observation" not in row:
                state["records"][p] = dict(status="interrupted")
    state["phase"] = "idle"
    return False
