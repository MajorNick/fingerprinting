"""Invented data. The optional class is an artificial symbol, never a catalog release."""
from copy import deepcopy
from hashlib import sha256
import json

from ops.roster import ROOT
from study.v6.types import FIELDS, STORAGE, check
from .protocol import COLLISION_CLASSES, positions

SCENARIOS = json.loads((ROOT/"fixtures/v6/scenarios.json").read_text())
BUILD, SCOPE = (sha256(s).hexdigest() for s in (b"synthetic build", b"synthetic scope"))
# Five anchors and one probe per invented class. No device metadata enters the symbol.
THREE_SYMBOLS = {slot: symbol for symbol, slots in (
    ("ash", ("B01", "B02", "B25", "B19", "B20", "B13")),
    ("elm", ("B26", "B17", "B03", "B18", "B29", "B04")),
    ("oak", ("B05", "B06", "B28", "B09", "B21", "B10")),
) for slot in slots}


def _symbol(name, value):
    return dict(status="available", token=sha256(f"synthetic/{name}/{value}".encode()).hexdigest())


def sample(panel, scenario):
    check(scenario in SCENARIOS)
    android = panel == "android"
    check(android or scenario not in ("missing-rival", "unstable", "hidden-harm",
                                      "three-symbol", "reduced-gallery", "retained-errors"))
    rows = {}
    for p, (plan, step) in positions(panel).items():
        i, slot = plan["order"], plan["slot"]
        if scenario == "interrupted" and (i > 2 or i == 2 and step == "P"):
            rows[p] = (dict(status="continuity_lost", issued=True, attempted=None) if i == 2
                       else dict(status="not_attempted", issued=False, attempted=False))
            continue
        cluster = next((g[0] for g in COLLISION_CLASSES if slot in g), slot) if android else slot
        other = cluster if android else plan["pair"]
        if scenario == "all-tied":
            cluster = other = "same"
        if scenario == "display-drift" and step == "P":
            cluster = "shifted" + slot
        values = [0, 0, cluster, 0, 0, other, other, 0]
        fields = {f: _symbol(f, v) for f, v in zip(FIELDS[:-1], values, strict=True)}
        major = "same" if scenario == "all-tied" else i
        if scenario == "three-symbol":
            major = THREE_SYMBOLS[slot]
        if scenario == "hidden-harm" and slot in ("B26", "B29"):
            major = "coincidence"
        if scenario == "unstable" and step == "P":
            major += 100
        fields["androidMajor"] = _symbol("androidMajor", major) if android else dict(status="skipped")
        if scenario == "missing-rival" and p == "B05-S":
            fields["androidMajor"] = dict(status="unsupported")
        if scenario == "reduced-gallery" and p == "B05-S":
            fields["depth"] = dict(status="unsupported")
        storage = dict.fromkeys(STORAGE, "empty")
        if step == "R":
            storage["cookies"] = "expected_marker_only"
        rows[p] = dict(
            status="accepted", issued=True, attempted=True,
            at=1000*i+dict(S=0, R=15, P=60 if i%2 else 330, H=0)[step],
            context=dict(mode=plan["start"] if step in "SR" else "private", continuity=True,
                         teardown=True, model=plan["model"], browser=plan["browser"], version=plan["major"]+".0"),
            build=BUILD, scope=SCOPE, consent=dict(accepted=True, revision="study-v6", androidMajor=android),
            quality=dict(marker="reload" if step == "R" else "fresh", storage=storage, phase="complete"),
            observation=dict(version=6, fields=fields))
    if scenario == "retained-errors":
        for probe, start in (("B10-H", "B09-S"), ("B13-H", "B02-S"), ("B04-H", "B03-S")):
            rows[probe]["observation"] = deepcopy(rows[start]["observation"])
    return rows


def run(panel, rows):
    from study.v6.evaluate import evaluate
    return evaluate(panel, rows, BUILD, SCOPE, source="synthetic")


def rehearse(panel, scenario):
    return dict(run(panel, sample(panel, scenario)), scenario=scenario, description=SCENARIOS[scenario])
