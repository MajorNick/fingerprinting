"""Group all members of each old collision together and never train on a probe."""
import secrets
from .types import check
from .weighted import fit


def partitions(plan, visits):
    for label in "ABC":
        test = [r["slot"] for r in plan if r["fold"] == label and r["visits"] == "SRP"]
        held = [r["slot"] for r in plan if r["fold"] == label and r["visits"] == "H"]
        train = [r["slot"] for r in plan if r["fold"] != label and r["visits"] == "SRP"]
        check((len(test), len(held), len(train)) == (5, 1, 10))
        check(len(set(train + test + held)) == 16)
        paired = [(visits[s+"-S"].reading, visits[s+"-P"].reading) for s in train]
        available = [(a, b) for a, b in paired if a and b]
        secrets.SystemRandom().shuffle(available)
        model = fit(available) if len(available) == 10 else None
        yield label, test, held, model, dict(available=model is not None, training=len(available),
                                            support=model.support if model else {})
