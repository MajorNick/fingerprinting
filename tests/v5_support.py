"""Wholly invented evidence for the two private operator flows."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from ops.v5.protocol import schedule, template

EPOCH = 1820000000


def setup(study="challenge"):
    start = EPOCH
    plan = schedule(study)
    reg = template(study, "register")
    reg.update(collector="7"*64, key_scope="9"*16, encrypted=True, disjoint=True, independent=True)
    for idx, item in enumerate(reg["inventory"].values(), 1):
        item.update(device=f"{idx:016x}", profile=f"{idx+100:016x}",
                    household=f"{idx+200:016x}", permission=True, matched=True)
    issues = {}
    close = template(study, "close")
    close.update(scoped=True, collector=reg["collector"], key_scope=reg["key_scope"])
    for i, pos in enumerate(plan, 1):
        v = pos["visit"]
        inv = reg["inventory"][pos["slot"]]
        aliases = dict(device=inv["device"], profile=inv["profile"])
        when = start + (1 if pos["case"] == "anchor" else 102)
        issues[v] = dict(digest=f"{i+800:064x}", valid_from=start, valid_until=start+900,
                         released=when, **aliases)
        private = pos["mode"] == "private"
        close["visits"][v].update(outcome="observed", consent=True, continuity=True, **aliases,
                                   mode=pos["mode"], connection=pos["connection"],
                                   closed=True if private else None, receipt=f"{i+300:032x}",
                                   newness=True if pos["case"] == "U" else None)
    state = dict(**reg, issues=issues, started=start, withdrawn=[], preflight={"at": start+100})
    return state, close


def build(path, state, packet, *, starts=False, alter=None):
    if path.exists():
        path.unlink()
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(Path("worker/migrations/0001.sql").read_text())
        for p in schedule(state["study"]):
            key = p["visit"]
            if starts and p["case"] != "anchor" or p["slot"] in state["withdrawn"]:
                continue
            info = state["issues"][key]
            row = packet["visits"][key]
            unit = int(row["device"], 16)
            second = 780 if p["case"] == "U" else (20, 380, 650)[p["step"]]
            at = EPOCH+second
            receipt = row["receipt"]
            groups = [dict(status="available", token=f"{unit*100+k:064x}") for k in range(4)]
            obs = dict(version=1, groups=groups + [dict(status="skipped")])
            addr = "8" if p["connection"] == "wifi" else "7"
            db.execute("INSERT INTO tickets VALUES(?,?,?)", (info["digest"], info["valid_from"],
                                                           info["valid_until"]))
            db.execute("INSERT INTO redemptions VALUES(?,?)", (info["digest"], receipt))
            db.execute("INSERT INTO evidence VALUES(?,?)", (receipt, json.dumps(obs)))
            db.execute("INSERT INTO consents VALUES(?,?,0)", (receipt, "study-v1"))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?)", (receipt, at, "fresh", addr*64, None))
        if alter:
            alter(db)
    path.chmod(0o600)
    return path
