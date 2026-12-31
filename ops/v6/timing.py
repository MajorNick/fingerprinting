"""Operator guidance only. Signed intake seconds decide eligibility after import."""
from ops import require
from .adjudicate import MAX_GAP, MIN_GAP


def window(state, now):
    clock = state.get("return_clock")
    if not clock:
        return None
    verified = clock["audit"] - clock["start"]
    if now < state["updated"]:
        return dict(state="clock_conflict", verified_elapsed_seconds=verified,
                    estimated_remaining_seconds=None, estimated_wait_seconds=None)
    # Include the manual audit-to-paste delay. The local clock may be ahead.
    elapsed = verified + (now - clock["audit"])
    if verified > MAX_GAP:
        status = "closed"
    elif elapsed > MAX_GAP:
        status = "check_required"
    elif elapsed < MIN_GAP:
        status = "early"
    elif elapsed >= MAX_GAP - 60:
        status = "closing_soon"
    else:
        status = "open"
    return dict(state=status, verified_elapsed_seconds=verified,
                estimated_remaining_seconds=max(0, MAX_GAP-elapsed),
                estimated_wait_seconds=max(0, MIN_GAP-elapsed))


def invitation_limit(state, position, now, *, reveal=False):
    """A handoff may use the entire last second. Do not shorten the issued ticket."""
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
        return phase == "ready" and position.endswith("-P"), (
            "Wait at least 30 seconds after S for private entry. Any reload must be in an earlier second.")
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
        return True, ("Estimated private return window passed. Check clocks and use sql --kind audit "
                      "then check-window before proceeding.")
    return False, None
