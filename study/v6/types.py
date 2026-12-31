"""Closed V6 evidence schema. The scorer gets equality classes or absence only."""
from dataclasses import dataclass
import re

from study.types import Group

COMPONENTS = {
    "environment": ("platform", "vendor"), "display": ("resolution", "depth"),
    "hardware": ("touch", "processors"), "region": ("languages", "timezone"),
}
FIELDS = tuple(f for pair in COMPONENTS.values() for f in pair) + ("androidMajor",)
STORAGE = ("cookies", "local", "session", "indexedDB", "cache", "serviceWorker")


def check(ok):
    if not ok:
        raise ValueError("V6 evidence does not reconcile")


def closed(obj, keys):
    check(type(obj) is dict and obj.keys() == set(keys))


@dataclass(frozen=True, slots=True)
class Reading:
    values: tuple[str | None, ...]

    def __post_init__(self):
        check(type(self.values) is tuple and len(self.values) == len(FIELDS))
        check(all(v is None or type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in self.values))

    @property
    def groups(self):
        return tuple((x, y) if x and y else None for x, y in zip(self.values[:8:2], self.values[1:8:2]))

    @property
    def major(self):
        return self.values[-1]

    @property
    def complete(self):
        return all(self.groups)

    def key(self, method="C4"):
        check(method in ("C4", "C4M", "C3"))
        parts = self.groups
        if method == "C3":
            parts = parts[:1] + parts[2:]
        elif method == "C4M":
            parts += (self.major,)
        return parts if all(parts) else None


def parse(obj, opted):
    closed(obj, ("version", "fields"))
    check(type(opted) is bool and type(obj["version"]) is int and obj["version"] == 6)
    closed(obj["fields"], FIELDS)
    values = []
    for name in FIELDS:
        field = obj["fields"][name]
        check(type(field) is dict)
        closed(field, ("status", "token") if field.get("status") == "available" else ("status",))
        part = Group(**field)
        check((part.status == "skipped") == (name == "androidMajor" and not opted))
        values.append(part.token)
    return Reading(tuple(values))


def validate_quality(quality, expected, limited, fields):
    closed(quality, ("marker", "storage", "phase"))
    storage, phase = quality["storage"], quality["phase"]
    closed(storage, STORAGE)
    check(quality["marker"] == expected and expected in ("fresh", "reload"))
    check(storage["cookies"] == ("empty" if expected == "fresh" else "expected_marker_only"))
    check(all(storage[name] == "empty" or limited and storage[name] == "unavailable"
              for name in STORAGE[1:]))
    statuses = {f["status"] for f in fields.values()} - {"skipped"}
    check(phase in ("module_error", "module_timeout", "reading_timeout", "complete"))
    if phase.startswith("module_"):
        check(statuses == {phase.removeprefix("module_")})
    elif phase == "reading_timeout":
        check("timeout" in statuses)
    return "unavailable" in storage.values()
