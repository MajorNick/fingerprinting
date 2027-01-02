"""Predeclared Android comparisons. Never used to make the primary V6 decision."""
import secrets

from ops.v6.adjudicate import adjudicate, strictly_ordered
from ops.v6.protocol import schedule
from . import diagnostic_match, limits
from .evaluate import _pool, _random_map, _timed
from .metrics import transitions
from .types import FIELDS, check

REVISION = "android-diagnostics-1"
LOOKALIKES = (("B05-P", ("B01-S",)), ("B29-P", ("B26-S",)),
              ("B29-P", ("B25-S", "B26-S")), ("B28-P", ("B25-S", "B26-S")))
LANGUAGE_SCOPES = ("full", "chronological", "remove_own", "withheld")
ABSENT_SCOPES = ("remove_own", "withheld", "enrollment_removal")
ALTERNATE = "C4M_without_languages"


def definition():
    return dict(revision=REVISION, primary_decision=False, reject_ties=True,
                strict_only=True, incomplete_pool="unavailable",
                language=dict(control="C4M", challenger=ALTERNATE, scopes=list(LANGUAGE_SCOPES),
                              required=list(FIELDS), ignore=["languages"], challenging="relaxed_hit_when_absent",
                              reject_on=["new_wrong", "lost_correct"], gain="more_correct_full_on_complete_panel",
                              maximum="independent_replication"),
                opportunities=dict(scopes=list(ABSENT_SCOPES), denominator="assessable_c4_ties"),
                lookalikes=dict(control="C4", challenger="C4M", earlier_only=True, genuine_present=False,
                                searches=[dict(query=q, references=list(refs)) for q, refs in LOOKALIKES],
                                expected="all_references_match_c4", investigate_on="tie_to_wrong"))


def _outcome(result, names, genuine):
    if result is None or result.hits is None:
        return dict(hits=None, reason="unavailable", outcome="excluded", selected=None)
    decision = result.decision
    selected = names[decision.ref_id] if decision.ref_id is not None else None
    outcome = "unknown" if selected is None else "correct" if selected == genuine else "wrong"
    return dict(hits=result.hits, reason=decision.reason, outcome=outcome, selected=selected)


def _search(visits, query, pool, *, language):
    """Resolve eligibility and times here. Only fresh aliases and readings cross into the scorer."""
    slots, intended, blocked = pool
    genuine = query.split("-")[0]
    refs = {s: visits[s+"-S"].reading for s in slots}
    reading = visits[query].reading
    key = "C4M" if language else "C4"
    readable = sum(bool(r and r.key(key)) for r in refs.values())
    resolved = not blocked and len(refs) == intended > 0
    if not resolved:
        blocked = blocked or "incomplete_pool"
    elif not reading or not reading.key(key):
        blocked = "incomplete_query"
    elif readable != intended:
        blocked = "incomplete_pool"
    names = {}
    before = after = None
    if not blocked:
        aliases = _random_map(slots)
        names = {alias:s for s, alias in aliases.items()}
        candidates = {alias:refs[s] for alias, s in names.items()}
        score = diagnostic_match.without_languages if language else diagnostic_match.filter_major
        before, after = score(reading, candidates)
        if after.hits is None:
            blocked = after.decision.reason
    present = refs.get(genuine) is not None
    if not resolved and language and query.endswith("-P"):
        present = None
    case = dict(query=query, references=[s+"-S" for s in slots], intended=intended, readable=readable,
                actual=sum(r is not None for r in refs.values()), genuine_present=present, unavailable=blocked)
    case[key] = _outcome(before, names, genuine)
    case[ALTERNATE if language else "C4M"] = _outcome(after, names, genuine)
    return case


def _batch(visits, tasks, *, language):
    # Shuffle by search index, not query ID. A query can occur in two different searches.
    order = list(range(len(tasks)))
    secrets.SystemRandom().shuffle(order)
    answers = {i:_search(visits, *tasks[i], language=language) for i in order}
    return [answers[i] for i in range(len(tasks))]


def _language_scope(visits, pools, absent):
    cases = {case["query"]:case for case in _batch(visits, list(pools.items()), language=True)}
    before = {q:c["C4M"] for q,c in cases.items()}
    after = {q:c[ALTERNATE] for q,c in cases.items()}
    changes = transitions(before, after)
    changes.update(
        gained_from_no_match=[q for q in changes["gained_correct"] if before[q]["reason"] == "no_match"],
        new_ties=sorted(q for q in cases if before[q]["reason"] != "tie" and after[q]["reason"] == "tie"),
        residual_wrong=sorted(q for q in cases if after[q]["outcome"] == "wrong"))
    for name in ("gained_from_no_match", "new_ties", "residual_wrong"):
        changes["counts"][name] = len(changes[name])
    available = len(cases) - len(changes["unavailable"])
    result = dict(planned=len(cases), available=available, cases=cases, changes=changes)
    if absent:
        check(all(not c["genuine_present"] for c in cases.values()))
        count = sum(bool(a["hits"]) for a in after.values())
        result.update(challenging=count, absent_original="exercised" if count else "inconclusive")
    return result


