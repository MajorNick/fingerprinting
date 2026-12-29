"""Only the reviewed release tables and invented examples may leave this module."""
from pathlib import Path

from ops import require
from study.v5 import validate as validate_metrics
from . import history
from .protocol import checksum, encode

# Reviewed public dataset including all nested keys. A changed adapter must
# undergo a new disclosure review before it can publish a different dataset.
_PUBLIC_RELEASE = "06c6dd0c31d3b14774dbff6faf471830a620e1128819ddc3c18e1c79a6c3028f"


def validate(data):
    """Check the full recount against the frozen table, including the calculated limits."""
    try:
        require(type(data) is dict and data["field"]["measured"] == 0)
        for r in data["supervised"]:
            require(0 <= r["accepted"] <= r["planned"])
            require(sum(c["planned"] for c in r["cells"]) ==
                    sum(sum(row.values()) for row in r["matrix"].values()))
            for c in r["cells"]:
                require(0 <= c["equal"] <= c["complete"] <= c["observed"] <= c["planned"])
                require(c["five"] is None if r["version"] == "V4" else 0 <= c["five"] <= c["equal"])
        for p in data["pairs"]:
            require(p["correct"] + p["wrong"] + p["unknown"] == 2*p["pairs"] == p["n"])
            require(p["unknown"] == p["tie"]+p["no_match"] and p["repeat"] == p["correct"]+p["tie"])
        for sim in data["synthetic"].values():
            require(sim["source"] == "synthetic" and sim["may_advance"] is False)
            validate_metrics(sim["metrics"])
        for case, old in data["control"].items():
            current = data["synthetic"]["challenge"]["metrics"]["cases"][case]
            require(all(current[k] == old[k] for k in ("correct", "wrong", "unknown", "false_links")))
        require(checksum(data) == _PUBLIC_RELEASE)
    except (KeyError, AttributeError, TypeError, OverflowError, ValueError):
        raise ValueError("Unverified evidence") from None


def html() -> str:
    data = history.evidence()
    validate(data)
    raw = encode(data).decode("ascii")
    raw = raw.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    require(template.count("@EVIDENCE@") == 1)
    return template.replace("@EVIDENCE@", raw)
