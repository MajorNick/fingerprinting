"""Render an offline compatibility report from the de-identified cloud pilot logs."""

from collections import Counter
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from .cloud_review import GROUPS, InvalidLog, read_records, timing


OUTPUT = Path("output/fieldbook/lab/cloud-pilot.html")
Row = dict[str, str]
ORDERS = {"r1": "First", "r2": "Second"}
RELATIONS = {"same": "Same", "diff": "Changed", "unverified": "Unverified"}
BASIC = GROUPS[:-1]
PAIR = ("same", "diff", "unpaired")
CATALOG_FIELDS = ("device", "os", "browser")


@dataclass
class Booking:
    plan: Row
    session: Row = field(default_factory=dict)
    visits: dict[str, Row] = field(default_factory=dict)

    @property
    def closed(self):
        return self.session.get("ended") == self.session.get("cleared") == "yes"

    @property
    def size(self):
        return int(self.plan["visits"])

    @property
    def complete(self):
        return self.closed and len(self.visits) == self.size

    @property
    def has_note(self):
        return bool(self.session.get("note", "").strip())

    @property
    def configuration_changed(self):
        return self.closed and any(self.session[k] != self.plan[k] for k in CATALOG_FIELDS)

    @property
    def has_both_returns(self):
        return ORDERS.keys() <= self.visits.keys()

    @property
    def status(self):
        if self.closed:
            return "Complete" if self.complete else "Partial"
        return "Provisional" if self.visits else "Pending"


def load():
    """Use the exact rows validated by the same reader as the CLI review."""
    plan, visits, sessions = read_records()
    return [Booking(target, sessions.get(case, {}), {v["step"]: v for v in visits[case]})
            for case, target in plan.items()]


def cell(item):
    if isinstance(item, tuple):
        value, total = item
        return (f'<span class="counts"><progress aria-hidden="true" value="{value}" max="{total}">'
                f'</progress>{value} / {total}</span>')
    return escape(str(item))


def table(caption, headings, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    hint = "scroll-" + "-".join(caption.lower().split())
    body = []
    for label, *items in rows:
        cells = "".join(f"<td>{cell(item)}</td>" for item in items)
        body.append(f'<tr><th scope="row">{escape(label)}</th>{cells}</tr>')
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(caption)}" '
            f'aria-describedby="{escape(hint)}"><span class="hint" id="{escape(hint)}">'
            'Swipe or use ← → to see more columns</span>'
            f'<table><caption>{escape(caption)}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def by_platform(bookings):
    platforms = {}
    for case in bookings:
        platforms.setdefault(case.plan["platform"], []).append(case)
    return platforms


def progress(bookings):
    def row(name, cases):
        closed = sum(case.closed for case in cases)
        logged = sum(len(case.visits) for case in cases)
        return (name, (closed, len(cases)), sum(case.complete for case in cases),
                (logged, sum(case.size for case in cases)),
                sum(len(case.visits) for case in cases if not case.closed))

    rows = [row(name, cases) for name, cases in by_platform(bookings).items()]
    return table("Platform progress",
                 ("Platform", "Closed", "Fully logged", "Visits", "Provisional"),
                 [*rows, row("Total", bookings)])


def replaced_releases(bookings):
    planned = Counter(c.plan["os"] for c in bookings)
    confirmed = [c for c in bookings if c.closed and c.visits]
    logged = Counter(c.plan["os"] for c in confirmed)
    actual = {c.session["os"] for c in confirmed}
    notes = []
    for target, slots in planned.items():
        if logged[target] != slots:
            continue
        # A more specific catalog label in any slot can cover the planned release.
        if any(os == target or os.startswith((target + ".", target + " ")) for os in actual):
            continue
        notes.append(f'<p class="note"><strong>{escape(target)}</strong> had no confirmed visits. '
                     f'{logged[target]} / {slots} planned {"slot" if slots == 1 else "slots"} '
                     'used a different OS version.</p>')
    return "".join(notes)


def in_window(visit):
    return timing(visit) == "in_window"


def counts(visits, field, keys):
    values = Counter(v[field] for v in visits)
    return [values[k] for k in keys]


