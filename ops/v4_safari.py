"""Render the fixed Safari release checks. No panel, credentials or raw readings."""
import csv
from pathlib import Path
import re
import sys

from .cloud_review import GROUPS, RELATIONS, STEPS, check

LOG = Path("docs/study/v4-safari/visits.csv")
FIELDS = ["case", "set", "device", "ios", "step", "mode", "outcome", "prior_closed",
          "elapsed_s", "marker", "address", "operator", *GROUPS, "display_parts"]
CONFIGS = (("16", "18"), ("16", "18"), ("17", "26"), ("17 Pro", "26"),
           ("16 Pro", "18"), ("16 Pro", "18"))
CORE = GROUPS[:4]


def read(stream):
    """Reject inconsistent evidence instead of silently dropping rows from the release."""
    reader = csv.DictReader(stream, strict=True)
    check(reader.fieldnames == FIELDS, "header", "expected the public visit flags")
    rows = list(reader)
    check(len(rows) in (12, 18), "schedule", "incomplete bookings")
    bookings = []
    for pos in range(len(rows) // 3):
        model, major = CONFIGS[pos]
        case = "ABCDEF"[pos]
        visits = rows[3 * pos:3 * pos + 3]
        first = visits[0]
        for i, row in enumerate(visits):
            where = case + STEPS[i]
            check(None not in row and None not in row.values(), where, "wrong column count")
            mode = "private" if i or pos % 2 else "normal"
            check(row["case"] == case and row["step"] == STEPS[i] and row["mode"] == mode
                  and row["set"] == ("planned" if pos < 4 else "additional"), where, "schedule")
            check(row["device"] == "iPhone " + model and row["ios"] == first["ios"]
                  and re.fullmatch(major + r"(?:\.[0-9]{1,2}){1,2}", row["ios"]), where, "catalog")
            check(row["outcome"] == first["outcome"] in ("accepted", "blocked"), where, "outcome")
            if row["outcome"] == "blocked":
                check(case in "CD" and not any(row[f] for f in FIELDS[7:]), where, "blocked data")
                continue
            check(row["prior_closed"] == ("na" if mode == "normal" else "yes")
                  and row["marker"] == "fresh" and row["drawing"] == "skipped"
                  and row["display_parts"] == "absent", where, "inspect release conditions")
            if i == 0:
                check(not any(row[k] for k in ("elapsed_s", "address", "operator"))
                      and all(row[k] == "available" for k in CORE), where, "start")
            else:
                check(re.fullmatch("[1-9][0-9]{2,3}", row["elapsed_s"])
                      and 300 <= int(row["elapsed_s"]) <= 1800
                      and int(row["elapsed_s"]) > int(visits[i - 1]["elapsed_s"] or 0), where, "timing")
                check(row["address"] in RELATIONS and row["operator"] in RELATIONS
                      and all(row[k] in ("same", "diff") for k in CORE), where, "comparison")
        bookings.append(visits)
    check(any(b[0]["outcome"] == "blocked" for b in bookings) == (len(bookings) == 6),
          "schedule", "verify the additional bookings")
    return bookings


def section(title, bookings):
    completed = [b for b in bookings if b[0]["outcome"] == "accepted"]
    agreed = sum(all(b[1][k] == "same" for k in CORE) for b in completed)
    parts = [f"<section><h2>{title}</h2>",
             f"<p><b>{len(completed)}/{len(bookings)}</b> bookings completed. "
             f"<b>{agreed}/{len(completed)}</b> first returns agreed on all four groups.</p>"]
    for first, r1, r2 in bookings:
        name = f'{first["case"]} · {first["device"]} · iOS {first["ios"]}'
        path = f'{first["mode"].title()} start → fresh private'
        parts.append(f'<article><h3>{name}</h3>')
        if first["outcome"] == "blocked":
            parts.append(f'<p>Planned · {path}</p>')
            parts.append('<p class="flag">Private browsing unavailable. No visits submitted.</p>')
        else:
            parts.append(f'<p>{path}</p>')
            for label, row in (("First", r1), ("Repeat", r2)):
                change = ", ".join(k for k in CORE if row[k] == "diff")
                value = change.capitalize() + " changed" if change else "All four agreed"
                style = "flag" if change else "ok"
                parts.append(f'<div class="line"><b>{label}</b><time datetime="PT{row["elapsed_s"]}S">{row["elapsed_s"]} s</time>'
                             f'<span class="{style}">{value}</span></div>')
        parts.append("</article>")
    return "".join(parts) + "</section>"


def render(stream):
    bookings = read(stream)
    body = section("Planned bookings", bookings[:4])
    if len(bookings) > 4:
        body += section("Additional bookings", bookings[4:])
    returns = [r for b in bookings for r in b[1:] if r["outcome"] == "accepted"]
    same = sum(r["address"] == "same" for r in returns)
    diff = sum(r["address"] == "diff" for r in returns)
    network = f"{same} unchanged, {diff} changed, {len(returns) - same - diff} unverified"
    return (Path(__file__).with_suffix(".html").read_text()
            .replace("<!--bookings-->", body).replace("<!--addresses-->", network))


if __name__ == "__main__":
    with LOG.open(newline="") as stream:
        sys.stdout.write(render(stream))
