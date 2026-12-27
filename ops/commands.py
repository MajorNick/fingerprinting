"""Aggregate-only operator CLI, including on errors."""

import argparse
import json
import sys

from . import StudyError
from .field import FieldStudy
from .records import unique_fields


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise StudyError("Invalid arguments")


def run(*, erase=False, create=False):
    try:
        parser = Parser(allow_abbrev=False)
        parser.add_argument("--wave", required=True)
        if create:
            parser.add_argument("--create", action="store_true", required=True)
            parser.add_argument("--encrypted-storage", action="store_true", required=True)
            args = parser.parse_args()
            inventory = json.load(sys.stdin, object_pairs_hook=unique_fields)
            FieldStudy.create(args.wave, inventory, encrypted_storage=args.encrypted_storage)
            print("Private pilot provisioned.")
            return 0
        parser.add_argument("--verify", action="store_true", required=True)
        if erase:
            parser.add_argument("--slot", required=True)
        else:
            parser.add_argument("--freeze", action="store_true")
        args = parser.parse_args()
        with FieldStudy(args.wave) as field:
            result = field.withdraw(args.slot) if erase else field.sync()
            counts = result["counts"]
            if counts["lost"]:
                print("Lost intake. Independent reconciliation is required.", file=sys.stderr)
                return 1
            if not erase and args.freeze:
                from .transfer import freeze
                freeze(field)
            print(json.dumps(counts))
        return 0
    except (ValueError, OSError, RecursionError):
        print("Operation refused. Check private wave and inputs.", file=sys.stderr)
        return 1
