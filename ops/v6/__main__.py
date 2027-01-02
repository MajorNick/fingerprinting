"""Offline study interface. Private actions use terminal prompts or a single JSON object on protected stdin."""
import argparse
import json
import os
from pathlib import Path
import sys

from .ledger import ACTIONS, operate
from .protocol import PANELS, manifest, schedule_csv


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("Invalid command")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("replay", help="Recount the released Android and Safari CSVs")
    commands.add_parser("report", help="Print the standalone historical and synthetic report")
    commands.add_parser("walkthrough", help="Rehearse a crash and scoped cleanup on disposable SQLite")
    diagnostic = commands.add_parser("diagnose", help="Run separate Android diagnostics on fabricated data")
    diagnostic.add_argument("--scenario", required=True)
    for cmd in ("schedule", "manifest", "rehearse", "packet"):
        sub = commands.add_parser(cmd, help={"packet":"Print blank HTML run sheets", "schedule":"Print the fixed booking CSV",
            "manifest":"Print the panel definition", "rehearse":"Evaluate fabricated readings"}[cmd])
        sub.add_argument("--panel", required=True, choices=PANELS)
        if cmd == "rehearse":
            sub.add_argument("--scenario", required=True)
    for name in ACTIONS:
        sub = commands.add_parser(name, allow_abbrev=False)
        if name == "sql":
            sub.add_argument("--kind", required=True, choices=("issue", "audit", "revoke", "cleanup"))
    args = parser.parse_args()
    cmd = args.command
    if cmd == "report":
        from .report import report
        sys.stdout.write(report())
        return
    if cmd == "schedule":
        sys.stdout.write(schedule_csv(args.panel))
        return
    if cmd == "packet":
        from .packet import packet
        sys.stdout.write(packet(args.panel))
        return
    if cmd == "manifest":
        data = manifest(args.panel)
    elif cmd == "rehearse":
        from .rehearsal import rehearse
        data = rehearse(args.panel, args.scenario)
    elif cmd == "diagnose":
        from study.v6.diagnostics import definition, diagnose
        from .rehearsal import BUILD, SCOPE, sample
        data = diagnose(sample("android", args.scenario), BUILD, SCOPE, source="synthetic")
        data.update(scenario=args.scenario, definition=definition())
    elif cmd == "replay":
        from study.v6.history import replay
        data = replay()
    elif cmd == "walkthrough":
        from .demo import walkthrough
        data = walkthrough()
    else:
        from ops.v5.storage import decode, MAX_REQUEST
        home = Path(os.environ["FIELDBOOK_V6_HOME"])
        if cmd == "sql":
            packet = dict(kind=args.kind)
        elif cmd in ("issue", "status", "uncertain", "evaluate", "freeze-gallery", "retire",
                     "bindings", "reveal", "recover"):
            packet = {}
        elif sys.stdin.isatty():
            from .console import form
            packet = form(home, cmd)
        else:
            packet = decode(sys.stdin.buffer.read(MAX_REQUEST+1))
        data = operate(home, cmd, packet)
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError, OverflowError,
            KeyboardInterrupt, EOFError):
        sys.stderr.write("V6 stopped. Check the command, private ledger and current source proof. "
                         "Reconcile delivery and cleanup before proceeding.\n")
        sys.exit(2)