def agreement_counts(returns):
    basic = sum(all(v[g + "_pair"] == "same" for g in BASIC) for v in returns)
    full = sum(all(v[g + "_pair"] == "same" for g in GROUPS) for v in returns)
    return basic, full


def first_return_summary(bookings):
    planned = sum(c.size == 3 for c in bookings)
    missing = planned
    lines = []
    for mode in ("normal", "private"):
        returns = [c.visits["r1"] for c in bookings if c.plan["start"] == mode and "r1" in c.visits]
        total = len(returns)
        missing -= total
        if total:
            basic, full = agreement_counts(returns)
            lines.append(f"After {mode} starts, all four basic groups agreed in "
                         f"<strong>{basic} of {total}</strong> and all five in <strong>{full} of {total}</strong>.")
        else:
            lines.append(f"No first returns are logged after {mode} starts.")
    if missing == planned:
        return f"All {planned} first returns remain unlogged."
    if missing:
        lines.append("1 first return remains unlogged." if missing == 1
                     else f"{missing} first returns remain unlogged.")
    return " ".join(lines)


def repeatability(bookings):
    def row(label, returns):
        total = len(returns)
        if not total:
            return (label, 0, "—", "—", "—")

        def rate(count):
            percent = f"{100 * count / total:.1f}".removesuffix(".0")
            return f"{count} ({percent}%)"

        basic, full = agreement_counts(returns)
        unpaired = sum(any(v[g + "_pair"] == "unpaired" for g in GROUPS) for v in returns)
        return (label, total, rate(basic), rate(full), rate(unpaired))

    rows, logged = [], []
    for mode in ("normal", "private"):
        for step, order in ORDERS.items():
            returns = [c.visits[step] for c in bookings if c.plan["start"] == mode and step in c.visits]
            rows.append(row(f"{mode.title()} · {order.lower()}", returns))
            logged.extend(returns)
    rows.append(row("All returns", logged))
    return table("Repeatability by start and return",
                 ("Start · order", "Count", "Basic four equal", "All five equal", "Any unpaired"), rows)


def booking_repeatability(bookings):
    """Count each timed booking once, requiring both comparisons against its own start."""
    def row(label, cases):
        pairs = [(c.visits["r1"], c.visits["r2"]) for c in cases if c.has_both_returns]
        coverage = (label, f"{len(pairs)} / {len(cases)}", len(cases) - len(pairs))
        if not pairs:
            return (*coverage, "—", "—", "—")

        def equal(groups):
            return sum(all(v[g + "_pair"] == "same" for v in pair for g in groups) for pair in pairs)

        unpaired = sum(any(v[g + "_pair"] == "unpaired" for v in pair for g in GROUPS) for pair in pairs)
        return (*coverage, equal(BASIC), equal(GROUPS), unpaired)

    tables = []
    for mode in ("normal", "private"):
        planned = [case for case in bookings if case.plan["start"] == mode]
        rows = [row(name, cases) for name, cases in by_platform(planned).items()]
        tables.append(table(mode.title() + " starts · both returns",
                            ("Platform", "Both / plan", "Missing", "Four equal", "Five equal", "Unpaired"),
                            [*rows, row("Total", planned)]))
    return "".join(tables)


def visit_checks(bookings):
    def row(label, step, cases):
        visits = [case.visits[step] for case in cases if step in case.visits]
        initial = step == "start"
        return (label, f"{len(visits)} / {len(cases)}",
                sum(v["native"] == "yes" for v in visits),
                "—" if initial else sum(v["prior_closed"] == "yes" for v in visits),
                "—" if initial else sum(in_window(v) for v in visits),
                *counts(visits, "marker", ("fresh", "present", "unverified")))

    rows = [row(label, "start", [c for c in bookings if c.plan["start"] == mode])
            for mode, label in (("normal", "Normal start"), ("private", "Private start"),
                                ("standalone", "Standalone"))]
    anchors = [case for case in bookings if case.size == 3]
    rows.extend(row(label + " return", step, anchors) for step, label in ORDERS.items())
    return table("Visit checks", ("Visit", "Logged", "Native", "Prior closed", "In window",
                                  "Fresh", "Present", "Unverified"), rows)


