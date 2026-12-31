"""Exact methods on opaque classes. Keep all baseline hits for the challenger."""
from hashlib import sha256

from study.exact import ExactIndex
from study.types import Decision, Group, Observation, Reference
from .types import Reading, check


def legacy(value):
    # Each available pair has a fixed width. No component can fill another's slot.
    groups = tuple(Group("available", sha256("".join(pair).encode()).hexdigest())
                   if pair else Group("absent") for pair in value.groups)
    return Observation(1, (*groups, Group("skipped")))


def exact(method, query, pool):
    check(type(query) is Reading and method in ("C4", "C4M", "C3"))
    check(all(type(v) is Reading and type(k) is str and k for k, v in pool.items()))
    base = "C3" if method == "C3" else "C4"
    key = query.key(base)
    hits = [h for h, ref in pool.items() if key and ref.key(base) == key]
    if key is None:
        result = Decision(None, "missing")
    elif method == "C4M" and query.major is None:
        result = Decision(None, "missing_major")
    elif method == "C4M" and any(pool[h].major is None for h in hits):
        result = Decision(None, "missing_rival_major")
    else:
        if method == "C4M":
            hits = [h for h in hits if pool[h].major == query.major]
        result = (Decision(hits[0], "unique") if len(hits) == 1
                  else Decision(None, "tie" if hits else "no_match"))
    if method == "C4":
        refs = tuple(Reference(h, legacy(r)) for h, r in pool.items())
        indexed = ExactIndex(refs, canvas=False)(legacy(query))
        check(indexed == result)
        return indexed
    return result
