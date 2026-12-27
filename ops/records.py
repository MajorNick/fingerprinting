"""Restricted joins, ticket custody and verified transfer. No HTTP access."""

import hashlib
import json
import re
import secrets
import sqlite3

from study.manifest import Slot, validate_roster
from study.types import parse_observation
from . import require
from .roster import SLOTS

DAY = 24 * 3600
INTAKE_LIMIT = 2 * DAY
CHANNELS = {
    "joins": {"receipt", "digest"},
    "evidence": {"receipt", "observation"},
    "quality": {"receipt", "received_at", "freshness", "address_tag", "operator_tag"},
    "consents": {"receipt", "revision", "canvas"},
}


def unique_fields(pairs):
    """JSON duplicate keys make the purported record ambiguous."""
    record = dict(pairs)
    require(len(record) == len(pairs))
    return record


def is_hex(value, size=64):
    return type(value) is str and len(value) == size and re.fullmatch("[a-f0-9]+", value)


def join_receipts(packet):
    """Validate all four channels before accepting a single row."""
    require(type(packet) is dict and packet.keys() == CHANNELS.keys())
    by_receipt = {}
    for channel, columns in CHANNELS.items():
        rows = packet[channel]
        require(type(rows) is list and len(rows) <= 140)
        index = {}
        for row in rows:
            require(type(row) is dict and row.keys() == columns)
            receipt = row["receipt"]
            require(is_hex(receipt, 32) and receipt not in index)
            index[receipt] = row
        if by_receipt:
            require(index.keys() == by_receipt["joins"].keys())
        by_receipt[channel] = index

    records = {}
    for receipt, join in by_receipt["joins"].items():
        digest = join["digest"]
        require(is_hex(digest) and digest not in records)
        quality = by_receipt["quality"][receipt]
        require(type(quality["received_at"]) is int and quality["received_at"] >= 0)
        require(quality["freshness"] in ("fresh", "present", "unverified"))
        for name in ("address_tag", "operator_tag"):
            require(quality[name] is None or is_hex(quality[name]))
        consent = by_receipt["consents"][receipt]
        require(consent["revision"] == "study-v1" and type(consent["canvas"]) is bool)
        observation = by_receipt["evidence"][receipt]["observation"]
        parsed = parse_observation(observation)
        require(consent["canvas"] or parsed.groups[-1].status == "skipped")
        records[digest] = {**quality, **consent, "observation": observation}
    return records


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    db.execute("PRAGMA temp_store=MEMORY")
    return db


def provision(db, manifest, started, wave, key):
    """The only place a ticket can be minted. No public registration."""
    db.executescript("""
        CREATE TABLE study(wave TEXT, started INTEGER, study_key TEXT, seal TEXT);
        CREATE TABLE schedule(visit_id TEXT PRIMARY KEY, split TEXT, platform TEXT, role TEXT,
                              checkpoint TEXT, network TEXT, firefox_os TEXT);
        CREATE TABLE inventory(slot TEXT PRIMARY KEY, device TEXT UNIQUE, profile TEXT UNIQUE,
                               household TEXT);
        CREATE TABLE visits(
            visit_id TEXT PRIMARY KEY, slot TEXT REFERENCES inventory ON DELETE CASCADE,
            digest TEXT UNIQUE, code TEXT, status TEXT DEFAULT 'pending', reason TEXT,
            checks TEXT DEFAULT '{}', actual TEXT, receipt TEXT UNIQUE, record_id TEXT UNIQUE);
        CREATE TABLE evidence(record_id TEXT PRIMARY KEY REFERENCES visits(record_id) ON DELETE CASCADE,
                              observation TEXT NOT NULL);
        CREATE TABLE quality(record_id TEXT PRIMARY KEY REFERENCES visits(record_id) ON DELETE CASCADE,
                             received_at INTEGER, freshness TEXT, address_tag TEXT, operator_tag TEXT);
        CREATE TABLE consents(record_id TEXT PRIMARY KEY REFERENCES visits(record_id) ON DELETE CASCADE,
                              revision TEXT, canvas INTEGER);
    """)
    tickets = []
    with db:
        db.execute("INSERT INTO study VALUES(?,?,?,NULL)", (wave, started, key))
        for row in manifest.rows:
            db.execute("INSERT INTO schedule VALUES(?,?,?,?,?,?,?)",
                       (row.visit_id, row.split, row.platform, row.role, row.checkpoint,
                        row.network, row.firefox_os))
            slot, step = row.visit_id.split("-")
            if step == "0":
                db.execute("INSERT INTO inventory VALUES(?,?,?,?)",
                           (slot, row.device_id, row.unit_id, row.household_id))
            code = secrets.token_hex(16)
            digest = hashlib.sha256(code.encode("ascii")).hexdigest()
            db.execute("INSERT INTO visits(visit_id,slot,digest,code) VALUES(?,?,?,?)",
                       (row.visit_id, slot, digest, code))
            tickets.append(dict(digest=digest, valid_from=started, valid_until=started + INTAKE_LIMIT))
    secrets.SystemRandom().shuffle(tickets)
    return tickets


def load_plan(db):
    """Keep blank positions after withdrawal. Only inventory holds private aliases."""
    rows = []
    for row in db.execute("SELECT * FROM schedule ORDER BY visit_id"):
        slot = row["visit_id"][:3]
        rows.append(Slot(unit_id=slot, device_id=slot, household_id=slot, **row))
    plan = {s.visit_id: s for s in validate_roster(rows).rows}
    expected = []
    for slot in SLOTS:
        first = plan.get(slot + "-0")
        require(first and first.network is None)
        expected.append(first.visit_id)
        if first.role != "unseen":
            expected.extend((slot + "-1", slot + "-2"))
    require(list(plan) == expected)
    return plan


def receive(db, packet, now, started, rehearsal):
    records = join_receipts(packet)
    with db:
        for digest, item in records.items():
            when = item["received_at"]
            require(started <= when < started + INTAKE_LIMIT and now - INTAKE_LIMIT < when <= now)
            require(not rehearsal or (item["address_tag"] is None and item["operator_tag"] is None))
            record_id = secrets.token_hex(16)
            written = db.execute("""
                UPDATE visits SET code=NULL, status='received', receipt=?, record_id=?
                WHERE digest=? AND status='pending'
            """, (item["receipt"], record_id, digest))
            require(written.rowcount == 1)
            db.execute("INSERT INTO evidence VALUES(?,?)", (record_id, json.dumps(item["observation"])))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?)",
                       (record_id, when, item["freshness"], item["address_tag"], item["operator_tag"]))
            db.execute("INSERT INTO consents VALUES(?,?,?)",
                       (record_id, item["revision"], item["canvas"]))

        # A broken export must roll back and remain recoverable from intake.
        _verify(db, records)
    # Require the committed values to be readable before queue deletion.
    _verify(db, records)
    return list(records)


def _verify(db, records):
    for digest, item in records.items():
        row = db.execute("""
            SELECT receipt,observation,received_at,freshness,address_tag,operator_tag,revision,canvas
            FROM visits JOIN evidence USING(record_id) JOIN quality USING(record_id)
            JOIN consents USING(record_id) WHERE digest=?
        """, (digest,)).fetchone()
        require(row and {**dict(row), "observation": json.loads(row["observation"])} == item)
