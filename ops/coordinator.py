"""Single-operator workflow for a consented pilot. No device inference."""

import json
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import ExitStack
from functools import wraps
from pathlib import Path

from . import StudyError, require
from .intake import NodeQueue
from .records import DAY, connect, provision, receive
from .roster import SLOTS, pilot_manifest

NON_ATTEMPTS = ("pending", "no_show", "declined", "expired", "withdrawn")
UNVERIFIED = ("unverified", "interrupted")
DEVIATIONS = ("device_mismatch", "profile_mismatch", "wrong_mode", "open_context", "not_new", "deviation")
ACCEPTED = ("checked", "valid", "collection_failed")
_MARKER_DEVIATION = ("deviation", "marker_present")
_UNSET = object()


def operation(fn):
    """Serialize the private coordinator, including requests from different threads."""
    @wraps(fn)
    def guarded(self, *args, **kwargs):
        with self._lock:
            try:
                require(not self._closed)
                if time.time() >= self._started + 45 * DAY:
                    self._expire()
                    raise StudyError("Study expired")
                return fn(self, *args, **kwargs)
            except StudyError:
                raise
            except (OSError, sqlite3.Error, KeyError, ValueError, TypeError, OverflowError, RecursionError):
                raise StudyError("Study operation unavailable") from None
    return guarded


def _kind(row):
    if row.role == "unseen":
        return "unseen"
    return "return" if row.network else "anchor"


def _mode(row):
    return "normal" if row.role == "normal" and not row.network else "private"


def _required(row, freshness):
    checks = ["device", "profile", "mode"]
    if _mode(row) == "private" or freshness == "unverified":
        checks.append("teardown")
    if row.role == "unseen":
        checks.append("newness")
    return checks


def verify_checks(plan, freshness, checks):
    require(type(checks) is dict and checks.keys() == set(_required(plan, freshness))
            and all(value is True for value in checks.values()))


def _network(anchor, visit):
    if not anchor or not anchor["address_tag"] or not visit["address_tag"]:
        return "unverified"
    return "same" if anchor["address_tag"] == visit["address_tag"] else "changed"


