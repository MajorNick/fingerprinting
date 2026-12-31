"""Operator guidance only. Signed intake seconds decide eligibility after import."""
from ops import require
from .adjudicate import MAX_GAP, MIN_GAP


def latest(state):
    floor = state["deadline"] if state.get("deadline_reached") else state.get("last_observed", 0)
    return max(state["updated"], floor, state.get("retention_floor", 0))


def window(state, now):
    clock = state.get("return_clock")
    if not clock:
        return None
    verified = clock["audit"] - clock["start"]
    if now < latest(state) and verified <= MAX_GAP:
        return dict(state="clock_conflict", verified_elapsed_seconds=verified,
                    estimated_remaining_seconds=None, estimated_wait_seconds=None)
    # Include the manual audit-to-paste delay. The local clock may be ahead.
    elapsed = verified + max(0, now - clock["audit"])
    earliest = max(MIN_GAP, clock.get("after_reload", 0))
    if verified > MAX_GAP:
        status = "closed"
    elif elapsed > MAX_GAP or earliest > MAX_GAP:
        status = "check_required"
    elif elapsed < earliest:
        status = "early"
    elif elapsed >= MAX_GAP - 60:
        status = "closing_soon"
    else:
        status = "open"
    return dict(state=status, verified_elapsed_seconds=verified,
                estimated_remaining_seconds=max(0, MAX_GAP-elapsed),
                estimated_wait_seconds=max(0, earliest-elapsed) if earliest <= MAX_GAP else None)


def invitation_limit(state, position, now, *, reveal=False):
    """A handoff may use the entire last second. Do not shorten the issued ticket."""
    require(now >= latest(state))
    if not position.endswith("-P"):
        return state["deadline"]
    estimate = window(state, now)
    require(estimate and estimate["state"] in ("early", "open", "closing_soon"))
    require(not reveal or estimate["state"] != "early")
    return state["return_clock"]["start"] + MAX_GAP + 1


def guidance(estimate, position, phase):
    """Return a hold flag and an optional operator instruction for the next handoff."""
    if not estimate:
        return False, None
    status = estimate["state"]
    if status == "closing_soon":
        return False, "Private return window closing soon. Server acceptance must be within 600 seconds of S."
    if status == "early":
        message = "Wait at least 30 seconds after S for private entry. Any reload must be in an earlier second."
        if estimate["estimated_remaining_seconds"] <= 60:
            message = "Private return window closing soon. Wait for a later second than the reload."
        return phase == "ready" and position.endswith("-P"), message
    if status in ("closed", "check_required"):
        if not position.endswith("-P"):
            if status == "closed":
                return False, "Private return window closed. Settle the reload, then record the missed return."
            return False, "Private return may be too late. Settle the reload and check the return window."
        if phase != "booking":
            return True, ("Hold private entry. Audit and reconcile any winning receipt, "
                          "or revoke if unused, audit again and reconcile.")
        if status == "closed":
            return True, ("Intake confirms the private return window closed. Use skip with missed_window, "
                          "then finish import and cleanup.")
        if estimate["estimated_wait_seconds"] is None:
            return True, ("The reload used the last return second. Use sql --kind audit then check-window "
                          "to confirm closure.")
        return True, ("Estimated private return window passed. Check clocks and use sql --kind audit "
                      "then check-window before proceeding.")
    return False, None
