"""Anonymous exact comparisons for the two offline Android diagnostics."""
from dataclasses import dataclass

from study.types import Decision
from .exact import exact
from .types import FIELDS, Reading, check


@dataclass(frozen=True, slots=True)
class Result:
    hits: int | None
    decision: Decision


def _counted(method, query, pool):
    decision = exact(method, query, pool)
    if decision.reason not in ("unique", "tie", "no_match"):
        return Result(None, decision)
    hits = sum(r.key(method) == query.key(method) for r in pool.values())
    check(decision.reason == ("tie" if hits > 1 else "unique" if hits else "no_match"))
    return Result(hits, decision)


def filter_major(query, pool):
    """Count every C4 hit. A missing required major leaves the survivor count unknown."""
    check(pool and query.complete and all(r.complete for r in pool.values()))
    return _counted("C4", query, pool), _counted("C4M", query, pool)


def without_languages(query, pool):
    """Evaluate the alternate rule independently against the entire same pool."""
    def key(reading):
        check(type(reading) is Reading and all(reading.values))
        return tuple(value for field, value in zip(FIELDS, reading.values, strict=True) if field != "languages")

    check(pool)
    control = _counted("C4M", query, pool)
    target = key(query)
    hits = [alias for alias, reading in pool.items() if key(reading) == target]
    choice = Decision(hits[0], "unique") if len(hits) == 1 else Decision(None, "tie" if hits else "no_match")
    return control, Result(len(hits), choice)