def exceptions(bookings):
    tests = {
        "Marker present": lambda v: v["marker"] == "present",
        "Marker unverified": lambda v: v["marker"] == "unverified",
        "Native mode unverified": lambda v: v["native"] == "unverified",
        "Closure unverified": lambda v: v["prior_closed"] == "unverified",
        "Early return": lambda v: v["step"] != "start" and timing(v) == "early",
        "Late return": lambda v: v["step"] != "start" and timing(v) == "late",
    }
    rows = []
    for issue, applies in tests.items():
        affected = [c.plan["case"] + " · " + ORDERS.get(s, "Start").lower()
                    for c in bookings for s, v in c.visits.items() if applies(v)]
        if affected:
            rows.append((issue, len(affected), ", ".join(affected)))
    if not rows:
        return ""
    return ('<details class="issues"><summary>Review marker, mode and timing exceptions</summary>'
            + table("Checks to review", ("Observation", "Count", "Booking and visit"), rows)
            + "</details>")


def network_checks(bookings):
    addresses, operators = [], []
    for step, label in ORDERS.items():
        for plan in ("same", "changed"):
            cases = [c for c in bookings if c.plan[f"planned_{step}"] == plan]
            visits = [c.visits[step] for c in cases if step in c.visits]
            addresses.append((f"{label} · {plan}", f"{len(visits)} / {len(cases)}",
                              *counts(visits, "address", RELATIONS)))
        visits = [c.visits[step] for c in bookings if step in c.visits]
        operators.append((label + " return", *counts(visits, "operator", RELATIONS)))
    return (table("Address coverage", ("Plan", "Logged", *RELATIONS.values()), addresses)
            + table("Network operator", ("Order", *RELATIONS.values()), operators))


def address_order_summary(bookings):
    timed = [c for c in bookings if c.size == 3]
    paired = [c for c in timed if c.has_both_returns]
    total = len(paired)
    coverage = f"Both returns were logged for <strong>{total} / {len(timed)}</strong> timed bookings."
    if not paired:
        return coverage + " No address orders can be compared yet."

    expected = {"same": "same", "changed": "diff"}
    matched = sum(all(c.visits[s]["address"] == expected[c.plan["planned_" + s]] for s in ORDERS)
                  for c in paired)
    unknown = sum(any(c.visits[s]["address"] == "unverified" for s in ORDERS) for c in paired)
    return (coverage + f" Of these, <strong>{matched} / {total}</strong> followed the planned address order "
            f"and <strong>{unknown} / {total}</strong> had at least one unverified address comparison.")


def address_differences(bookings):
    returns, contributors = Counter(), Counter()
    for case in bookings:
        changed = sum(v["address"] == "diff" for step, v in case.visits.items() if step in ORDERS)
        if changed:
            system = case.session["os"].partition(" ")[0] if case.closed else None
            returns[system] += changed
            contributors[system] += 1
    if not returns:
        return ""

    def quantities(n, cases):
        return f"{n} {'return' if n == 1 else 'returns'} from {cases} {'booking' if cases == 1 else 'bookings'}"

    total = quantities(returns.total(), contributors.total())
    if len(returns) == 1 and None not in returns:
        detail = f"Every contributing booking ran {escape(next(iter(returns)))}."
    else:
        detail = " ".join(f"{escape(os or 'OS unconfirmed')} · {quantities(n, contributors[os])}."
                          for os, n in returns.most_common())
    return f'<p class="note"><strong>{total}</strong> had a different address from the start. {detail}</p>'


def address_agreement(bookings):
    rows = []
    for mode in ("normal", "private"):
        returns = [v for c in bookings if c.plan["start"] == mode
                   for step, v in c.visits.items() if step in ORDERS]
        for relation, label in RELATIONS.items():
            visits = [v for v in returns if v["address"] == relation]
            if relation == "unverified" and not visits:
                continue
            contributors = {v["case"] for v in visits}
            equal = agreement_counts(visits) if visits else ("—", "—")
            rows.append((f"{mode.title()} · {label.lower()}", len(visits), len(contributors), *equal))
    return table("Agreement by observed address",
                 ("Start · address", "Returns", "Bookings", "Basic four equal", "All five equal"), rows)


