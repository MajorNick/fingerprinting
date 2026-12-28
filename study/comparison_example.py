"""Deterministic, fabricated inputs for the offline comparison command."""

import hashlib

from .manifest import CHECKPOINTS, PLATFORMS, Manifest, Slot
from .metrics import Trial
from .types import GROUP_NAMES, FitPair, Group, Observation, Reference, StudyWave


def _reading(value, **changes):
    groups = [Group("available", f"{10 * value + i:064x}") for i in range(len(GROUP_NAMES))]
    for name, replacement in changes.items():
        index = GROUP_NAMES.index(name)
        groups[index] = (Group(replacement) if isinstance(replacement, str)
                         else Group("available", f"{10 * replacement + index:064x}"))
    return Observation(1, tuple(groups))


def _slot(split, unit, role, network=None):
    suffix = network or ("new" if role == "unseen" else "anchor")
    platform = "Android Chrome" if split == "challenge" else PLATFORMS[unit % len(PLATFORMS)]
    return Slot(f"visit-{unit}-{suffix}", f"unit-{unit}", f"device-{unit}", f"home-{unit}",
                split, platform, role, CHECKPOINTS[0] if suffix != "anchor" else None,
                network, "Windows" if platform == "Desktop Firefox" else None)


def _handle(slot):
    # Only fabricated handles are reproducible. Field handles must be fresh random values.
    return hashlib.sha256(slot.visit_id.encode()).hexdigest()[:32]


def _wave(rows, ids):
    return StudyWave("fabricated", Manifest(tuple(rows)), ids)


def _panel(fitting, split, anchors, attempts):
    rows = list(fitting.manifest.rows)
    ids = dict(fitting.record_ids)
    references, queries, trials = [], {}, []
    enrolled = {}
    for unit, (role, reading) in anchors.items():
        row = _slot(split, unit, role)
        rows.append(row)
        handle = ids[row.visit_id] = enrolled[unit] = _handle(row)
        references.append(Reference(handle, reading))
    for (unit, network), value in attempts.items():
        role = anchors[unit][0] if network else "unseen"
        row = _slot(split, unit, role, network)
        rows.append(row)
        if value in ("unverified", "declined"):
            trials.append(Trial(None, row.case, row.platform, value, None,
                                value == "unverified", None))
            continue
        handle = ids[row.visit_id] = _handle(row)
        if value != "missing_decision":
            queries[handle] = value
        status = "collection_failed" if value is None else "valid"
        trials.append(Trial(handle, row.case, row.platform, status, None, True, enrolled.get(unit)))
    return _wave(rows, ids), split, tuple(references), queries, tuple(trials)


def example_inputs():
    """Three disjoint evaluation panels share the same independent fitting set."""
    rows, pool = [], []
    for unit in range(100):
        role = "normal" if unit < 50 else "private"
        anchor = _slot("fit", unit, role)
        rows.extend((anchor, _slot("fit", unit, role, "same")))
        pool.append(Reference(_handle(anchor), _reading(unit)))
    fitting = _wave(rows, {s.visit_id: _handle(s) for s in rows})
    pairs = [FitPair(fitting, _handle(s), ref.observation)
             for s, ref in zip(rows[1::2], pool, strict=True)]

    # Two share the basic groups. Another skips drawing and one anchor fails.
    anchors = {i: ("normal" if i < 105 else "private", _reading(i)) for i in range(100, 110)}
    anchors[101] = ("normal", _reading(100, canvas=101))
    anchors[103] = ("normal", _reading(103, canvas="skipped"))
    visits = {(i, network): reading for i, (_, reading) in anchors.items()
              for network in ("same", "changed")}
    anchors[104] = ("normal", Observation(1, (Group("error"),) * 5))
    visits.update({
        (102, "same"): _reading(102, canvas=202),
        (102, "changed"): _reading(102, display=202),
        (105, "same"): None,
        (105, "changed"): _reading(106),  # Wrong enrollment.
        (106, "same"): _reading(106, display="blocked", hardware="error", canvas="skipped"),
        (106, "changed"): _reading(106, region="blocked", canvas="skipped"),
        (107, "changed"): _reading(107, display=207, canvas=207),
        (108, "same"): "declined",
        (108, "changed"): "unverified",
        (109, "same"): "missing_decision",
        (110, None): _reading(102, canvas=110),
        (111, None): _reading(106, region=111, canvas=111),
        (112, None): _reading(108),
        (113, None): None,
        (114, None): _reading(114),
    })
    evaluation = _panel(fitting, "tuning", anchors, visits)
    twin = _reading(300)
    both = _panel(fitting, "challenge", {300: ("normal", twin), 301: ("normal", twin)},
                  {(300, "same"): twin, (301, "same"): twin})
    new = _panel(fitting, "challenge", {400: ("normal", _reading(400))},
                 {(401, None): _reading(400)})
    return pairs, tuple(pool), evaluation, both, new
