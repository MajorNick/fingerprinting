"""Render fixed aggregate fields and the blank schedule. No participant records."""
import json
from pathlib import Path

from study.metrics import CASES
from . import require
from .v4_protocol import ISSUES, schedule

STATES = {"valid": "collected", "collection_failed": "collection failed",
          "deviation": "deviation", "unverified": "unverified", "withdrawn": "withdrawn",
          "expired": "expired", "no_show": "no show", "declined": "declined"}
ABSTENTIONS = {"tie": "tie", "no_match": "no match", "missing": "missing group",
               "collection_failed": "collection failed"}
POOLS = ("all", "normal", "private")
SIZES = ("planned", "verified", "unique", "ambiguous", "incomplete")
OUTCOMES = ("correct", "wrong", "unknown", "false_links", "conservative_errors",
            "conservative_total")


def _counts(record, keys, limit=8):
    require(isinstance(record, dict) and record.keys() <= set(keys))
    require(all(type(v) is int and 0 <= v <= limit for v in record.values()))


def _pool(items, complete, anchors):
    require(items.keys() == set(POOLS))
    for name, row in items.items():
        require(row.keys() == {*SIZES, "ceiling"})
        _counts({k: row[k] for k in SIZES}, SIZES)
        require(row["planned"] == (8 if name == "all" else 4))
        require(row["unique"] + row["ambiguous"] + row["incomplete"] ==
                row["verified"] <= row["planned"])
        if complete:
            require(type(row["ceiling"]) is float and row["ceiling"] == row["unique"] / row["planned"])
        else:
            require(row["ceiling"] is None)
    for field in SIZES:
        require(items["all"][field] == items["normal"][field] + items["private"][field])
    verified = anchors.get("valid", 0) + anchors.get("collection_failed", 0)
    require(items["all"]["verified"] == verified and complete == (verified == 8))


def _case(key, row, counts, complete):
    sizes = ("planned", "attempted", "valid", "scoreable")
    require(row.keys() == {*sizes, "reasons", *OUTCOMES})
    _counts({k: row[k] for k in sizes}, sizes, 4)
    _counts(row["reasons"], ABSTENTIONS, 4)
    eligible = counts.get("valid", 0) + counts.get("collection_failed", 0)
    attempted = eligible + counts.get("deviation", 0) + counts.get("unverified", 0)
    require(row["planned"] == 4 and row["valid"] == eligible and row["attempted"] == attempted)
    if not complete:
        require(all(row[k] is None for k in OUTCOMES) and row["scoreable"] == 0 and not row["reasons"])
        return
    _counts({k: row[k] for k in OUTCOMES}, OUTCOMES, 4)
    require(row["scoreable"] == counts.get("valid", 0))
    require(row["unknown"] == sum(row["reasons"].values()))
    require(row["reasons"].get("collection_failed", 0) == counts.get("collection_failed", 0))
    require(row["correct"] + row["wrong"] + row["unknown"] + row["false_links"] == eligible)
    require(row["conservative_total"] == attempted)
    if key == "U":
        require(row["correct"] == row["wrong"] == 0)
        require(row["conservative_errors"] == attempted - row["unknown"])
    else:
        require(row["false_links"] == 0)
        require(row["conservative_errors"] == attempted - row["correct"])


def _validate(data):
    require(data.keys() == {"verdict", "source", "pool_complete", "enrollment", "cases",
                            "coverage", "issues"})
    require(data["source"] in ("operator", "synthetic") and data["verdict"] == "unqualified")
    require(type(data["pool_complete"]) is bool)
    all_cases = data["cases"] is not None
    coverage = data["coverage"]
    require(coverage.keys() == ({"anchor", *CASES} if all_cases else {"anchor"}))
    for key, counts in coverage.items():
        _counts(counts, STATES)
        require(sum(counts.values()) == (8 if key == "anchor" else 4))
    require(data["issues"].keys() <= coverage.keys())
    for key, flags in data["issues"].items():
        _counts(flags, ISSUES)
        require(sum(flags.values()) <= sum(coverage[key].values()))
    _pool(data["enrollment"], data["pool_complete"], coverage["anchor"])
    if all_cases:
        require(data["cases"].keys() == set(CASES))
        for key in CASES:
            _case(key, data["cases"][key], coverage[key], data["pool_complete"])


def validate(data):
    """Reject malformed aggregate data before either renderer formats it."""
    try:
        _validate(data)
    except (ValueError, TypeError, AttributeError, KeyError):
        raise ValueError("Invalid aggregate challenge report") from None


def html(data):
    validate(data)
    page = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    for name, payload in (("audit", data), ("schedule", schedule())):
        encoded = json.dumps(payload, allow_nan=False, separators=(",", ":"),
                             sort_keys=True).replace("<", "\\u003c")
        page = page.replace("{{" + name + "}}", encoded)
    return page
