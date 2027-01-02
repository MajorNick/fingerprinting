"""Generate scoped D1 console statements and independently verify signed booking rows."""
import hashlib
import hmac
import secrets

from ops import require
from ops.records import is_hex
from ops.v5.storage import decode
from study.v6.types import FIELDS, STORAGE, closed, parse, validate_quality
from .protocol import canonical, digest

TABLES = ("tickets", "redemptions", "evidence", "quality", "consents")
INSTALLATION = "(SELECT installation FROM v6_intake WHERE singleton=1)"
CYCLE = "(SELECT cycle FROM v6_intake WHERE singleton=1)"
TICKET = ("digest", "nonce", "build", "binding", "valid_from", "valid_until", "marker", "android", "limited")
PAYLOAD = ("receipt", "at", "signature", "observation", "control", "phase", "storage",
           "revision", "accepted", "android_major")
COLUMNS = ("r.receipt", "r.accepted_at", "r.signature", "e.observation", "q.marker", "q.phase",
           "q.storage", "c.revision", "c.accepted", "c.android_major")


def tag(state, *parts):
    return hmac.digest(bytes.fromhex(state["key"]),
                       canonical(["fieldbook-v6", state["nonce"], *parts]), "sha256").hex()


def issue(state, position, now):
    code = secrets.token_hex(16)
    android = state["panel"] == "android"
    ticket = dict(digest=digest(["fieldbook-v6-ticket", state["nonce"], code]),
                  nonce=state["nonce"], build=state["release"]["build"], binding=state["binding"],
                  valid_from=now, valid_until=min(now+900, state["deadline"]),
                  marker="reload" if position.endswith("-R") else "fresh", android=int(android),
                  limited=int(not android or position[-1] in "PH"))
    require(ticket["valid_until"] > now and all(i["ticket"]["digest"] != ticket["digest"]
                                               for i in state["issues"]))
    state["code"] = code
    state["issues"].append(dict(position=position, ticket=ticket, state="issued", cleaned=False))


def pending(state):
    return [i for i in state["issues"] if not i["cleaned"]]


def _source(state):
    require(is_hex(state["installation"], 32))
    return f"{INSTALLATION}='{state['installation']}'"


def _scope(state, issues):
    identifiers = [i["ticket"]["digest"] for i in issues]
    require(all(is_hex(k) for k in identifiers) and is_hex(state["nonce"], 32))
    names = ",".join(f"'{k}'" for k in identifiers) or "NULL"
    if not identifiers:
        return "0"
    return f"{_source(state)} AND nonce='{state['nonce']}' AND digest IN ({names})"


def sql(state, kind):
    issues = pending(state)
    phase = state["phase"]
    if kind == "issue" or kind == "revoke" and phase == "issued":
        require(phase == "issued" and issues[-1]["state"] == "issued")
        require(kind == "revoke" or not issues[-1].get("revoking"))
        require(is_hex(state["cycle"], 32))
        current = f"{_source(state)} AND {CYCLE}='{state['cycle']}'"
        ticket = issues[-1]["ticket"]
        require(all(is_hex(ticket[k], 32 if k == "nonce" else 64)
                    for k in ("nonce", "build", "binding", "digest")))
        require(ticket["marker"] in ("fresh", "reload") and all(type(ticket[k]) is int
                for k in ("valid_from", "valid_until", "android", "limited")))
        values = ",".join(repr(ticket[k]) for k in TICKET)
        if kind == "revoke":
            # The local issue may have been interrupted before the first D1 insert. Record
            # that exact, never-revealed issue only as revoked. Once verified, a missing
            # ticket is a conflict and must never be reconstructed by the operator.
            return (f"INSERT INTO tickets ({','.join(TICKET)},revoked_at) SELECT {values},unixepoch() "
                    f"WHERE {current} "
                    "ON CONFLICT(digest) DO UPDATE SET revoked_at=unixepoch() "
                    "WHERE tickets.nonce=excluded.nonce AND tickets.revoked_at IS NULL AND NOT EXISTS "
                    "(SELECT 1 FROM redemptions r WHERE r.digest=tickets.digest);")
        return (f"INSERT INTO tickets ({','.join(TICKET)}) SELECT {values} WHERE {current} "
                "ON CONFLICT(digest) DO NOTHING;")
    if kind == "revoke":
        require(phase in ("issued", "ready", "uncertain"))
        return ("UPDATE tickets SET revoked_at=unixepoch() WHERE " + _scope(state, issues[-1:]) +
                " AND revoked_at IS NULL AND NOT EXISTS "
                "(SELECT 1 FROM redemptions r WHERE r.digest=tickets.digest);")
    if kind == "cleanup":
        require(phase in ("cleanup", "withdrawing", "retiring", "restoring"))
        return "DELETE FROM tickets WHERE " + _scope(state, issues) + ";"
    require(kind == "audit" and is_hex(state["proof"], 32))
    # One JSON cell, one source clock. Foreign rows affect counts but their values are never exported.
    counts = ",".join(f"(SELECT count(*) FROM {t})" for t in TABLES)
    header = f"""SELECT json_object('proof','{state['proof']}','at',unixepoch(),
 'installation',{INSTALLATION},'cycle',{CYCLE},'counts',json_array({counts}), 'rows',"""
    # A premature deletion audit must show nonzero counts without returning any evidence.
    if phase in ("cleanup", "withdrawing", "restoring", "retiring"):
        return header + "json_array()) AS snapshot;"
    keys = [f"'{k}',t.{k}" for k in (*TICKET, "revoked_at")]
    keys.extend(f"'{k}',{col}" for k, col in zip(PAYLOAD, COLUMNS, strict=True))
    return header + f"""json_group_array(json_object({','.join(keys)}))) AS snapshot
FROM (SELECT * FROM tickets WHERE {_scope(state, issues)}) AS t
LEFT JOIN redemptions r ON r.digest=t.digest
LEFT JOIN evidence e ON e.receipt=r.receipt
LEFT JOIN quality q ON q.receipt=r.receipt
LEFT JOIN consents c ON c.receipt=r.receipt;"""


