"""Blank, printable operator sheets. Printed annotations are private and short-lived."""
from html import escape
from pathlib import Path

from .protocol import schedule

TITLES = {"android": "Android Chrome", "safari-normal": "Safari · normal start",
          "safari-private": "Safari · private start"}


def _booking(row):
    mode = row["start"].title()
    slot, major = row["slot"], row["major"]
    group = "Fold "+row["fold"] if row["fold"] else "Pair "+row["pair"]
    steps = {"S": f"{mode} start", "R": "Same-tab reload", "P": "Fresh private", "H": "Withheld private"}
    body = ""
    for step in row["visits"]:
        marker = "Present" if step == "R" else "Fresh"
        body += f"""<tr><th scope="row">{slot}-{step}</th><td>{steps[step]}</td><td>{marker}</td>
          <td></td><td></td><td></td><td></td></tr>"""
    return f"""<article>
      <h2><span>{row["order"]:02}</span> {escape(row["model"])} <small>{row["system"]} {major} &nbsp; / &nbsp; {group}</small></h2>
      <p>Device Info &nbsp; Model ________________________ &nbsp; Version ________ &nbsp; Browser ___________</p>
      <p class="checks">□ No SIM &nbsp; □ Sharing and persistence off &nbsp; □ Native private available &nbsp; □ All private tabs closed</p>
      <table><thead><tr><th>Visit</th><th>Context</th><th>Marker</th><th>Consent</th>
        <th>Storage</th><th>Delivery</th><th>Disposition</th></tr></thead><tbody>{body}</tbody></table>
      <p>Launch / exception ______________________ &nbsp; Marker removal &nbsp; □ Seen &nbsp; □ Closed &nbsp; □ Unknown</p>
      <p class="checks">□ Private teardown &nbsp; □ Contexts closed &nbsp; □ Catalog back &nbsp; □ Import verified &nbsp; □ Five zeros</p>
    </article>"""


def packet(panel):
    rows = schedule(panel)
    count = len(rows)//3
    pages = []
    for i in range(count):
        bookings = "".join(_booking(r) for r in rows[i*3:i*3+3])
        withheld = panel == "android" and i == count-1
        if withheld:
            instruction = "Run freeze-gallery before B10. One standalone private query each. Never enroll these three."
        elif panel == "safari-private":
            instruction = "Start in a new Private tab. Reload there. Close every Private tab and open a new one without an opener."
        else:
            instruction = "Start normally. Reload in that tab. Verify private teardown and open a new private tab without an opener."
        reminder = ("Before booking 3 run checkpoint. Keep the first readings and verify delivery, cleanup and catalog return."
                    if panel == "android" and i == 0 else
                    "Reconcile before advancing. Record any unavailable configuration in place. Do not substitute another.")
        option = ("Record Device Info. The Android browser hint is optional." if panel == "android" else
                  "Record the actual major and minor version.")
        timing = ("Use only the frozen starts. Record any missing reference." if withheld else
                  "Use server time for S &lt; R &lt; P, with 30 to 600 seconds from S to P.")
        pages.append(f"""<section>
        <header><strong>Fieldbook &nbsp; / &nbsp; V6</strong><span>Blank schedule &nbsp; · &nbsp; {i+1} of {count}</span></header>
        <h1>{TITLES[panel]}</h1>
        <p class="lead">{instruction}</p>
        <p>□ Authorized &nbsp; □ Dedicated HTTPS release confirmed &nbsp; □ Default protections &nbsp; □ One active booking</p>
        {bookings}
        <footer><b>{reminder}</b>
        <p>Use fresh consent and a new code each time. Log the initial state before writing. {option}
        {timing} Never retry a measurement.</p>
        <p>Stop on uncertain delivery, a shared failure or unverified cleanup. Keep codes and receipts off paper.
        Once annotated, destroy this sheet after reconciliation and within the panel deadline.</p></footer>
        </section>""")
    css = Path(__file__).with_name("packet.css").read_text()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>V6 · {TITLES[panel]} · Blank schedule</title><style>{css}</style></head>
<body>{"".join(pages)}</body></html>
"""
