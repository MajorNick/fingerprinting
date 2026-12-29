"""Public, wholly fabricated examples. Never open a private directory."""
from html import escape
from pathlib import Path

from ops import require, v4
from study.types import Group, Observation
from study.v5 import evaluate
from .protocol import schedule


def rehearse(study: str) -> dict:
    rows = schedule(study)
    challenge = study == "challenge"
    if challenge:
        _, values = v4._example()
    else:
        index = {p["slot"]: n for n, p in enumerate(rows, 1) if not p["step"]}
        values = {p["visit"]: [1, index[p["slot"]], 1, 1] for p in rows}
    for p in rows:
        groups = [Group("available", f"{n:064x}") if n is not None else Group("absent")
                  for n in values[p["visit"]]]
        edge = None if not p["step"] else ("same" if p["case"].endswith("-S") else "diff")
        p.update(status="valid", reason=None, observation=Observation(1, (*groups, Group("skipped"))),
                 edge=edge, transport=p["connection"])
    metrics = evaluate(rows)
    if challenge:
        for k, old in v4.example()["cases"].items():
            require(old["valid"] == metrics["cases"][k]["eligible"])
            for f in ("correct", "wrong", "unknown", "false_links", "reasons"):
                require(old[f] == metrics["cases"][k][f])
    return dict(source="synthetic", study=study, may_advance=False,
                preflight="continue" if metrics["enrollment"]["can_continue"] else "stop",
                metrics=metrics)


def packet(study: str) -> str:
    rows = schedule(study)
    challenge = study == "challenge"
    title = "12-iPhone challenge" if challenge else "60-device pilot"
    group_size = 8 if challenge else 20
    notes = ("Three matched iPhones in each trio. Check the same model, OS release, language, "
             "time zone and starting Wi-Fi. T1 and T2 use iOS 18. T3 and T4 use iOS 26."
             if challenge else
             "Five groups of 12. Check four normal, four private and four unseen in each. "
             "Firefox has two Windows and two macOS units per role. Freeze the second connection.")
    pages = []
    for name, subset in (
            ("01 · Enroll", [p for p in rows if p["case"] == "anchor"]),
            ("02 · First returns", [p for p in rows if p["step"] == 1]),
            ("03 · Second returns", [p for p in rows if p["step"] == 2]),
            ("04 · Unseen", [p for p in rows if p["case"] == "U"])):
        for i in range(0, len(subset), group_size):
            items = []
            for p in subset[i:i+group_size]:
                cells = [escape(p[k]) for k in ("platform", "os", "case", "mode", "connection")]
                items.append(f'<tr data-position="{p["visit"]}"><th scope="row">{p["visit"]}</th>'
                             + "".join(f"<td>{v}</td>" for v in cells)
                             + "<td>□</td><td>□</td><td>□</td><td>□</td><td>□</td></tr>")
            pages.append(f"""<section><header>Fieldbook V5 · {title} <span>Sheet {len(pages)+1}</span></header>
<h2>{name} <small>{i+1}–{i+len(items)} of {len(subset)}</small></h2>
<p>Separate coordinator and witness copies. Tick only after verification. Use the private record for
actual conditions, failed checks and dispositions. Leave missing checks blank.</p>
<table><thead><tr><th>Visit</th><th>Browser</th><th>OS</th><th>Case</th><th>Mode</th><th>Plan</th>
<th>Unit</th><th>Yes</th><th>Fresh</th><th>Route</th><th>Log</th></tr></thead>
<tbody>{"".join(items)}</tbody></table>
<p><b>Unit</b> covers physical continuity, profile and unseen status if applicable.
<b>Yes</b> is renewed permission. <b>Fresh</b> covers native mode and prior private closure.
<b>Route</b> means the transport was observed. <b>Log</b> means disposition and delivery were reconciled.</p>
<footer>Use one ticket once. Never record a code, alias, network address or receipt here.
Destroy completed sheets under the wave deadline.</footer></section>""")
    source = Path(__file__).with_name("packet.html").read_text()
    return (source.replace("@TITLE@", title).replace("@NOTES@", notes)
            .replace("@SHEETS@", "\n".join(pages)))
