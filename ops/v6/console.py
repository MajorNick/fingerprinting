"""Manual console for a single booking. No command arguments or scratch files for evidence."""
import os
import sys
import termios
import tty

from ops import require
from ops.v5.storage import MAX_REQUEST, decode
from . import storage
from .adjudicate import AMBIGUOUS


def question(label, hidden=False):
    """Noncanonical input lets a single D1 cell exceed the terminal's typical 4 KiB line limit."""
    fd = sys.stdin.fileno()
    require(os.isatty(fd))
    if not hidden:
        print(label, end=" > ", file=sys.stderr, flush=True)
        text = sys.stdin.readline(256)
        require(text.endswith("\n"))
        return text.strip()
    original = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSAFLUSH)
        print(label, end=" (hidden, then Enter) > ", file=sys.stderr, flush=True)
        data = bytearray()
        while len(data) <= MAX_REQUEST:
            chunk = os.read(fd, 4096)
            require(chunk and b"\x04" not in chunk)
            for i, char in enumerate(chunk):
                if char in (10, 13):
                    require(not chunk[i+1:].strip() and 0 < len(data) <= MAX_REQUEST)
                    return data.decode("utf8").strip()
                if char in (8, 127):
                    if data:
                        data.pop()
                else:
                    data.append(char)
        raise ValueError("Input too long")
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, original)
        print(file=sys.stderr, flush=True)


def form(home, action, ask=question):
    def confirm(label):
        value = ask(label+" (yes/no)")
        require(value in ("yes", "no"))
        return value == "yes"

    def proof():
        return decode(ask("Snapshot JSON from the current audit cell", True).encode("utf8"))

    def device():
        return dict(model=ask("Actual model"), browser=ask("Actual browser"),
                    version=ask("Device Info version as shown (major alone allowed only on Android)"))

    if action == "prepare":
        panel = ask("Panel (android, safari-normal, safari-private)")
        origin = ask("Dedicated HTTPS origin without a path")
        operation = ask("Authorized operation (manual or assisted)")
        choices = ask("Authorized tester choice procedure (fresh or standing, manual requires fresh)")
        authorized = confirm("Separate authorization for hosting and this supervised procedure in hand")
        encrypted = confirm("Operator directory is on encrypted private media")
        dedicated = confirm("Dedicated V6 host and intake verified")
        deadline = ask("Earlier deletion deadline in Unix seconds (blank for 48 hours)")
        return dict(panel=panel, origin=origin, operation=operation, choices=choices,
                    authorized=authorized, encrypted=encrypted,
                    dedicated=dedicated, deadline=int(deadline) if deadline else None)
    if action == "begin":
        slot = ask("Scheduled slot")
        actual = device()
        failures = ask("Earlier failed launches (space-separated launch, navigation or allocation, or blank)")
        return dict(slot=slot, **actual, launch_failures=failures.split(),
                    no_sim=confirm("No SIM selected"), persistence_off=confirm("Persistence off"),
                    sharing_off=confirm("Sharing off"), native=confirm("Native private mode verified usable"),
                    private_closed=confirm("All private tabs closed"),
                    origin_verified=confirm("HTTPS origin and release match"))
    if action == "unavailable":
        return dict(slot=ask("Scheduled slot"),
                    reason=ask("Reason (unavailable_configuration, private_unavailable, launch_failed, declined)"),
                    actual=device() if confirm("Actual configuration visible") else None,
                    catalog=confirm("Back at catalog"))
    if action == "skip":
        return dict(status=ask("Terminal disposition for the next position with no outstanding ticket"))
    if action in ("verify-intake", "verify-issue", "verify-cleanup", "check-window"):
        return dict(snapshot=proof())
    if action == "reconcile":
        status = ask("Disposition (accepted, expired_unused or reason for non-delivery)")
        packet = dict(status=status)
        if status == "accepted":
            with storage.locked(home):
                state = storage.load(home)
                require(state and state["phase"] in ("ready", "uncertain"))
                booking = state["bookings"][state["schedule"][state["cursor"]]["slot"]]
            delivery = ask("Delivery (confirmed or lost)")
            receipt = ask("Displayed receipt", True) if delivery == "confirmed" else None
            context = {key: booking[key] for key in ("model", "browser", "version")}
            context.update(mode=ask("Observed mode (normal, private or unverified)"),
                           continuity=confirm("Same uninterrupted booking and configuration"),
                           teardown=confirm("Required private teardown verified or inapplicable"))
            packet.update(delivery=delivery, receipt=receipt, context=context)
        elif status == "expired_unused":
            packet.update(not_started=confirm("Neither consented storage checks nor measurement began"))
        elif status in AMBIGUOUS:
            with storage.locked(home):
                state = storage.load(home)
                require(state and state["phase"] in ("issued", "ready", "uncertain"))
            if state["phase"] != "issued":
                answer = ask("Did consented storage checks or measurement begin (yes/no/unknown)")
                require(answer in ("yes", "no", "unknown"))
                packet.update(attempted=None if answer == "unknown" else answer == "yes")
        elif status == "storage_rejected":
            reason = ask("Storage failure (unexpected, unavailable, marker or unverified)")
            checks = ask("Flagged categories only (cookies local session indexedDB cache serviceWorker)").split()
            packet.update(storage_stop=dict(reason=reason, checks=checks))
        return dict(packet, snapshot=proof())
    if action in ("import-booking", "browser-cleanup"):
        packet = dict(marker_cleanup=ask("Marker cleanup (removed, closed or unverified)"),
                      contexts_closed=confirm("Test contexts closed"), catalog=confirm("Back at catalog"))
        if action == "import-booking":
            packet["snapshot"] = proof()
        return packet
    if action == "checkpoint":
        from .ledger import operate
        status = operate(home, "status", {})
        require(status["checkpoint_due"] and status["checkpoint_bookings"])
        packet = {}
        if status["finished_bookings"] == 2:
            packet["verified"] = confirm("First two bookings reviewed for consent, storage, native mode, "
                                         "receipts, scoped cleanup and catalog return")
        if not status["primary_still_possible"] and packet.get("verified", True):
            packet["diagnostics_only"] = confirm("Full comparison impossible. Continue for diagnostics only "
                                                 "with all 48 positions and no replacement measurements")
        return packet
    if action == "pause":
        return dict(reason=ask("Pause reason (infrastructure, private_unavailable, clock or interruption)"))
    if action == "resume":
        return dict(resolved=confirm("Restriction resolved and previous booking ended"))
    if action == "withdraw":
        return dict(slot=ask("Booking slot to withdraw and end collection"))
    if action == "close":
        return dict(incomplete=confirm("Close this panel as incomplete"))
    raise ValueError("Unknown form")
