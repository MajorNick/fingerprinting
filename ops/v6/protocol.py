"""The only schedule definition is configs/v6/schedule.json, joined by source ID."""
from collections import Counter
import csv
from hashlib import sha256
import io
from itertools import combinations
import json

from ops import require
from ops.roster import ROOT
from ops.safari_lookalikes import SCHEDULE, PRIVATE_SCHEDULE

STUDIES = ROOT / "docs/study"
PANELS = ("android", "safari-normal", "safari-private")
COLLISION_CLASSES = (("B01", "B05"), ("B06", "B17"), ("B18", "B19"),
                     ("B20", "B21"), ("B25", "B26", "B28", "B29"))
PAIRS = tuple(pair for group in COLLISION_CLASSES for pair in combinations(group, 2))
ANDROID_PLAN = "91002d23c13f619371c7fa6a4e4a9ce28f96002776e1dcc3473527c67956f3ba"
PRIMARY_SCOPES = ("full", "remove_own", "withheld")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def _source(folder, pin, key):
    path = folder / "schedule.csv"
    require(sha256(path.read_bytes()).hexdigest() == pin)
    with path.open(newline="", encoding="utf8") as file:
        rows = list(csv.DictReader(file, strict=True))
    result = {r[key]: r for r in rows}
    require(len(result) == len(rows))
    return result


def schedule(panel, root=STUDIES):
    require(panel in PANELS)
    config = json.loads((ROOT/"configs/v6/schedule.json").read_text())
    rows = []
    if panel == "android":
        models = _source(root/"android-models-30", ANDROID_PLAN, "slot")
        for i, (slot, fold) in enumerate(config["android"], 1):
            model = models[slot]
            make = model["manufacturer"]
            label = model["model"]
            if not label.startswith(make + " "):
                label = f"{make} {label}"
            rows.append(dict(order=i, slot=slot, model=label, system="Android",
                             major=model["android"], browser="Chrome", start="normal" if i <= 15 else "private",
                             visits="SRP" if i <= 15 else "H", fold=fold, pair=""))
        folds = {r["slot"]: r["fold"] for r in rows[:15]}
        require(len(rows) == 18 and Counter(folds.values()) == dict.fromkeys("ABC", 5))
        require(Counter(r["major"] for r in rows[:15]) == {"13": 5, "14": 5, "15": 5})
        require(all(folds[a] == folds[b] for a, b in PAIRS))
        require([r["fold"] for r in rows[15:]] == list("ABC"))
    else:
        private = panel == "safari-private"
        base = root/"safari-lookalikes"
        old = _source(base, SCHEDULE, "pair")
        other = _source(base/"private-starts", PRIVATE_SCHEDULE, "pair")
        for number, (left, right) in enumerate(config["safari"], 1):
            pair = old[left]
            for key in ("listed_ios", "first_model", "second_model"):
                require(pair[key] == other[right][key])
            for side in ("first_model", "second_model"):
                i = len(rows) + 1
                rows.append(dict(order=i, slot=f"{'SP' if private else 'SN'}{i:02}",
                                 model=pair[side], system="iOS", major=pair["listed_ios"],
                                 browser="Safari", start="private" if private else "normal",
                                 visits="SRP", fold="", pair=f"{number}"))
        require(len(rows) == 6)
    require(len(rows) == len({r["slot"] for r in rows}) == len({r["model"] for r in rows}))
    return rows


def positions(panel):
    return {r["slot"]+"-"+step: (r, step) for r in schedule(panel) for step in r["visits"]}


def schedule_csv(panel):
    rows = schedule(panel)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def manifest(panel):
    from study.v6.types import COMPONENTS, FIELDS
    from study.v6.decision import CATEGORIES
    from .adjudicate import MIN_GAP, MAX_GAP
    rows = schedule(panel)
    planned = list(positions(panel))
    android = panel == "android"
    return dict(version=6, analysis="v6.1", study="shared_live_bookings", panel=panel,
                schedule=rows, positions=planned, components=COMPONENTS, planned_visits=len(planned),
                booking_order=[r["slot"] for r in rows],
                fields=FIELDS, collision_pairs=PAIRS if panel == "android" else [],
                policy=dict(control="C4", challenger="C4M" if panel == "android" else "C3",
                            optional_major=panel == "android", timing_seconds=[MIN_GAP, MAX_GAP],
                            reload="S < R < P", band_start=300, consent="study-v6", ttl=900,
                            retention_seconds=172800, strict_storage=True, reject_ties=True,
                            primary_scopes=PRIMARY_SCOPES if android else [],
                            checkpoint_after=["B01", "B05"] if android else [],
                            feature_decision=dict(complete_positions=len(planned), categories=CATEGORIES,
                                minimum_both_unique=1, minimum_net_correct=1, lost_correct_allowed=0,
                                new_wrong_allowed=0, maximum_recommendation="replicate_feature",
                                missing_matching_major="abstain") if android else None,
                            fs4=dict(minimum_ratio=3, lead_ratio=2, minimum_groups=3,
                                     minimum_candidates=2, training=10, test=5, same_weight="1",
                                     different_weight="1/9", smoothing="add_one") if android else None),
                qualification="blocked", serving_enabled=False)


def policy(panel):
    frozen = manifest(panel)
    reviewed = (ROOT/f"configs/v6/{panel}.json").read_bytes()
    require(reviewed == (json.dumps(frozen, indent=2, sort_keys=True)+"\n").encode())
    paths = ["study/exact.py", "study/types.py", "study/replay.py", "worker/v6/migrations/0001.sql",
             "ops/v5/storage.py", "ops/records.py", "configs/v6/schedule.json"]
    for folder in ("study/v6", "ops/v6"):
        paths.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/folder).glob("*.py"))
                     if p.name not in ("demo.py", "report.py", "rehearsal.py"))
    return digest(dict(protocol=frozen, sources={p: sha256((ROOT/p).read_bytes()).hexdigest()
                                                for p in paths}))
