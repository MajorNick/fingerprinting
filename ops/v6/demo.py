"""Disposable local D1 substitute for a single operator. No provider calls or real observations."""
from contextlib import closing
from copy import deepcopy
import json
import os
import subprocess
import sys
from pathlib import Path
import secrets
import sqlite3
import time
from tempfile import TemporaryDirectory

from ops import require
from ops.roster import ROOT
from ops.v5.storage import read
from study.v6 import limits
from .intake import TABLES, signature
from .ledger import EXAMPLE, operate
from .rehearsal import BUILD, sample


class Demo:
    def __init__(self, home, panel="android", database=":memory:"):
        self.home, self.panel = home, panel
        self.now = int(time.time()) - 10
        self.rows = sample(panel, "complete")
        self.db = sqlite3.connect(database, isolation_level=None)
        self.db.execute("PRAGMA foreign_keys=ON")
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='tickets'").fetchone():
            self.db.executescript((ROOT/"worker/v6/migrations/0001.sql").read_text())
        self.db.create_function("unixepoch", 0, lambda: self.now)

    def close(self):
        self.db.close()

    def prepare(self, *, verify=True):
        setup = operate(self.home, "prepare", dict(panel=self.panel, origin="https://"+EXAMPLE,
                        encrypted=True, dedicated=True, authorized=False, deadline=None),
                        now=self.now, mock_release=BUILD)
        return self.op("verify-intake", snapshot=self.snapshot()) if verify else setup

    def op(self, action, **data):
        return operate(self.home, action, data, now=self.now)

    def sql(self, kind):
        self.op("sql", kind=kind)
        return self.db.execute((self.home/"operation.sql").read_text())

    def snapshot(self):
        return json.loads(self.sql("audit").fetchone()[0])

    def begin(self):
        state = read(self.home/"ledger.json")
        plan = state["schedule"][state["cursor"]]
        self.op("begin", slot=plan["slot"], model=plan["model"], browser=plan["browser"],
                version=plan["major"]+".0", launch_failures=[], no_sim=True, persistence_off=True,
                sharing_off=True, native=True, private_closed=True, origin_verified=True)

    def issue(self):
        self.op("issue")
        self.sql("issue")
        self.op("verify-issue", snapshot=self.snapshot())

    def submit(self):
        state = read(self.home/"ledger.json")
        require(state["source"] == "synthetic" and state["phase"] == "ready")
        item = state["issues"][-1]
        pos, ticket = item["position"], item["ticket"]
        self.now += 45 if pos.endswith("-P") else 15
        row = deepcopy(self.rows[pos])
        quality, observation = row["quality"], row["observation"]
        # Deliberate reload drift makes an exchange of two rows detectable.
        if pos.endswith("-R"):
            observation["fields"]["resolution"]["token"] = secrets.token_hex(32)
        self.receipt = secrets.token_hex(16)
        self.context = row["context"]
        opted = row["consent"]["androidMajor"]
        seal = signature(state, ticket, self.receipt, self.now, opted, quality, observation)
        self.db.execute("INSERT INTO redemptions VALUES (?,?,?,?)",
                        (ticket["digest"], self.receipt, self.now, seal))
        self.db.execute("INSERT INTO evidence VALUES (?,?)", (self.receipt, json.dumps(observation)))
        self.db.execute("INSERT INTO quality VALUES (?,?,?,?)",
                        (self.receipt, quality["marker"], quality["phase"], json.dumps(quality["storage"])))
        self.db.execute("INSERT INTO consents VALUES (?, 'study-v6',1,?)", (self.receipt, int(opted)))

    def accept(self, delivery="confirmed", **changes):
        request = dict(status="accepted", snapshot=self.snapshot(), context=self.context,
                       receipt=self.receipt if delivery == "confirmed" else None, delivery=delivery)
        self.op("reconcile", **{**request, **changes})

    def end(self):
        return dict(snapshot=self.snapshot(), catalog=True, contexts_closed=True, marker_cleanup="removed")

    def import_booking(self, **changes):
        self.op("import-booking", **{**self.end(), **changes})

    def cleanup(self):
        self.sql("cleanup")
        self.op("verify-cleanup", snapshot=self.snapshot())

    def booking(self, *, imported=True):
        self.begin()
        while self.op("status")["next"]:
            self.issue()
            self.submit()
            self.accept()
        if imported:
            self.import_booking()


def _interrupted_import(folder):
    demo = Demo(folder/"private", database=folder/"mock.sqlite")
    demo.prepare()
    demo.booking()
    os._exit(86)  # Deliberate process loss before any DELETE or normal shutdown.


def walkthrough():
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        home = folder/"private"
        home.mkdir(mode=0o700)
        child = subprocess.run([sys.executable, "-c",
            "import sys; from pathlib import Path; from ops.v6.demo import _interrupted_import; "
            "_interrupted_import(Path(sys.argv[1]))", directory],
            cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        require(child.returncode == 86 and not child.stdout and not child.stderr)
        with closing(Demo(home, database=folder/"mock.sqlite")) as demo:
            demo.now = read(home/"ledger.json")["updated"]
            status = demo.op("status")
            require(status["phase"] == "cleanup" and status["outstanding"] == 3)
            accepted = demo.db.execute("SELECT count(*) FROM redemptions").fetchone()[0]
            require(accepted == 3)
            demo.cleanup()
            zero = [demo.db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in TABLES]
            require(zero == [0]*5)
            demo.op("close", incomplete=True)
            demo.op("evaluate")
            demo.op("retire")
            demo.cleanup()
            return dict(source="synthetic", live="not_run", recovered_after_import=True,
                        interrupted_process=child.returncode, positions=status["planned"],
                        accepted=accepted, zero=zero, retired=demo.op("status")["retired"], **limits())
