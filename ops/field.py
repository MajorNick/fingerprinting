"""Restricted pilot custody on an independently encrypted operator volume."""

import fcntl
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import stat
import tempfile
import time
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path

from . import StudyError, require
from .coordinator import Coordinator, NON_ATTEMPTS, operation, verify_checks
from .intake import DiskQueue
from .records import DAY, INTAKE_LIMIT, connect, is_hex, provision
from .roster import ROOT, SLOTS, pilot_manifest

FIELD_FILES = ("scoring.json", "evaluation.json")
MIGRATION = ROOT / "worker/migrations/0001.sql"


def private(path, directory=False):
    info = path.lstat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o077)
    if directory:
        require(stat.S_ISDIR(info.st_mode))
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return path


def locations(wave):
    require(type(wave) is str and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", wave))
    home = Path(os.getenv("FIELDBOOK_HOME", ""))
    require(home.is_absolute() and home.resolve() == home and not home.is_relative_to(ROOT))
    private(home, directory=True)
    return home / wave, home / f".{wave}.retention.sqlite"


@contextmanager
def _stage(root, guard_path):
    """Only publish closed, complete databases. Never replace another wave."""
    require(not root.exists() and not root.is_symlink() and not guard_path.exists())
    with tempfile.TemporaryDirectory(prefix=".fieldbook-create-", dir=root.parent) as stage:
        wave = Path(stage) / "wave"
        wave.mkdir(mode=0o700)
        guard = Path(stage) / "guard"
        yield wave, guard
        os.link(guard, guard_path)  # exclusive publication, even for a racing creator
        try:
            require(not root.exists() and not root.is_symlink())
            wave.rename(root)
        except BaseException:
            if guard_path.exists() and os.path.samestat(guard_path.lstat(), guard.lstat()):
                guard_path.unlink()
            raise


def _open_db(resources, path, create=False):
    if create:
        path.touch(mode=0o600, exist_ok=False)
    db = connect(private(path))
    resources.callback(db.close)
    return db


def _marker(directory, value):
    file = directory / ".fieldbook"
    file.touch(mode=0o600, exist_ok=False)
    file.write_text(value, encoding="ascii")


def _verify_directory(root, info):
    private(root, directory=True)
    require(private(root / ".fieldbook").read_text(encoding="ascii") == info["marker"])
    # Even inside a valid directory, never purge a swapped-in queue or roster.
    for name in ("control.sqlite", "intake.sqlite"):
        path = root / name
        if path.exists():
            with closing(sqlite3.connect(private(path).as_uri() + "?mode=ro", uri=True)) as db:
                require(db.execute("PRAGMA application_id").fetchone()[0] == info["scope"])
                if name == "control.sqlite":
                    require(db.execute("SELECT wave,started FROM study").fetchone() ==
                            (info["wave"], info["started"]))


def _models(root, marker):
    models = root / "models"
    if models.exists():
        private(models, directory=True)
        require(private(models / ".fieldbook").read_text(encoding="ascii") == marker)
    return models


def _remove_derivatives(root, marker):
    models = _models(root, marker)
    for name in FIELD_FILES:
        (root / name).unlink(missing_ok=True)
    if models.exists():
        shutil.rmtree(models)


def _retire(root, guard):
    info = guard.execute("SELECT * FROM lifecycle").fetchone()
    with guard:
        guard.execute("UPDATE lifecycle SET retired=1")
        guard.execute("DELETE FROM closed")
        guard.execute("DELETE FROM withdrawn")
    if root.exists():
        _verify_directory(root, info)
        _remove_derivatives(root, info["marker"])
        for name in ("control.sqlite", "intake.sqlite"):
            for suffix in ("-wal", "-shm", "-journal", ""):
                (root / (name + suffix)).unlink(missing_ok=True)
        (root / ".fieldbook").unlink()
        if not any(root.iterdir()):
            root.rmdir()


class FieldStudy(Coordinator):
    """Single operator only. No code here authenticates or deploys a hosted queue."""

    @staticmethod
    def create(wave, inventory, *, encrypted_storage):
        require(encrypted_storage is True and type(inventory) is dict)
        try:
            manifest = pilot_manifest(inventory)
            with _stage(*locations(wave)) as (root, guard_path), ExitStack() as resources:
                guard = _open_db(resources, guard_path, create=True)
                control = _open_db(resources, root / "control.sqlite", create=True)
                intake = _open_db(resources, root / "intake.sqlite", create=True)
                started = int(time.time())
                tickets = provision(control, manifest, started, wave, secrets.token_hex(32))
                intake.executescript(MIGRATION.read_text(encoding="utf8"))
                # Local SQLite copy only. Refuse accidental cross-wave restoration.
                scope = 1 + secrets.randbelow(2**31 - 1)
                intake.execute(f"PRAGMA application_id={scope}")
                control.execute(f"PRAGMA application_id={scope}")
                marker = secrets.token_hex(16)
                _marker(root, marker)
                (root / "models").mkdir(mode=0o700)
                _marker(root / "models", marker)
                with intake:
                    intake.executemany("INSERT INTO tickets VALUES(:digest,:valid_from,:valid_until)",
                                       tickets)
                guard.executescript("""
                    CREATE TABLE lifecycle(wave TEXT, started INTEGER, retired INTEGER, scope INTEGER, marker TEXT);
                    CREATE TABLE closed(visit_id TEXT PRIMARY KEY, attempted INTEGER);
                    CREATE TABLE withdrawn(slot TEXT PRIMARY KEY);
                """)
                with guard:
                    guard.execute("INSERT INTO lifecycle VALUES(?,?,0,?,?)", (wave, started, scope, marker))
        except (OSError, ValueError, sqlite3.Error):
            raise StudyError("Private wave could not be created") from None

    def __init__(self, wave):
        with ExitStack() as resources:
            try:
                root, guard_path = locations(wave)
                self.root = root
                lock = resources.enter_context(private(guard_path).open("rb"))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._guard = _open_db(resources, guard_path)
                info = self._guard.execute("SELECT * FROM lifecycle").fetchone()
                require(info and info["wave"] == wave)
                if info["retired"] or time.time() >= info["started"] + 45 * DAY:
                    _retire(root, self._guard)
                    raise StudyError("Wave retired")
                self._info = info
                _verify_directory(root, info)
                control = _open_db(resources, root / "control.sqlite")
                intake = _open_db(resources, root / "intake.sqlite")
                require(intake.execute("PRAGMA application_id").fetchone()[0] == info["scope"])
                saved = control.execute("SELECT wave,started FROM study").fetchone()
                require(saved and saved["wave"] == wave and saved["started"] == info["started"])
                self._setup(control, DiskQueue(intake, self._remember), False)
                self._resources = resources
                self.maintenance()
                self._resources = resources.pop_all()
            except (OSError, sqlite3.Error, ValueError, TypeError):
                raise StudyError("Private wave unavailable") from None

    def _expire(self):
        try:
            _retire(self.root, self._guard)
        finally:
            self.close()

    def _remember(self, closing=None):
        # Persist the attempt bit and blank position before committing a deletion.
        closing = closing or {}
        withdrawn = set(self._withdrawals())
        with self._guard:
            self._guard.executemany("INSERT OR IGNORE INTO closed VALUES(?,?)", [
                (row["visit_id"], closing.get(row["digest"], row["status"] not in NON_ATTEMPTS))
                for row in self._rows().values()
                if row["slot"] not in withdrawn and
                (row["status"] != "pending" or row["digest"] in closing)
            ])

    def _reconcile_withdrawals(self):
        # A prior removal can have stopped between its independent commits.
        withdrawn = self._withdrawals()
        for slot in withdrawn:
            if self._db.execute("SELECT 1 FROM inventory WHERE slot=?", (slot,)).fetchone():
                self.withdraw(slot)
        if withdrawn:
            self._check_derivatives(withdrawn)
        active = set(SLOTS) - set(withdrawn)
        require(active == {r[0] for r in self._db.execute("SELECT slot FROM inventory")})
        require({k: r["slot"] for k, r in self._rows().items()} ==
                {k: k[:3] for k in self._plan if k[:3] in active})

    def _reconcile_queue(self):
        with self._db:
            before = self._db.total_changes
            for visit_id, attempted in self._guard.execute("SELECT * FROM closed"):
                self._db.execute("""
                    UPDATE visits SET code=NULL,status=?,reason=?
                    WHERE visit_id=? AND status='pending'
                """, ("unverified" if attempted else "expired",
                      "lost_intake" if attempted else "expired", visit_id))
            pending = {row["digest"] for row in self._rows().values() if row["status"] == "pending"}
            queued = {row[0] for row in self._queue.db.execute("SELECT digest FROM tickets")}
            # Older interrupted runs may have no recorded intent. Block reuse
            # and flag loss without inventing proof that a visit happened.
            self._db.executemany("""
                UPDATE visits SET code=NULL,status='expired',reason='lost_intake' WHERE digest=?
            """, [(digest,) for digest in pending - queued])
            if self._db.total_changes != before:
                self._forget_comparisons()
        # A stale intake copy may also contain code digests whose mappings were erased.
        if queued - pending:
            self._queue.purge(list(queued - pending))

    @operation
    def maintenance(self):
        self._reconcile_withdrawals()
        self._reconcile_queue()
        super().maintenance()
        self._remember()

    def _withdrawals(self):
        return [r[0] for r in self._guard.execute("SELECT slot FROM withdrawn ORDER BY slot")]

    def _check_derivatives(self, withdrawn):
        # Backups can restore outputs alone, even after the roster was erased.
        saved = self._db.execute("SELECT seal FROM study").fetchone()[0]
        if not saved and not any(os.path.lexists(self.root / name) for name in (*FIELD_FILES, "models")):
            return
        try:
            seal = json.loads(saved) if saved else {}
            require(type(seal) is dict and seal.get("withdrawn") == withdrawn)
            require(is_hex(seal.get("generation"), 32))
            for name in FIELD_FILES:
                data = private(self.root / name).read_bytes()
                require(hashlib.sha256(data).hexdigest() == seal.get(name))
        except (FileNotFoundError, PermissionError, ValueError, TypeError, RecursionError):
            # Missing or damaged seals and restored files cannot prove removal.
            self._invalidate()
            return
        # Model artifacts live under a unique directory for each sealed run.
        # Keep that directory if an older tree is merged into a current one.
        models = _models(self.root, self._info["marker"])
        if models.exists():
            for entry in models.iterdir():
                if entry.name not in (".fieldbook", seal["generation"]):
                    if entry.is_dir() and not entry.is_symlink():
                        shutil.rmtree(entry)
                    else:
                        entry.unlink()

    @operation
    def model_directory(self):
        """The only managed location for derived models of the current freeze."""
        self.maintenance()
        saved = self._db.execute("SELECT seal FROM study").fetchone()[0]
        seal = json.loads(saved)
        require(type(seal) is dict and is_hex(seal.get("generation"), 32))
        require(seal.get("withdrawn") == self._withdrawals())
        _verify_directory(self.root, self._info)
        models = _models(self.root, self._info["marker"])
        if not models.exists():
            # A partially written marker would make the whole wave unrecognizable.
            with tempfile.TemporaryDirectory(prefix=".fieldbook-models-", dir=self.root) as stage:
                replacement = Path(stage) / "models"
                replacement.mkdir(mode=0o700)
                _marker(replacement, self._info["marker"])
                require(not os.path.lexists(models))
                _models(Path(stage), self._info["marker"]).rename(models)
        folder = models / seal["generation"]
        folder.mkdir(mode=0o700, exist_ok=True)
        return private(folder, directory=True)

    def _invalidate(self):
        with self._db:
            self._db.execute("UPDATE study SET seal=NULL")
        _verify_directory(self.root, self._info)
        _remove_derivatives(self.root, self._info["marker"])

    @operation
    def withdraw(self, slot):
        require(slot in SLOTS)
        if slot in self._withdrawals() and not self._db.execute(
            "SELECT 1 FROM inventory WHERE slot=?", (slot,)
        ).fetchone():
            self._check_derivatives(self._withdrawals())
            return self.snapshot()
        with self._guard:
            self._guard.execute("INSERT OR IGNORE INTO withdrawn VALUES(?)", (slot,))
            self._guard.execute("DELETE FROM closed WHERE visit_id LIKE ?", (slot + "-%",))
        self._invalidate()
        return super().withdraw(slot)

    @operation
    def record_failure(self, visit_id, checks, proof):
        """Restricted operator attestation of a witnessed, consented failed visit.

        A non-null address_tag must come from a separately verified, trusted
        edge record for this attempt. There is no UI or manual network override.
        No such proof means unverified for a return, even with all checks.
        """
        self.sync()
        rows = self._rows()
        row = rows[visit_id]
        require(row["status"] == "pending")
        require(type(proof) is dict and proof.keys() == {"revision", "canvas", "attempted_at", "address_tag"})
        require(proof["revision"] == "study-v1" and type(proof["canvas"]) is bool)
        when = proof["attempted_at"]
        require(type(when) is int and self._started <= when < self._started + INTAKE_LIMIT
                and when <= int(time.time()))
        tag = proof["address_tag"]
        require(tag is None or is_hex(tag))
        plan = self._plan[visit_id]
        verify_checks(plan, "unverified", checks)
        attempt = dict(row, received_at=when, freshness="unverified", address_tag=tag)
        status, reason = self._classify(rows, attempt, plan)
        require(self._queue.revoke_unused(row["digest"]))
        with self._db:
            record_id = secrets.token_hex(16)
            self._db.execute("UPDATE visits SET record_id=? WHERE visit_id=?", (record_id, visit_id))
            self._db.execute("INSERT INTO quality VALUES(?,?,'unverified',?,NULL)", (record_id, when, tag))
            self._db.execute("INSERT INTO consents VALUES(?,?,?)",
                             (record_id, proof["revision"], proof["canvas"]))
            if status == "valid":
                status, reason = "collection_failed", "witnessed_failure"
            self._finish(attempt, status, reason, checks)
        return self.snapshot()
