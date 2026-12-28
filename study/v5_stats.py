"""Statistical planning and fixed gates. These studies cannot qualify a matcher."""
from .metrics import CASES
from .qualification import upper_error


def bounds(n: int, events: int, family: int = 5) -> dict:
    """Exact independent-trial limits. Caller must establish independence first."""
    hi = upper_error(n, events, family)
    if not n:
        return dict(lower=None, upper=None, two_sided=None, quota_upper=None, quota_lower=None)
    lo = 1 - upper_error(n, n - events, family)
    # A conservative envelope for independent heterogeneous Bernoulli trials.
    # The binomial tail comparison requires k <= n*p - 1 at the boundary.
    return dict(lower=lo, upper=hi,
                two_sided=[1 - upper_error(n, n-events, 2), upper_error(n, events, 2)],
                quota_upper=min(1, max(hi, (events + 1) / n)),
                quota_lower=max(0, min(lo, (events - 1) / n)))


def assess(cases: dict, complete: bool) -> dict:
    """A clean run permits a review for the next study, never a recognition claim."""
    if cases.keys() != set(CASES) or type(complete) is not bool:
        raise ValueError("Invalid study scope")
    harm = any(c["wrong"] or c["false_links"] for c in cases.values())
    coverage = all(0 < c["planned"] == c["attempted"] == c["eligible"] ==
                   c["scoreable"] == c["compared"] for c in cases.values())
    if harm:
        stage = "stop_harm"
    elif not complete or not coverage:
        stage = "incomplete"
    elif any(10 * cases[key]["correct"] <= 9 * cases[key]["eligible"] for key in CASES[:-1]):
        stage = "stop_rate"
    else:
        stage = "review_only"
    return dict(stage=stage, qualification="blocked", wrong_return_limit=None,
                reasons=["pilot_only", "wrong_limit_unset", "no_independent_confirmation"])
