"""Build the self-contained V3 report from the two approved aggregate sources."""

from itertools import product
import json
import math
from pathlib import Path
import sys

from study.v3 import aggregate_count as _count, coverage, example


SAMPLES = (("earlier", "iOS"), ("earlier", "macOS"), ("v2", "iOS"))
HISTORY = ("n", "five", "four", "three", "incomplete", "display_diff", "drawing_diff")
OUTCOMES = ("correct", "wrong", "return_unknown", "false_links", "u_unknown")
METHODS = ("exact_no_canvas", "exact_with_canvas",
           "two_state_no_canvas", "two_state_with_canvas", "two_state_core",
           "three_state_no_canvas", "three_state_with_canvas", "three_state_core")
CHALLENGES = ("display_only", "private_changes", "new_display_only", "drawing_only",
              "identical", "never_enrolled")


def _history(rows):
    # Only fixed choices and counts can enter the file. In particular, never
    # embed the operator log, case handles, free text, or the individual visits.
    expected = {(c, p, start, step, fresh)
                for (c, p), start, step, fresh in product(
                    SAMPLES, ("normal", "private"), ("r1", "r2"), (False, True))}
    fields = ("cohort", "platform", "start", "step", "fresh_only")
    output = []
    for row in rows:
        key = tuple(row[k] for k in fields)
        if key not in expected or type(key[-1]) is not bool:
            raise ValueError("Unexpected Safari group")
        expected.remove(key)
        buckets = {b: {field: _count(row["address"][b][field]) for field in HISTORY}
                   for b in ("same", "diff", "unverified")}
        totals = {field: _count(row[field]) for field in HISTORY}
        if any(sum(b[field] for b in buckets.values()) != value for field, value in totals.items()):
            raise ValueError("Address totals must cover all recorded comparisons")
        output.append({**dict(zip(fields, key)), **totals, "address": buckets})
    if expected:
        raise ValueError("Incomplete Safari breakdown")
    return output


def _scenario(panel):
    if panel["verdict"] != "unqualified":
        raise ValueError("Expected an exploratory comparison")
    totals = coverage(panel)
    variants = {}
    for name in METHODS:
        variant = panel["variants"][name]
        counts = {k: _count(variant["observed"][k]) for k in OUTCOMES}
        if (counts["correct"] + counts["wrong"] + counts["return_unknown"] != totals["eligible"]
                or counts["false_links"] + counts["u_unknown"] != totals["unseen"]):
            raise ValueError("Outcomes must cover all eligible queries")
        counts["ties"] = _count(variant["unknown_reasons"].get("tie", 0))
        variants[name] = counts
    changes = panel["paired"]["two_state_core_vs_two_state_no_canvas"]
    comparison = {key: _count(changes[key]) for key in
                  ("gained", "lost", "false_links_added", "false_links_removed")}
    return dict(size=_count(panel["pool_size"]), coverage=totals,
                variants=variants, without_display=comparison)


def aggregate(history, sample):
    """Select just the anonymous data displayed by this version of the report."""
    if sample["synthetic"] is not True or sample["verdict"] != "unqualified":
        raise ValueError("Only the synthetic V3 rehearsal is supported")
    settings = sample["evaluation"]["weighted"]
    thresholds = {key: settings[key] for key in ("minimum", "gap")}
    if not all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in thresholds.values()):
        raise ValueError("Expected positive demonstration thresholds")
    scenarios = {name: _scenario(sample["stress"][name]) for name in CHALLENGES}
    scenarios["evaluation"] = _scenario(sample["evaluation"])
    return dict(history=_history(history["rows"]), synthetic=True, verdict="unqualified",
                fit_size=_count(sample["fit_size"]), thresholds=thresholds, scenarios=scenarios)


def data():
    from .safari import report

    return aggregate(report(), example())


def html():
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = json.dumps(data(), allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("<!--aggregate-data-->", payload)


if __name__ == "__main__":
    sys.stdout.write(html())
