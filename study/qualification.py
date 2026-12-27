"""Fixed-sample, one-sided exact checks for the independent evaluator."""

import math
from collections.abc import Mapping
from dataclasses import astuple, dataclass, replace
from decimal import Context, Decimal, localcontext
from types import MappingProxyType

from .manifest import PLATFORMS
from .metrics import CASES, Counts, Outcomes


def upper_error(n: int, errors: int, family: int = 5) -> float | None:
    """Upper Clopper-Pearson error rate at alpha = 0.05 / family, undefined for n=0."""
    if (any(type(x) is not int for x in (n, errors, family))
            or not 0 <= errors <= n or family < 1):
        raise ValueError("Invalid binomial sample or family")
    if not n:
        return None
    if errors == n:
        return 1.0
    if not errors:
        return -math.expm1(-math.log(20 * family) / n)

    # Above the sample rate, terms in the lower tail decrease going backwards.
    # Starting at the observed count avoids underflow at zero for large samples.
    with localcontext(Context(prec=36)):
        alpha = Decimal(1) / (20 * family)
        coefficient = Decimal(math.comb(n, errors))
        low, high = Decimal(errors) / n, Decimal(1)
        for _ in range(80):
            p = (low + high) / 2
            q = 1 - p
            term = tail = coefficient * p**errors * q**(n - errors)
            odds = q / p
            for j in range(errors, 0, -1):
                term = term * j * odds / (n - j + 1)
                if tail + term == tail:
                    break
                tail += term
            if tail < alpha:
                high = p
            else:
                low = p
        return float(high)


@dataclass(frozen=True, slots=True)
class Verdict:
    """Lower correct-return bounds and upper U false-link bounds, when justified."""

    status: str
    family: int
    bounds: Mapping[str, float | None]
    conservative_bounds: Mapping[str, float | None]
    reasons: tuple[str, ...]


def _firefox_balanced(counts):
    return counts["Windows"] - counts["macOS"] in (0, 1)


def _reconciles(cell):
    """Each case has exactly one query type, with the same outcomes at both levels."""
    unseen = cell.case == "U"
    tables = (cell.total, *cell.by_platform.values())
    for stage, denominator in (("observed", "valid"), ("conservative", "attempted")):
        rows = []
        for table in tables:
            outcome, n = getattr(table, stage), getattr(table, denominator)
            if type(outcome) is not Outcomes or type(n) is not int:
                return False
            values = astuple(outcome)
            if any(type(v) is not int or v < 0 for v in values):
                return False
            if (outcome.returns, outcome.unseen) != ((0, n) if unseen else (n, 0)):
                return False
            rows.append(values)
        if any(total != sum(parts) for total, *parts in zip(*rows)):
            return False
    for table in tables:
        lost = table.attempted - table.valid
        observed = table.observed
        expected = replace(observed, false_links=observed.false_links + (lost if unseen else 0),
                           return_unknown=observed.return_unknown + (0 if unseen else lost))
        if lost < 0 or table.conservative != expected:
            return False
    return True


def _quota_issues(cell):
    if set(cell.by_platform) != set(PLATFORMS):
        yield f"{cell.case} is missing a platform"
        return
    for stage in ("planned", "attempted", "valid"):
        n = getattr(cell.total, stage)
        if not n or any(getattr(t, stage) * len(PLATFORMS) != n for t in cell.by_platform.values()):
            yield f"{cell.case} {stage} platform quotas are incomplete"
    for stage, counts in (("planned", cell.firefox_planned), ("valid", cell.firefox_valid)):
        if counts is not None and not _firefox_balanced(counts):
            yield f"{cell.case} {stage} Firefox split is unbalanced"
    # Unresolved attempts and non-attempts have no scoring ID to join to an OS.
    # The attempted subset is known only when it equals one of the two checked sets.
    firefox = cell.by_platform["Desktop Firefox"]
    if firefox.attempted not in (firefox.planned, firefox.valid):
        yield f"{cell.case} attempted Firefox split cannot be verified"


def qualify(counts: dict[str, Counts], family: int) -> Verdict:
    """Screen one pool and checkpoint. A numerical pass supplies no authority to serve."""
    if type(family) is not int or family < len(CASES):
        raise ValueError("Allocate at least five one-sided bounds")
    if counts.keys() - set(CASES) or any(type(c) is not Counts for c in counts.values()):
        raise ValueError("Unknown or invalid cell")

    pools = {cell.pool for cell in counts.values()}
    exploratory = not pools or any(pool is None or pool.source != "field" for pool in pools)
    reasons = []
    if exploratory:
        reasons.append("Independent field evidence is unavailable")
    if len(pools) > 1:
        reasons.append("Cells do not share one frozen pool")
    for pool in pools:
        if pool:
            reasons.extend(pool.issues)
    for case in CASES:
        if case not in counts or counts[case].case != case:
            reasons.append(f"{case} is missing or mislabeled")
        else:
            reasons.extend(counts[case].issues)
    audited = not reasons
    for pool in pools:
        if pool and any(not _firefox_balanced(c) for c in pool.firefox_by_arm.values()):
            reasons.append("Enrollment Firefox split is unbalanced")

    bounds, conservative = dict.fromkeys(CASES), dict.fromkeys(CASES)
    failed = False
    for case in CASES:
        cell = counts.get(case)
        if not cell or cell.case != case:
            continue
        if not _reconciles(cell):
            reasons.append(f"{case} outcomes do not reconcile with coverage and platform counts")
            continue
        if not cell.total.valid:
            reasons.append(f"{case} has no valid attempts")
        reasons.extend(_quota_issues(cell))
        for label, result, output in (
            ("observed", cell.total.observed, bounds),
            ("conservative", cell.total.conservative, conservative),
        ):
            unseen = case == "U"
            n = result.unseen if unseen else result.returns
            errors = result.false_links if unseen else n - result.correct
            if not audited or not n:
                continue
            limit = 1000 if unseen else 10
            if label == "observed" and errors * limit >= n:
                failed = True
            upper = upper_error(n, errors, family)
            output[case] = upper if unseen else 1 - upper
            # For independent unequal risks the fixed-quota comparison also
            # requires errors <= n * boundary - 1. Keep that test integral.
            if (errors + 1) * limit > n or upper >= 1 / limit:
                reasons.append(f"{case} {label} bound does not clear the target")

    if audited and (None in bounds.values() or None in conservative.values()):
        reasons.append("All observed and conservative bounds are required")
    status = "inconclusive" if reasons else "numerical_pass"
    if exploratory:
        status = "exploratory"
    elif failed:
        status = "fail"
    return Verdict(status, family, MappingProxyType(bounds), MappingProxyType(conservative),
                   tuple(dict.fromkeys(reasons)))