def group_checks(bookings):
    visits = [v for c in bookings for v in c.visits.values()]
    incomplete = sum(any(v[g] != "available" for g in GROUPS) for v in visits)
    coverage = f"Incomplete visits · {incomplete} / {len(visits)}" if visits else "No visits logged"
    readings = []
    for group in GROUPS:
        missing = Counter(v[group] for v in visits if v[group] != "available")
        reasons = ", ".join(f"{n} {cause}" for cause, n in sorted(missing.items()))
        readings.append((group.title(), f"{len(visits) - missing.total()} / {len(visits)}",
                         missing.total(), reasons or "—"))

    comparisons, breakdown = [], []
    for step, order in ORDERS.items():
        returns = [c.visits[step] for c in bookings if step in c.visits]
        comparisons.append(table(order + " return", ("Group", "Same", "Different", "Unpaired"),
                                 [(g.title(), *counts(returns, g + "_pair", PAIR)) for g in GROUPS]))
        for mode in ("normal", "private"):
            for code, address in RELATIONS.items():
                rows = [c.visits[step] for c in bookings if step in c.visits
                        and c.plan["start"] == mode and c.visits[step]["address"] == code]
                if rows:
                    values = [" · ".join(map(str, counts(rows, g + "_pair", PAIR))) for g in GROUPS]
                    breakdown.append((order, mode.title(), address, len(rows), *values))
    details = table("Returns by start and observed address",
                    ("Order", "Start", "Address", "Logged", *(g.title() for g in GROUPS)),
                    breakdown) if breakdown else "<p>No returns logged.</p>"
    return (f"<p><strong>{coverage}</strong>. A visit counts once if any group was unavailable, "
            "including the optional drawing. The table counts missing readings separately for each group.</p>"
            + table("Group readings", ("Group", "Available", "Missing", "Causes"), readings)
            + '<p class="note">Every accepted return counts once per group. A difference requires two available '
              'readings. If either reading is unavailable, the comparison is unpaired.</p>'
            + '<div class="split">' + "".join(comparisons) + "</div>"
            + "<details><summary>Breakdown by start, address and return order</summary>"
            + "<p>Each group shows same · different · unpaired, in that order.</p>"
            + details + "</details>")


def visit_column(case, step):
    column = ["—"] * (8 + len(GROUPS))
    if step != "start":
        column[5] = case.plan["planned_" + step].title()
    visit = case.visits.get(step)
    if visit:
        column[0] = visit["mode"].title()
        column[1] = visit["native"].title()
        column[4] = visit["marker"].title()
        if step != "start":
            column[2] = visit["prior_closed"].title()
            column[3] = visit["elapsed_s"] + (" s" if in_window(visit) else " s · outside")
            column[6] = RELATIONS[visit["address"]]
            column[7] = RELATIONS[visit["operator"]]
        for index, group in enumerate(GROUPS, 8):
            column[index] = visit[group].title()
            if step != "start":
                pair = visit[group + "_pair"]
                column[index] += " · " + ("different" if pair == "diff" else pair)
    return column


def configuration(row):
    return " · ".join(escape(row[k]) for k in CATALOG_FIELDS)


def case_detail(case):
    plan = case.plan
    key = escape(plan["case"])
    target = configuration(plan)
    actual = configuration(case.session) if case.session else target
    steps = ["start", *ORDERS] if case.size == 3 else ["start"]
    note = ' <small class="note-flag">Note</small>' if case.has_note else ""
    summary = (f'<strong>{key}</strong> <span>{actual}{note}</span> <span>{plan["start"].title()}</span> '
               f'<span>{len(case.visits)} / {case.size} {"visit" if case.size == 1 else "visits"}</span> '
               f'<b class="{case.status.lower()}">{case.status}</b>')
    info = f"Planned for {target}." if case.configuration_changed else ""
    if not case.session:
        info = "The configuration shown is the scheduled target. Closure is pending."
    elif case.closed:
        info += " Session ended and ticket removal verified."
    if case.has_note:
        info += " See sessions.csv for this booking’s note."
    if case.visits:
        headings = ["Check", "Start"] + [ORDERS[s] + " return" for s in steps[1:]]
        labels = ["Mode", "Native", "Prior closed", "Gap", "Marker", "Planned address",
                  "Observed address", "Network operator", *(g.title() for g in GROUPS)]
        columns = [visit_column(case, s) for s in steps]
        data = table(plan["case"] + " visits", headings, zip(labels, *columns, strict=True))
    else:
        data = "<p>No visits logged.</p>"
    return (f'<details class="booking"><summary>{summary}</summary>'
            f'<div class="observations"><p>{info}</p>{data}</div></details>')


