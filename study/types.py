"""Immutable scoring records. Coordinator labels belong in study.manifest."""

import math
import re
from dataclasses import dataclass

GROUP_NAMES = ("environment", "display", "hardware", "region", "canvas")
MISSING_STATUSES = frozenset({
    "absent", "skipped", "unsupported", "unstable", "blocked", "timeout", "error",
})


@dataclass(frozen=True, slots=True)
class Group:
    status: str
    token: str | None = None

    def __post_init__(self):
        if type(self.status) is not str:
            raise ValueError("Invalid group status")
        if self.status == "available":
            if type(self.token) is not str or not re.fullmatch("[0-9a-f]{64}", self.token):
                raise ValueError("Invalid group token")
        elif self.status not in MISSING_STATUSES or self.token is not None:
            raise ValueError("Invalid unavailable group")


@dataclass(frozen=True, slots=True)
class Observation:
    """Groups follow GROUP_NAMES in wire order, even when unavailable."""

    version: int
    groups: tuple[Group, ...]

    def __post_init__(self):
        if type(self.version) is not int or self.version != 1:
            raise ValueError("Unsupported observation version")
        if (
            type(self.groups) is not tuple
            or len(self.groups) != len(GROUP_NAMES)
            or any(type(group) is not Group for group in self.groups)
        ):
            raise ValueError("Expected five ordered groups")


def _parse_group(obj: dict) -> Group:
    if type(obj) is not dict:
        raise ValueError("Expected a group object")
    keys = {"status", "token"} if obj.get("status") == "available" else {"status"}
    if obj.keys() != keys:
        raise ValueError("Invalid group fields")
    return Group(obj["status"], obj.get("token"))


def parse_observation(obj: dict) -> Observation:
    """Reject unexpected fields without echoing payloads in errors."""
    if type(obj) is not dict or obj.keys() != {"version", "groups"}:
        raise ValueError("Invalid observation fields")
    groups = obj["groups"]
    if type(groups) is not list or len(groups) != len(GROUP_NAMES):
        raise ValueError("Expected five ordered groups")
    return Observation(obj["version"], tuple(_parse_group(group) for group in groups))


def _validate_id(ref_id: str) -> None:
    if type(ref_id) is not str or not ref_id.strip():
        raise ValueError("Invalid reference ID")


@dataclass(frozen=True, slots=True)
class Reference:
    """The coordinator supplies a fresh random ID independent of the unit."""

    ref_id: str
    observation: Observation

    def __post_init__(self):
        _validate_id(self.ref_id)
        if type(self.observation) is not Observation:
            raise ValueError("Expected an observation")


@dataclass(frozen=True, slots=True)
class Decision:
    ref_id: str | None
    reason: str
    score: float | None = None
    gap: float | None = None

    def __post_init__(self):
        if self.ref_id is not None:
            _validate_id(self.ref_id)
        if type(self.reason) is not str or not self.reason.strip():
            raise ValueError("Invalid decision reason")
        for value in (self.score, self.gap):
            if value is not None and (type(value) not in (float, int) or not math.isfinite(value)):
                raise ValueError("Expected a finite number or None")
