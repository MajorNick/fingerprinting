"""An offline publication from fixed, non-private sources. No operator paths or inputs."""
import json
from pathlib import Path
import re

from study.v6 import limits
from study.v6.history import replay
from study.v6.metrics import summarize, transitions
from study.v6.types import check
from .protocol import PANELS, canonical, digest, schedule
from .rehearsal import rehearse

EXAMPLES = ("android/complete", "android/hidden-harm", "android/missing-rival",
            "android/interrupted", "android/unstable", "android/all-tied",
            "safari-normal/display-drift", "safari-private/all-tied")
# Review changes to input positions, pair directions and named examples before replacing this pin.
_PUBLIC_RELEASE = "46e1fa10b250ea44ad07f5abc1e953191c68f58348b31e9252c35217197bf94e"


def public():
    return dict(history=replay(), examples={k: rehearse(*k.split("/")) for k in EXAMPLES},
                supervised={p: dict(schedule=schedule(p), status="not_run", observed=0) for p in PANELS},
                live="not_run", **limits())


def validate(data):
    # Cover every field, including additional hidden fields and swaps that leave counts unchanged.
    check(digest(data) == _PUBLIC_RELEASE)
    check(data["history"]["new_measurements"] == 0 and data["live"] == "not_run")
    check(set(data["examples"]) == set(EXAMPLES))
    for key, result in data["examples"].items():
        panel, scenario = key.split("/")
        check(result["panel"] == panel and result["scenario"] == scenario and result["source"] == "synthetic")
        check(result["qualification"] == "blocked" and result["serving_enabled"] is False)
        rows = data["supervised"][panel]["schedule"]
        positions = {r["slot"]+"-"+s for r in rows for s in r["visits"]}
        check(positions == set(result["positions"]) and len(positions) == result["coverage"]["planned"])
        for view in (*result["views"].values(), *result["bands"].values()):
            methods = view["methods"]
            for method in methods.values():
                check(method == summarize(method["cases"]) and set(method["cases"]) <= positions)
            for name, change in view["changes"].items():
                a, b = name.split("-")
                check(change == transitions(methods[a]["cases"], methods[b]["cases"]))


def report():
    data = public()
    validate(data)
    base = Path(__file__).parent
    page = (base/"report.html").read_text()
    page = page.replace("/*CSS*/", (base/"report.css").read_text())
    page = page.replace("/*JS*/", (base/"report.js").read_text())
    page = page.replace("/*DATA*/", canonical(data).decode().replace("<", "\\u003c"))
    check(not re.search(r"[a-f0-9]{32}|https?://|PRIVATE_CANARY|V6_KEY|V6_NONCE", page, re.I))
    return page