def _language(visits, pools, complete, synthetic):
    scopes = {name:_language_scope(visits, pools[name], name in ABSENT_SCOPES) for name in LANGUAGE_SCOPES}
    changes = [s["changes"] for s in scopes.values()]
    if any(c["new_wrong"] or c["lost_correct"] for c in changes):
        result = "reject"
    elif not complete or any(c["unavailable"] for c in changes):
        result = "inconclusive"
    elif scopes["full"]["changes"]["gained_correct"]:
        result = "independent_replication"
    else:
        result = "no_gain"
    challenged = any(s.get("challenging") for s in scopes.values())
    return dict(scopes=scopes, disposition="simulation_only" if synthetic else result,
                illustration=result if synthetic else None, absent_original="exercised" if challenged else "inconclusive")


def _absent_cases(visits, tasks):
    cases = _batch(visits, tasks, language=False)
    for case in cases:
        check(case["genuine_present"] is False)
        for name, field in (("C4", "c4_hits"), ("C4M", "c4m_hits")):
            outcome = case[name]
            case[field] = outcome["hits"]
            case[name] = "wrong" if outcome["outcome"] == "wrong" else outcome["reason"]
        case["tie_to_wrong"] = case["C4"] == "tie" and case["C4M"] == "wrong"
    return cases


def _opportunities(cases):
    ties = [c for c in cases if c["C4"] == "tie"]
    usable = sum(c["C4M"] != "unavailable" for c in ties)
    wrong = sum(c["tie_to_wrong"] for c in ties)
    return dict(planned=len(cases), unavailable=sum(c["C4M"] == "unavailable" for c in cases),
                c4_unavailable=sum(c["c4_hits"] is None for c in cases),
                c4_zero=sum(c["c4_hits"] == 0 for c in cases), c4_one=sum(c["c4_hits"] == 1 for c in cases),
                c4_two_or_more=len(ties), ties_unavailable=len(ties)-usable, assessable_ties=usable,
                tie_to_wrong=wrong, tie_to_wrong_rate=wrong/usable if usable else "no opportunities")


def _lookalikes(visits):
    # A list preserves both B29 searches. Only the specified earlier starts may be used.
    tasks = []
    for q, refs in LOOKALIKES:
        at = visits[q].at
        earlier = at is not None and all(visits[r].at is not None and visits[r].at < at for r in refs)
        pool = ([r.split("-")[0] for r in refs], len(refs), None if earlier else "earlier_unverified")
        tasks.append((q, pool))
    cases = _absent_cases(visits, tasks)
    for case in cases:
        expected = case["intended"]
        case.update(expected_c4=expected, informative=case["c4_hits"] == expected and not case["unavailable"])
    counts = _opportunities(cases)
    return dict(cases=cases, distinct_queries=len({c["query"] for c in cases}), **counts,
                two_candidate_evidence="exercised" if counts["assessable_ties"] else "inconclusive",
                investigate=counts["tie_to_wrong"] > 0)


def diagnose(rows, build, scope, *, source, incomplete=False):
    check(source in ("synthetic", "supervised") and type(incomplete) is bool)
    plan = schedule("android")
    visits = adjudicate("android", rows, build, scope)
    complete = (not incomplete and strictly_ordered(visits)
                and all(v.reading and v.reading.key("C4M") for v in visits.values()))
    starts = [r["slot"] for r in plan if r["visits"] == "SRP"]
    queries = [s+"-P" for s in starts]
    held = [r["slot"]+"-H" for r in plan if r["visits"] == "H"]
    pools = dict(full=_pool(starts, queries), chronological=_timed(starts, visits, queries),
                 remove_own=_pool(starts, queries, True),
                 withheld=_timed(starts, visits, held, all_required=True),
                 enrollment_removal=_pool(starts, [s+"-S" for s in starts], True))
    opportunities = {name:_opportunities(_absent_cases(visits, list(pools[name].items())))
                     for name in ABSENT_SCOPES}
    return dict(panel="android", source=source, revision=REVISION, complete=complete, **limits(),
                language=_language(visits, pools, complete, source == "synthetic"),
                lookalikes=_lookalikes(visits), opportunities=opportunities)