def case_list(bookings):
    groups = []
    for platform, cases in by_platform(bookings).items():
        closed = sum(c.closed for c in cases)
        notes = sum(c.has_note for c in cases)
        flags = f' · {notes} {"note" if notes == 1 else "notes"}' if notes else ""
        items = "".join(case_detail(case) for case in cases)
        groups.append(f'<details class="platform"><summary>{escape(platform)}'
                      f' <span>{closed} / {len(cases)} closed{flags}</span></summary>{items}</details>')
    return "".join(groups)


MARK = """<svg viewBox="0 0 42 42" width="39" height="39" fill="none" aria-hidden="true"
    stroke="#163e35" stroke-width="1.6" stroke-linejoin="round">
  <path d="M5 14 27 4l9 21-21 12Z" fill="#e7b35d"/>
  <path d="M8 9 31 5l4 26-23 5Z" fill="#fffef9"/>
  <path d="M14 5c7 .8 16 1.8 23 3l-4 28c-7-1.1-16-2.5-23-3.1Z" fill="#126553"/>
  <path d="M19 13c3.5.3 8.1 1 12 1.8M18.4 17.6l9.3 1.4" stroke="#fffef9" stroke-linecap="round"/>
</svg>"""

STYLE = """
:root {
  --ink:#172e29; --muted:#546862; --green:#086352; --line:#d6dfd8; --mint:#edf6f1;
  --serif:Georgia,"Times New Roman",serif;
  color:var(--ink); background:#f9f8f3; font:100%/1.5 system-ui,sans-serif;
  font-variant-numeric:tabular-nums;
}
* {box-sizing:border-box}
body {width:min(91%,1100px);margin:auto}
header,footer,nav,.brand,.heading,.counts {display:flex;align-items:center}
header,footer,.heading {justify-content:space-between;gap:.8rem;flex-wrap:wrap}
header,footer {padding:1.1rem 0; border-bottom:1px solid var(--line)}
.brand {gap:.5rem;font:bold 1.9rem/1 var(--serif);letter-spacing:-.05em}
nav {gap:clamp(.65rem,2vw,1.6rem);flex-wrap:wrap}
a {font-size:.89rem;font-weight:600;color:var(--green);text-underline-offset:.3em}
nav a {text-decoration:none;padding:.4rem 0}
a:hover {text-decoration:underline}
:focus-visible {outline:3px solid #946110;outline-offset:3px}
.intro {padding:clamp(1.7rem,4vw,3rem) 0 1.6rem}
h1,h2 {font:400 2rem/1.13 var(--serif);letter-spacing:-.035em;margin:0}
h1 {font-size:clamp(2.5rem,5vw,4.1rem);letter-spacing:-.047em;margin:.45rem 0 .75rem}
p {color:var(--muted);max-width:84ch;margin:.55rem 0 1.15rem;font-size:.95rem}
.intro p {margin:0}
.intro p:last-child {font-size:1.03rem;max-width:76ch}
.kicker {font-size:.75rem;font-weight:700;text-transform:uppercase;letter-spacing:.105em;color:var(--green)}
.kicker::before {content:"";display:inline-block;vertical-align:middle;width:2rem;height:2px;
  margin-right:.75rem;background:#c4923b}
dl {margin:0;display:grid;grid-template-columns:repeat(4,1fr);background:#104f44;color:white;
  padding:1.45rem 0;border-radius:1rem}
dl div {padding:0 clamp(1.1rem,3vw,2.5rem);border-left:1px solid #ffffff38}
dl div:first-child {border:0}
dt {font-size:.9rem;color:#d9ebe4;font-weight:500}
dd {font:400 2.55rem/1.05 var(--serif);margin:.32rem 0 0;font-variant-numeric:lining-nums}
small {font:.56em/1 var(--serif);color:#c1d9d1}
section {padding:clamp(1.8rem,4vw,2.7rem) 0;border-bottom:1px solid var(--line)}
#first-returns {padding-block:1.4rem}
#first-returns h2 {font-size:1.55rem}
#first-returns p {max-width:96ch;margin:.45rem 0 0}
#first-returns p:first-of-type {color:var(--ink);font-size:1rem}
#first-returns strong {white-space:nowrap;color:var(--green)}
.heading span,.note,footer {font-size:.88rem;color:var(--muted)}
.heading span {font-weight:600}
.note {margin:1rem 0 0}
.split {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.2rem;margin-top:1.2rem}
.network {grid-template-columns:1.2fr 1fr;align-items:start}
.scroll {overflow:auto;min-width:0;max-width:100%;border:1px solid var(--line);border-radius:.9rem;
  background:white;overscroll-behavior-inline:contain}
.hint {display:none}
table {border-spacing:0;border-collapse:separate;width:100%;font-size:.88rem;white-space:nowrap;text-align:right}
caption {text-align:left;font:400 1.35rem/1.2 var(--serif);letter-spacing:-.025em;padding:1rem 1.12rem}
th,td {padding:.72rem 1rem;font-weight:400;border-bottom:1px solid #e4e9e4}
th {font-weight:600}
th:first-child {text-align:left}
thead th {font-size:.805rem;color:#425b53;background:#f2f6f3}
tbody tr:last-child>* {border:0}
tbody tr:hover {background:#fafbf8}
#progress tbody tr:last-child>*,#repeatability tbody tr:last-child>*,.paired tbody tr:last-child>* {
  background:var(--mint);font-weight:650;color:#104f44}
#repeatability {margin-bottom:1.3rem}
.address-agreement {margin-top:1.3rem}
.paired table {table-layout:fixed;white-space:normal}
.paired th,.paired td {padding:.65rem .24rem;line-height:1.35;text-align:center;overflow-wrap:anywhere}
.paired th:first-child {text-align:left;padding-left:.65rem;width:26%}
.paired th:nth-child(2) {width:14%}
.paired th:nth-child(3) {width:17%}
.paired th:last-child {width:19%}
.paired caption {white-space:normal}
.paired .hint {display:none}
.paired + .note {margin-bottom:1.3rem}
#progress caption {position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.counts {gap:.7rem;justify-content:space-between}
progress {appearance:none;flex:1;width:clamp(3rem,9vw,7rem);height:.42rem;
  border:0;background:#e1ebe5;border-radius:.5rem;overflow:hidden;accent-color:var(--green)}
progress::-webkit-progress-bar {background:#e1ebe5}
progress::-webkit-progress-value {background:var(--green)}
progress::-moz-progress-bar {background:var(--green)}
details {border-top:1px solid var(--line)}
summary {display:flex;list-style:none;cursor:pointer;gap:1rem;align-items:center;
  padding:1rem .5rem;font-size:.94rem;color:var(--green);font-weight:600}
summary::-webkit-details-marker {display:none}
summary:hover {background:#edf3ed}
summary::after {content:"+";margin-left:auto;font:400 1.45rem/1 var(--serif);color:var(--green)}
details[open]>summary::after {content:"−"}
#groups details,.issues {margin-top:1.4rem}
.issues summary {color:#8b4e12}
.issues td:last-child {white-space:normal;min-width:12rem;text-align:left}
.issues th:last-child {text-align:left}
.platform>summary {font:400 1.35rem/1.3 var(--serif);color:var(--ink)}
.platform>summary span {font:500 .82rem/1.4 system-ui,sans-serif;color:var(--muted)}
.booking {background:white}
.booking>summary {display:grid;grid-template-columns:3rem 1fr 6rem 6rem 6rem 1rem;
  padding:.85rem 1rem;font-size:.875rem;color:var(--ink);font-weight:400;overflow-wrap:anywhere}
.booking strong,.complete {color:var(--green)}
.note-flag {font:600 .78rem/1.5 system-ui,sans-serif;color:#795019;background:#fff2d4;
  display:inline-block;margin-left:.3rem;padding:.05rem .4rem;border-radius:.25rem}
.booking b {font-weight:600}
.pending {color:var(--muted)}
.provisional,.partial {color:#8b4e12}
.observations {padding:0 1rem 1rem}
.observations p {font-size:.875rem}
.observations td {text-align:right}
@media(max-width:1020px) {
  .split {grid-template-columns:minmax(0,1fr)}
  .booking>summary {gap:.6rem;grid-template-columns:2.3rem 1fr 5.3rem 5.4rem 5.5rem .9rem}
}
@media(max-width:760px) {
  dl {grid-template-columns:1fr 1fr;row-gap:1.2rem}
  dl div:nth-child(odd) {border:0}
  dt {font-size:.825rem}
  dd {font-size:2rem}
  nav {width:100%;justify-content:space-between}
  nav a {font-size:.8rem}
  .heading {gap:.3rem}
  th,td {font-size:.815rem;padding:.7rem .65rem}
  .hint {display:block;position:sticky;left:0;color:var(--green);background:var(--mint);
    font-size:.77rem;font-weight:600;padding:.45rem .65rem}
  th:first-child {position:sticky;left:0;background:#f4f7f4;box-shadow:1px 0 var(--line)}
  .booking>summary {grid-template-columns:2.2rem 1fr auto 1rem;padding:.85rem .55rem;font-size:.79rem}
  .booking strong {grid-row:span 2;align-self:start}
  .booking span:first-of-type {grid-column:2/4}
  .booking b {grid-column:2/4}
  .booking>summary::after {grid-column:4;grid-row:1}
  .observations {padding:0 .5rem .5rem}
  .observations table {table-layout:fixed;white-space:normal}
  .observations th,.observations td {font-size:clamp(.75rem,3vw,.85rem);line-height:1.35;
    text-align:left;vertical-align:top;padding:.55rem .21rem;overflow-wrap:anywhere;hyphens:auto}
  .observations th:first-child {width:29%;padding-left:.35rem}
  .observations .hint {display:none}
  .observations caption {padding:.75rem .5rem}
  .return-counts table {table-layout:fixed;white-space:normal}
  .return-counts th,.return-counts td {padding:.6rem .16rem;font-size:clamp(.72rem,3.4vw,.875rem);
    line-height:1.35;overflow-wrap:anywhere;text-align:center}
  .return-counts th:first-child {width:24%;text-align:left;padding-left:.36rem}
  #repeatability th:nth-child(2) {width:15%}
  .address-agreement th:nth-child(3) {width:21%}
  .return-counts .hint {display:none}
  .paired th,.paired td {font-size:clamp(.72rem,3.35vw,.84rem);padding:.55rem .08rem}
  .paired th:first-child {padding-left:.35rem}
  .paired caption {padding:.8rem .55rem;font-size:1.18rem}
}
@media(max-width:380px) {
  .paired table {min-width:22rem}
  .paired .hint {display:block}
}
@media print {
  body {width:100%}
  nav,footer a {display:none}
  dl,dt,small {background:white;color:var(--ink)}
  table {white-space:normal}
  th,td,thead th {padding:.3rem;font-size:9pt}
  .scroll {overflow:visible;break-inside:avoid}
}
"""


