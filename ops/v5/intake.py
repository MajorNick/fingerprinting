"""Read one dedicated, closed SQLite export. No network or shared database access."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat

from ops import StudyError, require
from ops.records import CHANNELS, INTAKE_LIMIT, is_hex, join_receipts, unique_fields
from ops.roster import ROOT

MIGRATION = ROOT / "worker/migrations/0001.sql"


def _schema(db):
    return sorted(db.execute(
        "SELECT type, name, sql FROM main.sqlite_schema WHERE name NOT LIKE 'sqlite_%'"))


def _read(db, issues, now):
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA query_only=ON")
    with closing(sqlite3.connect(":memory:")) as reference:
        reference.executescript(MIGRATION.read_text(encoding="utf8"))
        require(_schema(db) == _schema(reference))

    # Prove scope first, before reading any visit data. Unreleased provisioned
    # tickets may exist in this export. They cannot have a redemption.
    assigned = {x["digest"]: visit for visit, x in issues.items()}
    require(len(assigned) == len(issues) <= 140 and all(is_hex(k) for k in assigned))
    tickets = db.execute("SELECT digest,valid_from,valid_until FROM tickets LIMIT 141").fetchall()
    require(len(tickets) == len(assigned) and {k for k, _, _ in tickets} == assigned.keys())
    for digest, start, end in tickets:
        issue = issues[assigned[digest]]
        require((start, end) == (issue["valid_from"], issue["valid_until"]))
        require(0 <= start < end and end-start <= INTAKE_LIMIT)
    require(db.execute("PRAGMA foreign_key_check").fetchone() is None)
    require(not db.execute("SELECT 1 FROM evidence WHERE length(CAST(observation AS BLOB))>8192").fetchone())
    channels = {}
    for name, fields in CHANNELS.items():
        cols = sorted(fields)
        table = "redemptions" if name == "joins" else name
        values = db.execute(f"SELECT {','.join(cols)} FROM {table} LIMIT 141")
        channels[name] = [dict(zip(cols, row, strict=True)) for row in values]
    for consent in channels["consents"]:
        require(consent["canvas"] == 0)
        consent["canvas"] = False
    for row in channels["evidence"]:
        obs = json.loads(row["observation"], object_pairs_hook=unique_fields)
        require(type(obs) is dict and type(obs.get("groups")) is list and len(obs["groups"]) == 5)
        require(obs["groups"][-1] == {"status": "skipped"})
        require(all(g.get("status") != "skipped" for g in obs["groups"][:4]))
        row["observation"] = obs
    records = {}
    for digest, record in join_receipts(channels).items():
        key = assigned[digest]
        issue = issues[key]
        released, at = issue["released"], record["received_at"]
        require(type(released) is int and issue["valid_from"] <= released <= at < issue["valid_until"])
        require(now - INTAKE_LIMIT < at <= now)
        require(record["address_tag"] is not None or record["operator_tag"] is None)
        records[key] = record
    return records


def snapshot(path: Path, issues: dict, now: int, *, digest: str | None = None) -> dict:
    """Refuse live, stale, oversized, linked or ambiguous inputs without echoing a path."""
    try:
        require(type(now) is int and now > 0 and isinstance(path, Path))
        require(path.is_absolute() and path.resolve(strict=True) == path and not path.is_relative_to(ROOT))
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600)
        require(info.st_uid == os.getuid() and info.st_nlink == 1 and 0 < info.st_size <= 8*1024*1024)
        sidecars = [path.with_name(path.name + s) for s in ("-wal", "-shm", "-journal")]
        require(not any(os.path.lexists(p) for p in sidecars))
        if digest is not None:
            # Check the custodian's exact closed copy, including every ticket,
            # before interpreting evidence. Keep the original file identity
            # and change time across both this read and the SQLite transaction.
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
                require(os.path.samestat(info, os.fstat(stream.fileno())))
                require(hashlib.file_digest(stream, "sha256").hexdigest() == digest)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
            records = _read(db, issues, now)
        final = path.lstat()
        require(os.path.samestat(info, final) and info.st_ctime_ns == final.st_ctime_ns)
        require(not any(os.path.lexists(p) for p in sidecars))
        return records
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RuntimeError, sqlite3.Error):
        raise StudyError("Snapshot unavailable") from None
