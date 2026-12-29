"""Two reserved, operator-provided directories. Neither is a general file store."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import stat

from ops import require
from ops.records import unique_fields
from ops.roster import ROOT
from .protocol import encode

MAX_REQUEST = 512 * 1024
MAX_STATE = 4 * 1024 * 1024


def _reject_number(_):
    raise ValueError("Expected integer")


def decode(raw: bytes, limit=MAX_REQUEST) -> dict:
    require(0 < len(raw) <= limit)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                       parse_float=_reject_number, parse_constant=_reject_number)
    require(type(value) is dict)
    return value


def _owner(info, mode):
    require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == mode)


def _check_file(info):
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    _owner(info, 0o600)


def read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        _check_file(before)
        require(0 < before.st_size <= MAX_STATE)
        value = decode(stream.read(MAX_STATE+1), MAX_STATE)
        after = path.lstat()
        require(os.path.samestat(before, after) and after.st_ctime_ns == before.st_ctime_ns)
    return value


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def remove(path):
    """Unlink only the reserved, regular copy. Never follow a link on cleanup."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    require(info.st_uid == os.getuid() and stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    path.unlink()
    _sync(path.parent)


def publish(path, value, *, barrier=False):
    raw = encode(value)
    require(len(raw) <= MAX_STATE)
    if os.path.lexists(path):
        info = path.lstat()
        if barrier:
            require(info.st_uid == os.getuid() and stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        else:
            _check_file(info)
    stage = path.with_suffix(".next")
    fd = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as out:
        os.fchmod(fd, 0o600)
        out.write(raw)
        out.flush()
        os.fsync(fd)
    os.replace(stage, path)
    _sync(path.parent)


@dataclass(frozen=True)
class Stores:
    state: Path
    guard: Path
    witness: Path
    intake: Path

    @property
    def pending(self):
        return self.guard.with_name("removal.pending")

    def mark_removal(self):
        """A corrupt guard cannot suppress this separate durable stop signal."""
        try:
            fd = os.open(self.pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            return  # Unconditionally blocked, even if the marker cannot be read.
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        _sync(self.pending.parent)

    def pristine(self):
        return (not any(self.state.parent.iterdir())
                and set(self.guard.parent.iterdir()) == {self.witness})

    def intact(self):
        require(set(self.state.parent.iterdir()) <= {self.state, self.intake})
        require(set(self.guard.parent.iterdir()) <= {self.guard, self.witness})

    def discard(self, *, all_data):
        copies = [self.witness, self.state.with_suffix(".next"), self.intake,
                  *(self.intake.with_name(self.intake.name+s) for s in ("-wal", "-shm", "-journal"))]
        if all_data:
            copies.append(self.state)
        complete = True
        for path in copies:
            try:
                remove(path)
            except (OSError, ValueError):
                # An unsafe name needs manual attention. Still remove every
                # other owner-controlled, single-link copy in this scope.
                complete = False
        require(complete)

    def commit(self, state, guard, *, consumed=False):
        # Publish the new guard last. A torn two-directory transaction fails
        # equality checks on the next use, even if both .next files are gone.
        publish(self.state, state)
        remove(self.witness)
        if consumed:
            remove(self.intake)
        publish(self.guard, guard)


def _directory(name):
    path = Path(os.environ[name])
    require(path.is_absolute() and path.resolve(strict=True) == path)
    require(not path.is_relative_to(ROOT) and not ROOT.is_relative_to(path))
    _owner(path.lstat(), 0o700)
    return path


@contextmanager
def locked():
    home, vault = (_directory("FIELDBOOK_V5_"+n) for n in ("HOME", "WITNESS"))
    require(not home.is_relative_to(vault) and not vault.is_relative_to(home))
    with ExitStack() as locks:
        for directory in sorted((home, vault)):
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            locks.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            info = os.fstat(fd)
            _owner(info, 0o700)
            require(os.path.samestat(info, directory.lstat()))
        yield Stores(home/"wave.json", vault/"guard.json", vault/"witness.json", home/"intake.sqlite")