def report(bookings):
    all_visits = [v for case in bookings for v in case.visits.values()]
    closed = sum(case.closed for case in bookings)
    changed = sum(case.configuration_changed for case in bookings)
    configs = (f"Configurations differing from plan · {changed} / {closed} closed "
               f"{'slot' if closed == 1 else 'slots'}" if closed else "No closed slots to compare")
    planned = sum(case.size for case in bookings)
    provisional = sum(len(case.visits) for case in bookings if not case.closed)
    present = sum(v["marker"] == "present" for v in all_visits)
    pending = len(bookings) - closed
    partial = sum(case.closed and not case.complete for case in bookings)
    state = "All bookings closed" if not pending else f"{pending} pending"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <title>BrowserStack pilot · Fieldbook</title>
  <style>{STYLE}</style>
</head>
<body id="top">
<header>
  <div class="brand">{MARK} Fieldbook</div>
  <nav aria-label="Report sections">
    <a href="#progress">Progress</a><a href="#checks">Visits</a><a href="#network">Network</a>
    <a href="#groups">Groups</a><a href="#cases">Cases</a>
  </nav>
</header>
<main>
  <div class="intro">
    <p class="kicker">Exploratory compatibility study · Started 27 Dec 2026 UTC</p>
    <h1>BrowserStack pilot</h1>
    <p>The plan assigns {planned} visits to {len(bookings)} booking slots. Each comparison stays within one booking.
      These records cannot establish distinct physical devices or independent people.</p>
  </div>
  <dl>
    <div><dt>Bookings closed</dt><dd>{closed} <small>/ {len(bookings)}</small></dd></div>
    <div><dt>Visits logged</dt><dd>{len(all_visits)} <small>/ {planned}</small></dd></div>
    <div><dt>Provisional visits</dt><dd>{provisional}</dd></div>
    <div><dt>Markers present</dt><dd>{present}</dd></div>
  </dl>
  <section id="first-returns">
    <h2>Agreement on the first private return</h2>
    <p>{first_return_summary(bookings)}</p>
    <p>These counts include every accepted first return, even when readings are missing or the timing
       falls outside the window. Different browsers can share the same readings.
       This lab does not measure recognition accuracy or false links.</p>
  </section>
  <section id="progress">
    <div class="heading"><h2>Booking progress</h2><span>{state} · {partial} partial</span></div>
    <p>Each scheduled slot counts once, even if setup took several attempts. The operator records closure after ending the session
       and verifying ticket removal. A fully logged booking also has every scheduled visit.
       All tables include provisional visits from pending bookings.</p>
    {progress(bookings)}
    <p class="note"><strong>{configs}</strong>. When a substitute fills a slot, its results apply only to
       the configuration used. See <code>setups.csv</code> for setup attempts abandoned before measurement.</p>
    {replaced_releases(bookings)}
  </section>
  <section id="checks">
    <h2>Starts and private returns</h2>
    <p>Both returns use the original start time. The window includes gaps of 300 to 1,800 seconds.
       Standalone private visits check the workflow once.</p>
    <div id="repeatability" class="return-counts">
      {repeatability(bookings)}
      <p class="note">The four basic groups are environment, display, hardware and region. The fifth is
         the optional drawing. Each percentage includes every logged return in its row, even when a group
         is unpaired. <strong>Repeatability does not establish recognition accuracy.</strong></p>
    </div>
    <div class="split paired">{booking_repeatability(bookings)}</div>
    <p class="note">Each timed booking counts once. Missing means at least one return is unlogged.
       For bookings with both returns, the four basic groups must agree with the start both times.
       Five equal also requires the drawing. Unpaired counts any booking missing a comparison on either return,
       so it can overlap with Four equal. Counts include timing deviations. Returns within a booking are related.</p>
    {visit_checks(bookings)}
    <p class="note">The native mode and prior closure columns count confirmed observations. The final
       three columns describe the temporary marker. A present marker is unexpected. A fresh marker cannot prove first use.</p>
    {exceptions(bookings)}
  </section>
  <section id="network">
    <h2>Network observations</h2>
    <p>The schedule specifies an address relation for each return. No network change was requested.
       The observed address and operator are compared with the start. A spontaneous change cannot confirm a controlled switch.</p>
    <div class="split network">{network_checks(bookings)}</div>
    <p class="note">{address_order_summary(bookings)}</p>
    {address_differences(bookings)}
    <div class="return-counts address-agreement">{address_agreement(bookings)}</div>
    <p class="note">The equal columns count returns that agree with their own booking’s start.
       Missing readings cannot earn agreement. Both returns may contribute to one row, where the booking
       counts once. A booking can also appear in two rows. These observations cannot establish a
       controlled switch or independent devices.</p>
  </section>
  <section id="groups">
    <h2>Reading availability and agreement</h2>
    {group_checks(bookings)}
  </section>
  <section id="cases">
    <h2>Case records</h2>
    <p>Expand a platform and a booking to review its configuration and visits. Closed bookings show
       the recorded device, OS and browser. Pending bookings show the scheduled target. Dashes indicate
       an unlogged or inapplicable check.</p>
    {case_list(bookings)}
  </section>
</main>
<footer><span>Fieldbook · Offline snapshot</span><a href="#top">Back to top ↑</a></footer>
</body>
</html>
"""


def main():
    try:
        page = report(load())
    except InvalidLog as error:
        raise SystemExit(f"Report unchanged. {error}") from None
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(mode="w", dir=OUTPUT.parent, encoding="utf-8", delete=False)
    try:
        with temp as file:
            file.write(page)
        Path(temp.name).replace(OUTPUT)
    finally:
        Path(temp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
