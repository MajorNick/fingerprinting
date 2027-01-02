"""A run commitment independent of the release build, software policy and private wave."""
from base64 import b32encode
from hashlib import sha256
import json
import re

from ops import require
from study.v6 import diagnostics
from .protocol import canonical, manifest

REVISION = "v6-procedure-1"


def register(plan, label, source, operation, choices):
    require(type(label) is str and re.fullmatch(r"v6-[a-f0-9]{16}", label))
    require((source, operation, choices) in (
        ("synthetic", "synthetic", "synthetic"), ("supervised", "manual", "fresh"),
        ("supervised", "assisted", "fresh"), ("supervised", "assisted", "standing")))
    primary = {k: plan[k] for k in ("analysis", "components", "fields", "policy", "collision_pairs")}
    primary["groups"] = {s["slot"]: s["fold"] or s["pair"] for s in plan["schedule"]}
    comparisons = dict(primary=primary)
    if plan["panel"] == "android":
        comparisons["diagnostics"] = diagnostics.definition()
    # Normalize tuples to the same lists that the durable ledger reads back.
    body = dict(revision=REVISION, run_label=label, panel=plan["panel"], source=source,
                operation=operation, choices=choices, planned_positions=list(plan["positions"]),
                comparisons=json.loads(canonical(comparisons)))
    # Lower-case base32 keeps this public checksum distinct from uppercase slots and private hex tags.
    checksum = b32encode(sha256(canonical(body)).digest()).decode().lower().rstrip("=")
    return dict(body, digest="sha256-base32-"+checksum)


def matches(state):
    proc = state["procedure"]
    plan = manifest(state["panel"])
    expected = register(plan, proc["run_label"], state["source"], proc["operation"], proc["choices"])
    return (state["registration"] == expected["digest"] and canonical(proc) == canonical(expected)
            and state["planned"] == plan["positions"] and canonical(state["schedule"]) == canonical(plan["schedule"]))


def summary(proc):
    return {k: proc[k] for k in ("run_label", "revision", "source", "operation", "choices", "digest")}