class Coordinator:
    """Coordinator-owned mapping. The scoring export is built separately."""

    def _setup(self, db, queue, rehearsal):
        self._lock = threading.RLock()
        self._closed = False
        self._db = db
        self._queue = queue
        self._rehearsal = rehearsal
        self._started = db.execute("SELECT started FROM study").fetchone()[0]
        self._plan = {s.visit_id: s for s in pilot_manifest().rows}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with self._lock:
            self._closed = True
            self._resources.close()

    def _expire(self):
        self.close()

    def _rows(self):
        return {row["visit_id"]: row for row in self._db.execute("""
            SELECT v.*, received_at, freshness, address_tag
            FROM visits v LEFT JOIN quality USING(record_id)
        """)}

    def _editable(self):
        require(self._db.execute("SELECT seal FROM study").fetchone()[0] is None)

    @operation
    def maintenance(self):
        expired = self._queue.expire()
        with self._db:
            for item in expired:
                lost = item["receipt"] is not None
                self._db.execute("""
                    UPDATE visits SET code=NULL,status=?,reason=? WHERE digest=? AND status='pending'
                """, ("unverified" if lost else "expired", "lost_intake" if lost else "expired",
                      item["digest"]))
            if expired:
                self._forget_comparisons()

    @operation
    def sync(self):
        self.maintenance()
        self._editable()
        packet = self._queue.snapshot()
        digests = receive(self._db, packet, int(time.time()), self._started, self._rehearsal)
        if digests:
            self._queue.purge(digests)
        return self.snapshot()

    @staticmethod
    def _releasable(rows, visit_id):
        row = rows.get(visit_id)
        if not row or row["status"] != "pending":
            return False
        slot, index = visit_id.split("-")
        return all(rows[f"{slot}-{i}"]["status"] != "pending" for i in range(int(index)))

    @operation
    def reveal(self, visit_id):
        self.sync()
        rows = self._rows()
        require(self._releasable(rows, visit_id))
        return rows[visit_id]["code"]

    @operation
    def snapshot(self):
        rows = self._rows()
        slots = []
        counts = dict(planned=len(self._plan), attempted=0, received=0, checked=0,
                      pending=0, unusable=0, withdrawn=0, lost=0)
        for visit_id, plan in self._plan.items():
            row = rows.get(visit_id)
            slot, step = visit_id.split("-")
            if step == "0":
                slots.append(dict(slot=slot, platform=plan.platform, firefox_os=plan.firefox_os,
                                  role=plan.role, withdrawn=row is None, visits=[]))
            status = row["status"] if row else "withdrawn"
            freshness = row["freshness"] if row else None
            reason = row["reason"] if row else None
            actual = None
            if row and plan.network:
                actual = row["actual"] or _network(rows[slot + "-0"], row)
            slots[-1]["visits"].append(dict(
                id=visit_id, kind=_kind(plan), mode=_mode(plan), network=plan.network,
                status=status, receipt=row["receipt"] if row else None, freshness=freshness,
                actual=actual, required=_required(plan, freshness),
                checks=json.loads(row["checks"]) if row else {}, reason=reason,
                can_reveal=self._releasable(rows, visit_id),
            ))
            counts["attempted"] += status not in NON_ATTEMPTS
            counts["lost"] += reason == "lost_intake"
            if status in ("received", "pending", "withdrawn"):
                counts[status] += 1
            elif status in ACCEPTED:
                counts["checked"] += 1
            else:
                counts["unusable"] += 1
        return dict(rehearsal=self._rehearsal, counts=counts, slots=slots)

    def _classify(self, rows, row, plan):
        # A pending prerequisite is not a failed prerequisite. Leave the visit
        # available until the operator can make a decision on complete facts.
        if plan.network:
            anchor = rows[row["slot"] + "-0"]
            require(anchor["status"] not in ("pending", "received"))
            if row["visit_id"].endswith("-2"):
                first = rows[row["slot"] + "-1"]
                require(first["status"] != "pending")
        if row["freshness"] == "present":
            return _MARKER_DEVIATION
        if plan.network:
            if anchor["status"] not in ACCEPTED:
                return "unverified", "missing_anchor"
            if not 300 <= row["received_at"] - anchor["received_at"] <= 1800:
                return "deviation", "outside_window"
            if row["visit_id"].endswith("-2"):
                if first["received_at"] is not None and first["received_at"] >= row["received_at"]:
                    return "deviation", "out_of_order"
            actual = _network(anchor, row)
            if actual == "unverified":
                return "unverified", "network_unverified"
            if actual != plan.network:
                return "deviation", "network_mismatch"
        reason = "marker_unverified" if row["freshness"] == "unverified" else None
        return ("checked" if self._rehearsal else "valid"), reason

    def _finish(self, row, status, reason, checks):
        slot = row["slot"]
        plan = self._plan[row["visit_id"]]
        actual = _network(self._rows()[slot + "-0"], row) if plan.network else None
        self._db.execute("""
            UPDATE visits SET status=?,reason=?,checks=?,actual=?,code=NULL WHERE visit_id=?
        """, (status, reason, json.dumps(checks), actual, row["visit_id"]))
        self._forget_comparisons()

    def _forget_comparisons(self):
        # Forget the comparison tags as soon as the last planned comparison is over.
        self._db.execute("""
            UPDATE quality SET address_tag=NULL, operator_tag=NULL
            WHERE record_id IN (
                SELECT record_id FROM visits WHERE slot NOT IN (
                    SELECT slot FROM visits WHERE status IN ('pending','received')
                )
            )
        """)

    @operation
    def review(self, visit_id, checks):
        self._editable()
        rows = self._rows()
        row = rows[visit_id]
        require(row["status"] == "received")
        plan = self._plan[visit_id]
        verify_checks(plan, row["freshness"], checks)
        status, reason = self._classify(rows, row, plan)
        with self._db:
            self._finish(row, status, reason, checks)
        return self.snapshot()

    @operation
    def mark(self, visit_id, reason, *, expected_receipt=_UNSET):
        self.sync()
        row = self._rows()[visit_id]
        require(row["status"] in ("received", "pending"))
        # A pending exception must not supersede a visit that just arrived.
        require(expected_receipt is _UNSET or row["receipt"] == expected_receipt)
        require(reason in (*UNVERIFIED, *DEVIATIONS, "no_show", "declined"))
        if reason in ("no_show", "declined"):
            require(row["status"] == "pending")
            status = reason
        else:
            require(reason != "not_new" or self._plan[visit_id].role == "unseen")
            # Incomplete identity checks cannot undo an observed protocol breach.
            if row["freshness"] == "present":
                status, reason = _MARKER_DEVIATION
            else:
                status = "unverified" if reason in UNVERIFIED else "deviation"
        if row["status"] == "pending":
            require(self._queue.revoke_unused(row["digest"], attempted=status not in NON_ATTEMPTS))
        with self._db:
            self._finish(row, status, reason, {})
        return self.snapshot()

    @operation
    def withdraw(self, slot):
        require(slot in SLOTS)
        digests = [r["digest"] for r in self._rows().values() if r["slot"] == slot]
        if digests:
            self._queue.purge(digests)
            with self._db:
                self._db.execute("DELETE FROM inventory WHERE slot=?", (slot,))
            require(not self._db.execute("SELECT 1 FROM visits WHERE slot=?", (slot,)).fetchone())
            require(not self._db.execute("PRAGMA foreign_key_check").fetchone())
        return self.snapshot()


class LocalStudy(Coordinator):
    """A disposable rehearsal using the actual Worker and no trusted edge."""

    def __init__(self):
        with ExitStack() as resources:
            try:
                # The Worker also verifies tmpfs before accepting configuration.
                mount = Path("/proc/self/mountinfo").read_text().splitlines()
                require(any(line.split()[4] == "/dev/shm" and " - tmpfs " in line for line in mount))
                storage = resources.enter_context(tempfile.TemporaryDirectory(
                    prefix="fieldbook-coordinator-", dir="/dev/shm"))
                control = Path(storage) / "control.sqlite"
                control.touch(mode=0o600, exist_ok=False)
                db = connect(control)
                resources.callback(db.close)
                key = secrets.token_hex(32)
                tickets = provision(db, pilot_manifest(), int(time.time()), None, None)
                queue = NodeQueue(key, tickets)
                resources.callback(queue.close)
                self.url = queue.url
                self._setup(db, queue, True)
                self._resources = resources.pop_all()
            except (OSError, sqlite3.Error, ValueError):
                raise StudyError("Unable to start local study") from None
