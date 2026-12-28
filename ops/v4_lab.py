"""Operator-only V4 handoff from a private, offline copy of the V3 intake."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from . import StudyError, require
from .field import private
from .records import CHANNELS, INTAKE_LIMIT, is_hex, join_receipts, unique_fields
from .roster import ROOT
from .v4_protocol import schedule

_MAX_BYTES = 8192  # The V3 request cap in worker/policy.mjs includes all evidence.


def read(path: Path, bindings: dict[str, str]) -> dict[str, dict]:
    """Use an absolute path to a closed, standalone, owner-only SQLite copy."""
    try:
        require(isinstance(path, Path) and path.is_absolute())
        require(not path.is_relative_to(ROOT) and path.resolve(strict=True) == path)
        private(path)
        # Immutable mode avoids creating WAL sidecars on a read-only open.
        # Never use it to ignore pending data or recovery on a live database.
        for suffix in ("-wal", "-shm", "-journal"):
            require(not os.path.lexists(path.with_name(path.name + suffix)))
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            return extract(db, bindings)
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        raise StudyError("Lab records unavailable") from None


def _verified_records(db, bindings):
    visits = [r["visit"] for r in schedule()]
    require(type(bindings) is dict and bindings and bindings.keys() <= set(visits))
    require(all(type(visit) is str and is_hex(digest) for visit, digest in bindings.items()))
    digests = set(bindings.values())
    require(len(digests) == len(bindings))

    # The migration uses STRICT, WITHOUT ROWID tables. Refuse substituted views.
    tables = {name for _, name, kind, _, no_rowid, strict in db.execute("PRAGMA main.table_list")
              if kind == "table" and no_rowid and strict}
    require({"tickets", "redemptions", "consents", "quality", "evidence"} <= tables)
    # One statement keeps all four channels on the same snapshot, even for an
    # in-memory caller. The join must yield exactly one record per assignment.
    rows = db.execute("""
        SELECT digest, valid_from, valid_until, receipt, revision, canvas,
               received_at, freshness, address_tag, operator_tag, observation
        FROM main.redemptions AS r
        JOIN main.tickets USING (digest)
        JOIN main.consents USING (receipt)
        JOIN main.quality USING (receipt)
        JOIN main.evidence USING (receipt)
        WHERE digest IN (SELECT value FROM json_each(?))
          AND revision = 'study-v1'
          AND length(CAST(observation AS BLOB)) <= ?
          AND (SELECT count(*) FROM main.redemptions WHERE digest = r.digest) = 1
          AND (SELECT count(*) FROM main.redemptions WHERE receipt = r.receipt) = 1
    """, (json.dumps(list(digests)), _MAX_BYTES))
    rows.row_factory = sqlite3.Row
    packet = {channel: [] for channel in CHANNELS}
    for row in rows:
        require(0 <= row["valid_from"] <= row["received_at"] < row["valid_until"])
        require(row["canvas"] in (0, 1))
        require(row["address_tag"] is not None or row["operator_tag"] is None)
        for channel, fields in CHANNELS.items():
            packet[channel].append({field: row[field] for field in fields})
        packet["consents"][-1]["canvas"] = bool(row["canvas"])
        packet["evidence"][-1]["observation"] = json.loads(
            row["observation"], object_pairs_hook=unique_fields)
    records = join_receipts(packet)
    require(records.keys() == digests)
    # Assign all enrollment classes before any query can introduce new ones.
    return {visit: records[bindings[visit]] for visit in visits if visit in bindings}


def extract(db: sqlite3.Connection, bindings: dict[str, str]) -> dict[str, dict]:
    """Convert only preassigned readings to equality classes within this batch."""
    try:
        records = _verified_records(db, bindings)
    except (ValueError, TypeError, RecursionError, sqlite3.Error):
        raise StudyError("Lab records unavailable") from None
    origin = min(item["received_at"] for item in records.values())
    classes = [{} for _ in range(4)]
    result = {}
    for visit, item in records.items():
        second = item["received_at"] - origin
        require(second < INTAKE_LIMIT)
        groups = []
        for index, group in zip(classes, item["observation"]["groups"][:4], strict=True):
            token = group.get("token")
            groups.append(None if token is None else index.setdefault(token, len(index) + 1))
        edge = None
        if not visit.endswith("-0"):
            anchor = records.get(visit[:3] + "-0")
            edge = "unverified"
            if anchor and anchor["address_tag"] and item["address_tag"]:
                edge = "same" if anchor["address_tag"] == item["address_tag"] else "diff"
        result[visit] = dict(second=second, marker=item["freshness"], edge=edge, groups=groups)
    return result
