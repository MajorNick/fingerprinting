"""Offline V5 interface. Private commands accept one JSON object on stdin."""
import argparse
import sys

from ops import require
from . import protocol, storage
from .rehearsal import packet, rehearse
from .wave import operate


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("Invalid command")


def main(args):
    parser = Parser(description=__doc__, allow_abbrev=False)
    cmds = parser.add_subparsers(dest="action", required=True)
    for name in ("schedule", "template", "rehearse", "packet"):
        sub = cmds.add_parser(name, allow_abbrev=False)
        sub.add_argument("--study", choices=protocol.STUDIES, required=True)
        if name == "template":
            sub.add_argument("form", choices=protocol.ACTIONS)
            sub.add_argument("--witness", action="store_true")
    for name in ("report", "status", *protocol.ACTIONS):
        cmds.add_parser(name, allow_abbrev=False)
    cmd = parser.parse_args(args)
    if cmd.action == "schedule":
        result = protocol.schedule(cmd.study)
    elif cmd.action == "template":
        result = protocol.template(cmd.study, cmd.form)
        if cmd.witness:
            require(cmd.form not in ("pause", "withdraw", "retire"))
            result = dict(action=cmd.form, packet=result, wave=None, seal=None,
                          preflight=None, generation=0 if cmd.form == "register" else None)
            if cmd.form in ("preflight", "close"):
                result["snapshot"] = dict(sha256=None, captured_at=None)
    elif cmd.action == "packet":
        return packet(cmd.study)
    elif cmd.action == "rehearse":
        result = rehearse(cmd.study)
    elif cmd.action == "report":
        from .report import html
        return html()
    else:
        body = storage.decode(sys.stdin.buffer.read(storage.MAX_REQUEST+1))
        result = operate(cmd.action, body)
    return protocol.encode(result).decode("ascii")+"\n"


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(main(sys.argv[1:]).encode("utf-8"))
    except (ImportError, OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
        sys.stderr.write("Fieldbook could not complete this operation.\n")
        sys.exit(2)
