"""Version-pinned study plans. Only blank, public schedules go to a run sheet."""

import hashlib
import json

from ops import require, v4_protocol
from ops.roster import ROOT, pilot_manifest

# Reviewed control cfed072. Refuse to silently change the comparator or gallery.
_PINS = {
    "study/v4.py": "b1b771e6b84f86c650aab3622ae7644654cdf6ae33eefb6fd788d4ff51992d1b",
    "study/exact.py": "279781f9b68938ca518c23d66d01e8da862de9dc025968511e71dcdd461462ee",
    "study/types.py": "1ea3f90388f09a754b1954d3d79b7d6cfa425f27769d7e17445c2baea053685c",
    "study/metrics.py": "f4c43bb571c317bc95c0a2e60e7dbe118859a8dc9f1817dbe1f2c0b885085936",
    "study/replay.py": "234fcc05f50685d6fe26e03d91482465ce573822f8aaf033340abff1a7168700",
    "ops/v4.py": "a96e26b224ec84d9f8542f544ec26369b29835ee1b4eccfa8d0f2fe7e8c093b0",
    "ops/v4_protocol.py": "3e8ef0b91cf0af5563a11f66ce9105f28a3985c895e667f0b2e56a1291d8c268",
    "ops/v4_lab.py": "5419ecd86cc190a696292d839dce570be490a0d056364bbc5cb4304afed18b8f",
    "ops/v4_report.py": "476f16abd78e4b4030b228e18103529278f9c99bab1058de022df3c1d13d1b35",
    "ops/v4_report.html": "36b85ab152348ba67539ba49d8fb795cbb9eca0b053af5beb221e7aebca835a5",
    "docs/study/v4-schedule.csv": "2ab373b360dae8398f9ded616d636f164f1dcebefb0fe085e0462af71f597d9a",
    "docs/research/pilot-roster.csv": "32789c2573f05a5b74ffacde9a6651811a2c688111b492fdb6084936193f5b35",
    "output/v4.html": "a26e2d413cf43de13bd97192a8da0655bcc82e22c2ba85d84f3f01cb7dcdf779",
}
STUDIES = ("challenge", "pilot")
CASES = ("N-S", "N-C", "P-S", "P-C", "U")
ACTIONS = ("register", "issue", "preflight", "close", "verify", "withdraw",
           "pause", "resume", "retire", "confirm")
VISIT = ("outcome", "device", "profile", "consent", "mode", "closed", "continuity",
         "connection", "newness", "receipt", "at", "marker", "edge")
ISSUE = ("digest", "device", "profile", "valid_from", "valid_until")


def encode(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def checksum(value) -> str:
    return hashlib.sha256(encode(value)).hexdigest()


def baseline() -> str:
    for path, wanted in _PINS.items():
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == wanted)
    return checksum(_PINS)


def schedule(study: str) -> list[dict]:
    require(study in STUDIES)
    baseline()
    if study == "challenge":
        return [dict(visit=r["visit"], slot=r["slot"], platform="iOS Safari",
                     os="iOS " + str(r["ios"]), start=r["start"], step=r["step"],
                     case=r["case"], mode=r["mode"], connection=r["connection"])
                for r in v4_protocol.schedule()]
    rows = []
    for s in pilot_manifest().rows:
        os = s.firefox_os or s.platform.split()[0]
        changed = "cellular" if os in ("Android", "iOS") else "hotspot"
        rows.append(dict(visit=s.visit_id, slot=s.visit_id.split("-")[0], platform=s.platform,
                         os=os, start=s.role, step=int(s.visit_id[-1]), case=s.case or "anchor",
                         mode="private" if s.case else s.role,
                         connection=changed if s.network == "changed" else "wifi"))
    return sorted(rows, key=lambda r: (3 if r["case"] == "U" else r["step"], r["visit"]))


def template(study: str, action: str) -> dict:
    """The two custodians complete their copies separately. No secret goes in argv."""
    rows = schedule(study)
    require(action in ACTIONS)
    if action == "register":
        fields = ("device", "profile", "household", "matched", "permission")
        return dict(study=study, collector=None, key_scope=None, expires=None, encrypted=None,
                    independent=None, disjoint=None, provisioned={},
                    inventory={r["slot"]: dict.fromkeys(fields) for r in rows if not r["step"]})
    if action == "issue":
        return {"issues": {r["visit"]: dict.fromkeys(ISSUE) for r in rows}}
    if action in ("preflight", "close"):
        return dict(collector=None, key_scope=None, scoped=None,
                    visits={r["visit"]: dict.fromkeys(VISIT) for r in rows
                            if action == "close" or r["case"] == "anchor"})
    if action == "withdraw":
        return {"slot": None}
    if action == "pause":
        return {"reason": None}
    if action == "resume":
        return dict(custody=None, reconciled=None, clock=None)
    if action == "confirm":
        return dict(source_removed=None, copies_removed=None, restore_checked=None)
    if action == "verify":
        return dict(independent_review=None)
    return {}
