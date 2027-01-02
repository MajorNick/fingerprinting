"""Single-writer local custody. Only reserved V6 files on operator-controlled media."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat

from ops import require
from ops.roster import ROOT
from ops.v5.storage import publish, read, remove
from .protocol import digest

REPORTS = ("analysis.json", "diagnostics.json")
RESERVED = {"ledger.json", "guard.json", "operation.sql", *REPORTS}
STAGING = {Path(p).with_suffix(".next").name for p in RESERVED}


@contextmanager
def locked(home):
    home = Path(home)
    require(home.is_absolute() and home.resolve(strict=True) == home)
    require(not home.is_relative_to(ROOT) and not ROOT.is_relative_to(home))
    fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner = os.fstat(fd)
        require(os.path.samestat(owner, home.lstat()) and owner.st_uid == os.getuid()
                and stat.S_IMODE(owner.st_mode) == 0o700)
        for path in home.iterdir():
            info = path.lstat()
            require(path.name in RESERVED | STAGING and stat.S_ISREG(info.st_mode)
                    and info.st_nlink == 1 and info.st_uid == os.getuid()
                    and stat.S_IMODE(info.st_mode) == 0o600)
        for name in STAGING:
            remove(home/name)
        yield
    finally:
        os.close(fd)


def _stamp(state):
    return dict(generation=state["generation"], seal=digest(state))


def load(home):
    guard = read(home/"guard.json") if (home/"guard.json").exists() else None
    if guard == {"retired": True}:
        return None
    state = read(home/"ledger.json")
    current = _stamp(state)
    if current != guard:
        # Recover only a single committed forward write interrupted before its guard.
        require(state["previous"] == guard and state["generation"] == (guard["generation"]+1 if guard else 1))
        publish(home/"guard.json", current)
    return state


def commit(home, state, *, preserve_sql=False):
    guard = read(home/"guard.json") if (home/"guard.json").exists() else None
    state.update(previous=guard, generation=guard["generation"]+1 if guard else 1)
    if not preserve_sql:
        remove(home/"operation.sql")
    publish(home/"ledger.json", state)
    require(read(home/"ledger.json") == state)
    publish(home/"guard.json", _stamp(state))


def write_sql(home, sql):
    path = home/"operation.sql"
    stage = path.with_suffix(".next")
    fd = os.open(stage, os.O_WRONLY | os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as output:
        output.write(sql+"\n")
        output.flush()
        os.fsync(fd)
    os.replace(stage, path)


def discard(home):
    # Write the stop flag first. Never let a restored ledger revive this wave.
    publish(home/"guard.json", dict(retired=True))
    for name in RESERVED - {"guard.json"}:
        remove(home/name)
