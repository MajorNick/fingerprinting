"""Immutable scoring records. Coordinator labels belong in study.manifest."""

import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING

from .manifest import Manifest

if TYPE_CHECKING:
    from .metrics import Trial

GROUP_NAMES = ("environment", "display", "hardware", "region", "canvas")
CORE_GROUPS = ("environment", "hardware", "region")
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


@dataclass(frozen=True, slots=True)
class StudyWave:
    """Evaluator-only enrollment schedule and assignment of scoring handles."""

    name: str
    manifest: Manifest = field(repr=False)
    record_ids: Mapping[str, str] = field(repr=False)

    def __post_init__(self):
        _validate_id(self.name)
        if type(self.manifest) is not Manifest or not isinstance(self.record_ids, Mapping):
            raise ValueError("Expected a frozen roster and scoring assignments")
        ids = dict(self.record_ids)
        for handle in ids.values():
            _validate_id(handle)
            if handle != handle.strip():
                raise ValueError("Invalid scoring handle")
        assigned = set(ids.values())
        if (not ids.keys() <= {s.visit_id for s in self.manifest.rows}
                or len(assigned) != len(ids)
                or any(alias in assigned for s in self.manifest.rows for alias in
                       (s.visit_id, s.device_id, s.household_id, s.unit_id))):
            raise ValueError("Invalid scoring assignment")
        object.__setattr__(self, "record_ids", MappingProxyType(ids))

    def assignments(self, split):
        """Only assigned visits, keyed by their randomized scoring handles."""
        return {self.record_ids[s.visit_id]: s for s in self.manifest.rows
                if s.split == split and s.visit_id in self.record_ids}

    @property
    def fit_stamp(self):
        # Prevent reuse on a separately assembled roster under the same name.
        rows = sorted((handle, s.unit_id, s.device_id, s.household_id, s.case is None)
                      for handle, s in self.assignments("fit").items())
        return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class FitPair:
    """One eligible fitting return. Its original reference comes from the roster."""

    wave: StudyWave
    id: str = field(repr=False)
    query: Observation = field(repr=False)


@dataclass(frozen=True, slots=True)
class Weights:
    """Fitted ratios drive decisions. Float log weights are for diagnostics."""

    wave: str
    frequencies: tuple[Mapping[str, int], ...] = field(repr=False)
    values: tuple[tuple[float, ...] | None, ...]
    seed: int
    fit_stamp: str = field(repr=False)
    ratios: tuple[tuple[Fraction, ...] | None, ...] | None = None
    states: int = 3
    available: tuple[int, ...] = field(init=False)

    def __post_init__(self):
        _validate_id(self.wave)
        if (type(self.states) is not int or self.states not in (2, 3)
                or type(self.seed) is not int or type(self.fit_stamp) is not str
                or not re.fullmatch("[0-9a-f]{64}", self.fit_stamp)
                or type(self.values) is not tuple or len(self.values) != len(GROUP_NAMES)
                or type(self.frequencies) is not tuple or len(self.frequencies) != len(GROUP_NAMES)):
            raise ValueError("Invalid fitted model")
        for row, values in zip(self.frequencies, self.values):
            if not isinstance(row, Mapping):
                raise ValueError("Invalid fitted counts")
            for tag, count in row.items():
                Group("available", tag)
                if type(count) is not int or count <= 0:
                    raise ValueError("Invalid fitted frequency")
            if values is not None and (
                not row or type(values) is not tuple or len(values) != self.states
                or any(type(x) not in (float, int) or not math.isfinite(x) for x in values)
            ):
                raise ValueError("Invalid state weights")
        if self.ratios is not None:
            if type(self.ratios) is not tuple or len(self.ratios) != len(GROUP_NAMES):
                raise ValueError("Invalid fitted ratios")
            for ratios, values in zip(self.ratios, self.values):
                if ratios is None and values is None:
                    continue
                if (type(ratios) is not tuple or len(ratios) != self.states
                        or any(type(x) is not Fraction or x <= 0 for x in ratios)
                        or tuple(map(math.log, ratios)) != values):
                    raise ValueError("Invalid fitted ratios")
        counts = tuple(MappingProxyType(dict(row)) for row in self.frequencies)
        object.__setattr__(self, "frequencies", counts)
        object.__setattr__(self, "available", tuple(sum(row.values()) for row in counts))


@dataclass(frozen=True, slots=True)
class TuningRun:
    """One tuning checkpoint. Absent observations remain unknown in the trials."""

    wave: StudyWave
    checkpoint: str
    references: tuple[Reference, ...] = field(repr=False)
    queries: Mapping[str, Observation] = field(repr=False)
    trials: tuple["Trial", ...] = field(repr=False)
    weights: Weights | None = None

    def __post_init__(self):
        if not isinstance(self.queries, Mapping) or type(self.trials) not in (tuple, list):
            raise ValueError("Expected observations by handle and a fixed trial list")
        object.__setattr__(self, "queries", MappingProxyType(dict(self.queries)))
        object.__setattr__(self, "trials", tuple(self.trials))


@dataclass(frozen=True, slots=True)
class Policy:
    wave: str
    canvas: bool
    weights: Weights | None = None
    minimum: float = 0.
    gap: float = 0.
    version: int = 1
    core: bool = field(default=False, kw_only=True)

    def __post_init__(self):
        _validate_id(self.wave)
        if type(self.canvas) is not bool or type(self.version) is not int or self.version != 1:
            raise ValueError("Invalid group set or schema version")
        if type(self.core) is not bool or self.core and (self.canvas or self.weights is None):
            raise ValueError("Reduced evidence requires a weighted policy without canvas")
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
               for x in (self.minimum, self.gap)):
            raise ValueError("Invalid thresholds")
        if self.weights is None:
            if self.minimum or self.gap:
                raise ValueError("Exact control has no thresholds")
        elif type(self.weights) is not Weights or self.weights.wave != self.wave:
            raise ValueError("Weights must be fitted in the same wave")

    @property
    def groups(self):
        if self.core:
            return CORE_GROUPS
        return GROUP_NAMES if self.canvas else GROUP_NAMES[:4]

    @property
    def group_indices(self):
        """Wire positions shared by scoring, diagnostics and collision counts."""
        return tuple(GROUP_NAMES.index(name) for name in self.groups)

    @property
    def checksum(self):
        model = self.weights
        payload = {
            "wave": self.wave, "version": self.version, "groups": self.groups,
            "minimum": float(self.minimum), "gap": float(self.gap),
            "model": None if model is None else {
                "counts": list(map(dict, model.frequencies)), "weights": model.values,
                "ratios": model.ratios, "fit_stamp": model.fit_stamp, "seed": model.seed,
            },
        }
        # Preserve V1 locks. The two-state choice matters even for all-empty rows.
        if model is not None and model.states == 2:
            payload["model"]["states"] = 2
        encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True, default=str).encode()
        return hashlib.sha256(encoded).hexdigest()

    def save_checksum(self, path: Path):
        """Write only the lock digest. Never overwrite a previous selection."""
        with path.open("x", encoding="ascii") as lock:
            lock.write(self.checksum + "\n")
