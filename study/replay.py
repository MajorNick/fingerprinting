"""Blinded offline evaluation against one frozen reference pool."""

from collections.abc import Callable

from .types import Decision, Observation, Reference

# Bind a frozen pool once. The resulting stateless scorer gets one observation.
Rule = Callable[[tuple[Reference, ...]], Callable[[Observation], Decision]]


def reference_ids(pool: tuple[Reference, ...]) -> frozenset[str]:
    """Validate the frozen pool, including enrollments with no usable evidence."""
    if type(pool) is not tuple or any(type(ref) is not Reference for ref in pool):
        raise ValueError("Expected a tuple of references")
    ids = frozenset(ref.ref_id for ref in pool)
    if len(ids) != len(pool):
        raise ValueError("Repeated reference ID")
    return ids


def replay(queries: list[Observation], pool: tuple[Reference, ...], rule: Rule) -> list[Decision]:
    """Hide input order from the rule, then restore query order for the receipt join.

    For the exact control use replay(queries, pool, partial(ExactIndex, canvas=False)).
    """
    ids = reference_ids(pool)
    if type(queries) is not list or any(type(q) is not Observation for q in queries):
        raise ValueError("Expected a list of observations")
    ordered = sorted(enumerate(queries), key=lambda row: tuple(
        (group.status, group.token) for group in row[1].groups
    ))
    score = rule(tuple(sorted(pool, key=lambda ref: ref.ref_id)))
    decisions = {}
    for position, query in ordered:
        result = score(query)
        if type(result) is not Decision or (result.ref_id is not None and result.ref_id not in ids):
            raise ValueError("Invalid decision for frozen pool")
        decisions[position] = result
    return [decisions[i] for i in range(len(ordered))]
