"""Offline exact control."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import InitVar, dataclass, field
from types import MappingProxyType

from .replay import reference_ids
from .types import Decision, Group, Observation, Reference


def exact_exhaustive(query: Observation, pool: tuple[Reference, ...], canvas: bool) -> Decision:
    """Check every candidate independently for comparison with the index."""
    reference_ids(pool)
    if type(query) is not Observation or type(canvas) is not bool:
        raise ValueError("Expected an observation and a boolean canvas setting")
    count = 5 if canvas else 4
    if any(group.status != "available" for group in query.groups[:count]):
        return Decision(None, "missing")
    hits = [
        ref.ref_id for ref in pool
        if all(ref.observation.groups[i].token == query.groups[i].token for i in range(count))
    ]
    if not hits:
        return Decision(None, "no_match")
    if len(hits) > 1:
        return Decision(None, "tie")
    return Decision(hits[0], "unique")


@dataclass(frozen=True, slots=True, eq=False)
class ExactIndex:
    """Bind one pool once. Incomplete references stay in a never-matched bucket."""

    pool: InitVar[tuple[Reference, ...]]
    canvas: bool
    pool_size: int = field(init=False)
    _buckets: Mapping[tuple[Group, ...] | None, tuple[str, ...]] = field(init=False, repr=False)

    def __post_init__(self, pool: tuple[Reference, ...]):
        reference_ids(pool)
        if type(self.canvas) is not bool:
            raise ValueError("Expected a boolean canvas setting")
        buckets = defaultdict(list)
        for ref in pool:
            buckets[self._key(ref.observation)].append(ref.ref_id)
        frozen = MappingProxyType({key: tuple(ids) for key, ids in buckets.items()})
        object.__setattr__(self, "_buckets", frozen)
        object.__setattr__(self, "pool_size", len(pool))

    def _key(self, observation: Observation) -> tuple[Group, ...] | None:
        groups = observation.groups if self.canvas else observation.groups[:4]
        return groups if all(g.status == "available" for g in groups) else None

    def __call__(self, query: Observation) -> Decision:
        if type(query) is not Observation:
            raise ValueError("Expected an observation")
        key = self._key(query)
        if key is None:
            return Decision(None, "missing")
        hits = self._buckets.get(key, ())
        if len(hits) == 1:
            return Decision(hits[0], "unique")
        return Decision(None, "tie" if hits else "no_match")


def exact(query: Observation, pool: tuple[Reference, ...], canvas: bool) -> Decision:
    """One-off comparison. Reuse ExactIndex for a batch of queries."""
    return ExactIndex(pool, canvas)(query)
