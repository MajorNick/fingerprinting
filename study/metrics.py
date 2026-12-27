"""Aggregate sealed decisions against independent labels. Never pass labels to a rule."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .manifest import Manifest, PLATFORMS
from .types import Decision

CASES = ("N-S", "N-C", "P-S", "P-C", "U")
_ELIGIBLE = ("valid", "collection_failed")
_UNRESOLVED = ("deviation", "unverified")
_NON_ATTEMPTS = ("withdrawn", "no_show", "declined", "expired")


def _identifier(value):
    return type(value) is str and bool(value) and value == value.strip()


@dataclass(frozen=True, slots=True)
class Trial:
    """One coordinator-adjudicated query label, including visits without a scoring ID."""

    id: str | None
    case: str
    platform: str
    status: str
    reason: str | None
    attempted: bool
    expected_ref: str | None

    def __post_init__(self):
        if self.case not in CASES or self.platform not in PLATFORMS:
            raise ValueError("Unknown case or platform")
        if self.status not in (*_ELIGIBLE, *_UNRESOLVED, *_NON_ATTEMPTS):
            raise ValueError("Unknown disposition")
        if type(self.attempted) is not bool or self.attempted == (self.status in _NON_ATTEMPTS):
            raise ValueError("Inconsistent attempt status")
        if self.reason is not None and not _identifier(self.reason):
            raise ValueError("Invalid reason")
        eligible = self.status in _ELIGIBLE
        for value, required in ((self.id, eligible), (self.expected_ref, eligible and self.case != "U")):
            if (required and not _identifier(value)) or (not required and value is not None):
                raise ValueError("Scoring IDs disagree with disposition or role")


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


@dataclass(frozen=True, slots=True)
class Outcomes:
    correct: int
    wrong: int
    return_unknown: int
    false_links: int
    u_unknown: int

    @property
    def returns(self):
        return self.correct + self.wrong + self.return_unknown

    @property
    def unseen(self):
        return self.false_links + self.u_unknown

    @property
    def correct_rate(self):
        return _rate(self.correct, self.returns)

    @property
    def wrong_rate(self):
        return _rate(self.wrong, self.returns)

    @property
    def u_error(self):
        return _rate(self.false_links, self.unseen)

    @property
    def return_unknown_rate(self):
        return _rate(self.return_unknown, self.returns)

    @property
    def u_unknown_rate(self):
        return _rate(self.u_unknown, self.unseen)

    @property
    def precision(self):
        return _rate(self.correct, self.correct + self.wrong + self.false_links)

    @property
    def precision_by_share(self):
        """Standardized precision needs both query types, even if one accepted no links."""
        c, w, f = self.correct_rate, self.wrong_rate, self.u_error
        return {
            r: _rate(r * c, r * (c + w) + (1 - r) * f) if self.returns and self.unseen else None
            for r in (0.01, 0.10, 0.50)
        }


@dataclass(frozen=True, slots=True)
class Table:
    """Scoreable means an observation and a prediction, including abstentions."""

    planned: int
    attempted: int
    valid: int
    scoreable: int
    dispositions: Mapping[str, int]
    reasons: Mapping[str, int]
    unknown_reasons: Mapping[str, int]
    observed: Outcomes
    conservative: Outcomes


def _firefox_counts(slots):
    counts = Counter(s.firefox_os for s in slots)
    return MappingProxyType({os: counts[os] for os in ("Windows", "macOS")})


@dataclass(frozen=True, slots=True, eq=False)
class _Pool:
    """Identity links cells to one audit without retaining visit or household aliases."""

    size: int
    source: str
    firefox_by_arm: Mapping[str, Mapping[str, int]]
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Audit:
    """Independent evaluator only. One projected manifest for one frozen pool and time.

    Map visit IDs to distinct randomized scoring IDs only for eligible visits. Include
    empty references for failed anchors. The coordinator must attest independent
    recruitment and verification, including U newness, chronology and review of
    attrition for systematic selection. No pilot label supplies this evidence.
    """

    manifest: Manifest = field(repr=False)
    record_ids: Mapping[str, str] = field(repr=False)
    source: str
    population: str
    frozen_pool: bool
    independent: bool
    selection_reviewed: bool
    pool: _Pool = field(init=False, repr=False)

    def __post_init__(self):
        if type(self.manifest) is not Manifest or not isinstance(self.record_ids, Mapping):
            raise ValueError("Missing frozen roster or scoring assignments")
        if not _identifier(self.source) or not _identifier(self.population) or any(
            type(flag) is not bool for flag in (self.frozen_pool, self.independent, self.selection_reviewed)
        ):
            raise ValueError("Invalid audit attestation")
        ids = dict(self.record_ids)
        slots = self.manifest.rows
        if not ids.keys() <= {s.visit_id for s in slots} or not all(map(_identifier, ids.values())):
            raise ValueError("Invalid scoring assignment")
        assigned = set(ids.values())
        if len(assigned) != len(ids) or any(
            alias in assigned for s in slots
            for alias in (s.visit_id, s.unit_id, s.device_id, s.household_id)
        ):
            raise ValueError("Repeated scoring ID or overlap with coordinator aliases")
        object.__setattr__(self, "record_ids", MappingProxyType(ids))
        anchors = [s for s in slots if s.case is None and s.visit_id in ids]
        quotas = Counter((s.role, s.platform) for s in anchors)
        issues = []
        if self.population != "representative" or any(s.split != "blind" for s in slots):
            issues.append("A representative blind roster is required")
        if not self.independent:
            issues.append("Independent trials are unverified")
        if not self.selection_reviewed:
            issues.append("Selection bias has not been ruled out")
        if not self.frozen_pool or len({s.checkpoint for s in slots if s.case}) != 1:
            issues.append("One frozen pool at one checkpoint is required")
        # Manifest prevents duplicate cells. Distractor-only anchors have no returns.
        returns = Counter(s.unit_id for s in slots if s.network)
        if any(n != 2 for n in returns.values()):
            issues.append("Designated returns need both scheduled network conditions")
        if len(anchors) != sum(s.case is None for s in slots):
            issues.append("Missing anchor assignments")
        if len(quotas) != 2 * len(PLATFORMS) or len(set(quotas.values())) != 1:
            issues.append("Enrollment quotas are unbalanced")
        firefox = {role: _firefox_counts(s for s in anchors if s.role == role)
                   for role in ("normal", "private")}
        pool = _Pool(len(anchors), self.source, MappingProxyType(firefox), tuple(issues))
        object.__setattr__(self, "pool", pool)

    def check(self, case, rows, decisions):
        """Compare eligible labels to the whole scheduled cell, never to predictions."""
        issues = []
        ids = self.record_ids
        slots = [s for s in self.manifest.rows if s.case == case]
        assignments = {ids[s.visit_id]: s for s in slots if s.visit_id in ids}
        refs = {s.unit_id: ids[s.visit_id] for s in self.manifest.rows
                if s.case is None and s.visit_id in ids}
        if len({s.household_id for s in slots}) != len(slots):
            issues.append(f"{case} repeats a household")
        if case != "U" and len(assignments) > self.pool.size // 2:
            issues.append(f"{case} exceeds pool capacity")
        if (Counter(r.platform for r in rows) != Counter(s.platform for s in slots)
                or assignments.keys() != {r.id for r in rows if r.id is not None}):
            issues.append(f"{case} does not cover the frozen roster")
        if any(r.platform != assignments[r.id].platform
               or r.expected_ref != refs.get(assignments[r.id].unit_id)
               for r in rows if r.id in assignments):
            issues.append(f"{case} has inconsistent reference or platform assignments")
        pool = set(refs.values()) | {None}
        if any(decisions[r.id].ref_id not in pool for r in rows if r.id in decisions):
            issues.append(f"{case} includes a link outside the frozen pool")
        return tuple(issues), _firefox_counts(slots), _firefox_counts(assignments.values())


@dataclass(frozen=True, slots=True)
class Counts:
    case: str | None
    total: Table
    by_platform: Mapping[str, Table]
    pool: _Pool | None
    issues: tuple[str, ...]
    firefox_planned: Mapping[str, int] | None
    firefox_valid: Mapping[str, int] | None

    @property
    def pool_size(self):
        return self.pool.size if self.pool else None


def _table(rows, decisions):
    statuses, reasons, unknowns = Counter(), Counter(), Counter()
    correct = wrong = return_unknown = false_links = u_unknown = 0
    scoreable = lost_returns = unresolved_u = 0
    for row in rows:
        statuses[row.status] += 1
        if row.reason:
            reasons[row.reason] += 1
        unseen = row.case == "U"
        if row.status not in _ELIGIBLE:
            if row.attempted:
                unresolved_u += unseen
                lost_returns += not unseen
            continue
        decision = decisions.get(row.id)
        failed = row.status == "collection_failed"
        if failed and decision and decision.ref_id is not None:
            raise ValueError("Cannot link a failed collection")
        scoreable += not failed and decision is not None
        if not decision or decision.ref_id is None:
            reason = decision.reason if decision else "missing_decision"
            unknowns["collection_failed" if failed else reason] += 1
            u_unknown += unseen
            return_unknown += not unseen
        elif unseen:
            false_links += 1
        elif decision.ref_id == row.expected_ref:
            correct += 1
        else:
            wrong += 1
    observed = Outcomes(correct, wrong, return_unknown, false_links, u_unknown)
    conservative = Outcomes(correct, wrong, return_unknown + lost_returns,
                            false_links + unresolved_u, u_unknown)
    valid = observed.returns + observed.unseen
    return Table(len(rows), valid + lost_returns + unresolved_u, valid, scoreable,
                 MappingProxyType(statuses), MappingProxyType(reasons), MappingProxyType(unknowns),
                 observed, conservative)


def _validate_join(truth, decisions, audit):
    if type(truth) not in (tuple, list) or not isinstance(decisions, Mapping):
        raise ValueError("Expected a fixed trial list and decision mapping")
    if audit is not None and type(audit) is not Audit:
        raise ValueError("Expected an independent audit")
    ids = set()
    for row in truth:
        if type(row) is not Trial or row.id in ids:
            raise ValueError("Invalid label or duplicate query")
        if row.id is not None:
            ids.add(row.id)
    if not decisions.keys() <= ids or any(type(d) is not Decision for d in decisions.values()):
        raise ValueError("Unexpected or invalid decision")


def _summarize(truth, decisions, case, audit):
    groups = {p: [] for p in PLATFORMS}
    for row in truth:
        groups[row.platform].append(row)
    tables = {p: _table(rows, decisions) for p, rows in groups.items()}
    checks = audit.check(case, truth, decisions) if audit and case else ((), None, None)
    return Counts(case, _table(truth, decisions), MappingProxyType(tables),
                  audit.pool if audit else None, *checks)


def summarize(truth: list[Trial], decisions: dict[str, Decision], *,
              case: str | None = None, audit: Audit | None = None) -> Counts:
    """Left join from the schedule. Mixed reports and empty unnamed reports have case None."""
    _validate_join(truth, decisions, audit)
    cases = {row.case for row in truth}
    if case is not None and (case not in CASES or cases - {case}):
        raise ValueError("Inconsistent case")
    if len(cases) == 1:
        case = cases.pop()
    return _summarize(truth, decisions, case, audit)


def summarize_cases(truth: list[Trial], decisions: dict[str, Decision], *,
                    audit: Audit | None = None) -> dict[str, Counts]:
    """Keep all five cells visible, even if no volunteers attempted a visit."""
    _validate_join(truth, decisions, audit)
    return {case: _summarize([row for row in truth if row.case == case], decisions, case, audit)
            for case in CASES}
