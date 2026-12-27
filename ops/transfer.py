"""Transfer the controlled intake copy and freeze role-separated, verified files."""

import hashlib
import json
import secrets
import sqlite3
import time

from study.types import parse_observation
from . import StudyError, require
from .coordinator import NON_ATTEMPTS, operation, verify_checks
from .field import FIELD_FILES, FieldStudy, private
from .records import DAY, INTAKE_LIMIT


def _prepare(field):
    rows = field._rows()
    require(all(r["status"] not in ("pending", "received") for r in rows.values()))
    eligible = ("valid", "collection_failed")
    last_anchor = max((r["received_at"] for key, r in rows.items()
                       if field._plan[key].case is None and r["status"] in eligible), default=-1)
    # Compare against the whole predeclared pool, never a future enrollment.
    scoring = {"references": [], "queries": []}
    labels = []
    for key, plan in field._plan.items():
        row = rows.get(key)
        status = row["status"] if row else "withdrawn"
        reason = row["reason"] if row else None
        record_id = expected = None
        require(status in (*eligible, "deviation", "unverified", "no_show", "declined", "expired", "withdrawn"))
        if status in eligible:
            verify_checks(plan, row["freshness"], json.loads(row["checks"]))
            require(row["freshness"] in ("fresh", "unverified") and
                    field._started <= row["received_at"] < field._started + INTAKE_LIMIT)
        if plan.case and status in eligible and row["received_at"] <= last_anchor:
            status, reason = "deviation", "future_anchor"
        if status in eligible:
            record_id = row["record_id"]
            require(record_id and field._db.execute(
                "SELECT 1 FROM consents WHERE record_id=? AND revision='study-v1'", (record_id,)
            ).fetchone())
            observation = None
            if status == "valid":
                saved = field._db.execute("SELECT observation FROM evidence WHERE record_id=?",
                                          (record_id,)).fetchone()
                require(row["receipt"] and saved)
                observation = json.loads(saved[0])
                parse_observation(observation)
            elif not plan.case:
                observation = {"version": 1, "groups": [{"status": "error"}] * 4 + [{"status": "skipped"}]}
            if plan.network:
                anchor = rows[row["slot"] + "-0"]
                require(anchor["status"] in eligible and row["actual"] == plan.network)
                expected = anchor["record_id"]
            group = "queries" if plan.case else "references"
            scoring[group].append(dict(id=record_id, observation=observation))
        labels.append(dict(id=record_id, case=plan.case, platform=plan.platform, status=status,
                           reason=reason, attempted=status not in NON_ATTEMPTS, expected_ref=expected))
    for collection in (labels, *scoring.values()):
        secrets.SystemRandom().shuffle(collection)
    return scoring, labels


@operation
def freeze(field):
    """Only a completed, independently reviewed field wave can be sealed."""
    require(isinstance(field, FieldStudy) and time.time() <= field._started + 37 * DAY)
    field.sync()
    outputs = _prepare(field)
    seal = {"withdrawn": field._withdrawals(), "generation": secrets.token_hex(16)}
    for name, data in zip(FIELD_FILES, outputs, strict=True):
        path = field.root / name
        path.unlink(missing_ok=True)
        path.touch(mode=0o600, exist_ok=False)
        content = json.dumps(data, separators=(",", ":")).encode("ascii")
        path.write_bytes(content)
        require(private(path).read_bytes() == content)
        seal[name] = hashlib.sha256(content).hexdigest()
    with field._db:
        field._db.execute("UPDATE study SET seal=?", (json.dumps(seal),))


def _load(wave, role):
    try:
        with FieldStudy(wave) as field:
            require(time.time() <= field._started + 42 * DAY)
            seal = json.loads(field._db.execute("SELECT seal FROM study").fetchone()[0])
            data = private(field.root / role).read_bytes()
            require(hashlib.sha256(data).hexdigest() == seal[role])
            return json.loads(data)
    except (ValueError, OSError, sqlite3.Error, TypeError, KeyError):
        raise StudyError("Frozen pilot unavailable") from None


def load_scoring(wave):
    """Only this blinded payload is passed to the analyst."""
    return _load(wave, "scoring.json")


def load_labels(wave):
    """Independent evaluator only, after sealing predictions."""
    return _load(wave, "evaluation.json")


if __name__ == "__main__":
    from .commands import run
    raise SystemExit(run())