def signature(state, ticket, receipt, when, opted, quality, observation):
    fields = observation["fields"]
    return tag(state, "record", ticket["build"], ticket["digest"], receipt, when, ticket["marker"],
               bool(ticket["android"]), bool(ticket["limited"]), opted, quality["phase"],
               [quality["storage"][k] for k in STORAGE],
               [[fields[k]["status"], fields[k].get("token")] for k in FIELDS])


def _verify(state, ticket, row, at):
    require(is_hex(row["receipt"], 32) and is_hex(row["signature"]))
    require(row["revoked_at"] is None and row["revision"] == "study-v6"
            and type(row["accepted"]) is int and row["accepted"] == 1
            and type(row["android_major"]) is int and 0 <= row["android_major"] <= ticket["android"])
    when = row["at"]
    require(type(when) is int and ticket["valid_from"] <= when < ticket["valid_until"] and when <= at)
    opted = bool(row["android_major"])
    require(type(row["observation"]) is str and type(row["storage"]) is str)
    observation = decode(row["observation"].encode(), 8192)
    parse(observation, opted)
    quality = dict(marker=row["control"], phase=row["phase"], storage=decode(row["storage"].encode(), 1024))
    validate_quality(quality, ticket["marker"], ticket["limited"], observation["fields"])
    expected = signature(state, ticket, row["receipt"], when, opted, quality, observation)
    require(hmac.compare_digest(row["signature"], expected))
    return dict(status="accepted", at=when, build=ticket["build"], scope=ticket["binding"],
                consent=dict(revision="study-v6", accepted=True, androidMajor=opted),
                quality=quality, observation=observation)


def audit(state, snapshot, now, *, zero=False):
    closed(snapshot, ("proof", "installation", "cycle", "at", "counts", "rows"))
    require(is_hex(snapshot["installation"], 32) and is_hex(snapshot["cycle"], 32))
    if state["phase"] == "setup":
        require(zero and state["installation"] is None and not state["issues"])
    else:
        require(snapshot["installation"] == state["installation"])
        if not zero:
            require(snapshot["cycle"] == state["cycle"])
        elif state["deletion_due"]:
            require(snapshot["cycle"] != state["cycle"])
    at, counts, rows = snapshot["at"], snapshot["counts"], snapshot["rows"]
    require(snapshot["proof"] == state["proof"] and type(at) is int and state["updated"] <= at <= now
            and now-at <= 300 and type(rows) is list and type(counts) is list
            and all(type(v) is int and v >= 0 for v in counts))
    if zero:
        require(counts == [0]*5 and rows == [])
        return {}
    issues = {i["ticket"]["digest"]: i for i in pending(state)}
    require(len(rows) == len(issues))
    receipts, result = set(), {}
    for row in rows:
        closed(row, (*TICKET, "revoked_at", *PAYLOAD))
        key = row["digest"]
        require(is_hex(key) and key in issues and key not in result)
        item = issues[key]
        ticket = item["ticket"]
        require(all(type(row[k]) is type(ticket[k]) and row[k] == ticket[k] for k in TICKET))
        require(ticket["valid_from"] <= at and
                ticket["binding"] == tag(state, "binding", ticket["build"], state["installation"]))
        if row["receipt"] is None:
            require(item["state"] != "accepted" and all(row[k] is None for k in PAYLOAD))
            revoked = row["revoked_at"]
            require(revoked is None or type(revoked) is int and ticket["valid_from"] <= revoked <= at)
            require(item["state"] not in ("expired_unused", "revoked") or revoked == item["revoked_at"])
            result[key] = dict(revoked_at=revoked)
        else:
            record = _verify(state, ticket, row, at)
            require(item["state"] in ("issued", "uncertain", "accepted"))
            if item["state"] == "accepted":
                require(item["receipt"] == row["receipt"] and item["seal"] == digest(record))
            require(row["receipt"] not in receipts)
            receipts.add(row["receipt"])
            result[key] = dict(receipt=row["receipt"], record=record)
    require(counts == [len(issues)]+[len(receipts)]*4)
    return result


def remask(state, record):
    for name, part in record["observation"]["fields"].items():
        if part["status"] == "available":
            index = state["classes"].setdefault(name, {})
            part["token"] = index.setdefault(part["token"], secrets.token_hex(32))
    return record
