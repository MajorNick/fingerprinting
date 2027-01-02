"""Registration is a separate, non-identifying commitment before the first booking."""
from base64 import b32decode
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ops.v6 import ledger, storage
from ops.v6.console import form
from ops.v6.demo import Demo
from ops.v6.protocol import canonical, manifest
from ops.v6.rehearsal import BUILD


class Procedure(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.demo = Demo(self.home)
        self.addCleanup(self.demo.close)

    def read(self):
        return json.loads((self.home/"ledger.json").read_text())

    def test_registration_precedes_intake_and_survives_reopen_and_closure(self):
        prepared = self.demo.prepare(verify=False)
        state = self.read()
        proc = state["procedure"]
        self.assertEqual(proc["revision"], "v6-procedure-1")
        self.assertRegex(proc["run_label"], r"^v6-[0-9a-f]{16}$")
        self.assertEqual((proc["source"], proc["operation"], proc["choices"]), ("synthetic",)*3)
        self.assertEqual(proc["planned_positions"], manifest("android")["positions"])
        self.assertEqual(proc["comparisons"]["primary"]["policy"]["challenger"], "C4M")
        extra = proc["comparisons"]["diagnostics"]
        self.assertEqual(extra["revision"], "android-diagnostics-1")
        self.assertEqual(extra["language"]["ignore"], ["languages"])
        self.assertEqual(len(extra["lookalikes"]["searches"]), 4)
        body = {k:v for k,v in proc.items() if k != "digest"}
        self.assertRegex(proc["digest"], r"^sha256-base32-[a-z2-7]{52}$")
        encoded = proc["digest"].removeprefix("sha256-base32-")
        self.assertEqual(b32decode(encoded.upper()+"===="), sha256(canonical(body)).digest())
        self.assertEqual(prepared["procedure"]["digest"], proc["digest"])
        for value in ("key", "nonce", "wave", "policy"):
            self.assertNotIn(state[value], json.dumps(proc))
        self.assertNotIn(BUILD, json.dumps(proc))
        self.assertNotRegex(json.dumps(proc), r"[a-f0-9]{32}|workers\.dev")
        self.demo.op("verify-intake", snapshot=self.demo.snapshot())
        self.demo.booking()
        self.demo.cleanup()
        self.demo.op("close", incomplete=True)
        self.assertEqual(self.demo.op("evaluate")["procedure"], prepared["procedure"])
        report = json.loads((self.home/"analysis.json").read_text())
        self.assertEqual(report["procedure"], proc)
        self.assertEqual(report["source"], proc["source"])
        self.assertFalse(report["serving_enabled"])
        with TemporaryDirectory() as tmp, closing(Demo(Path(tmp))) as other:
            second = other.prepare()["procedure"]
            self.assertNotEqual(second["run_label"], proc["run_label"])
            self.assertNotEqual(second["digest"], proc["digest"])

    def test_supervised_choices_are_explicit_and_cannot_be_applied_to_a_demo(self):
        host = "v6-unit-test.placeholder.workers.dev"
        for operation, choices in (("manual", "fresh"), ("assisted", "fresh"), ("assisted", "standing")):
            with self.subTest(operation=operation, choices=choices), TemporaryDirectory() as tmp, \
                    closing(Demo(Path(tmp))) as demo:
                answers = iter(("android", "https://"+host, operation, choices, "yes", "yes", "yes", ""))
                packet = form(Path(tmp), "prepare", lambda _: next(answers))
                self.assertEqual((packet["operation"], packet["choices"]), (operation, choices))
                with self.assertRaises(ValueError):
                    ledger.operate(Path(tmp), "prepare", dict(packet, authorized=False,
                                   origin="https://"+ledger.EXAMPLE), mock_release=BUILD)
                with patch("ops.v6.ledger._release", return_value=dict(host=host, build=BUILD)):
                    info = demo.op("prepare", **packet)["procedure"]
                self.assertEqual((info["source"], info["operation"], info["choices"]),
                                 ("supervised", operation, choices))
                demo.op("verify-intake", snapshot=demo.snapshot())
                demo.op("close", incomplete=True)
                self.assertEqual(demo.op("evaluate")["recommendation"], "inconclusive")
                for name in storage.REPORTS:
                    report = json.loads((demo.home/name).read_text())
                    self.assertEqual(report["source"], "supervised")
                    self.assertEqual({k:report["procedure"][k] for k in info}, info)
                demo.op("retire")
                demo.cleanup()
                self.assertTrue(demo.op("status")["retired"])

    def test_mismatched_registration_blocks_collection_but_allows_removal(self):
        self.demo.prepare()
        state = self.read()
        state["procedure"]["operation"] = "private-canary"
        with storage.locked(self.home):
            storage.commit(self.home, state)
        status = self.demo.op("status")
        self.assertTrue(status["blocked"])
        self.assertIsNone(status["next"])
        self.assertIsNone(status["procedure"])
        self.assertNotIn("private-canary", json.dumps(status))
        with self.assertRaises(ValueError):
            self.demo.begin()
        with self.assertRaises(ValueError):
            self.demo.op("close", incomplete=True)
        self.demo.op("retire")
        self.demo.cleanup()
        self.assertTrue(self.demo.op("status")["retired"])

    def test_resealing_cannot_change_the_declaration_or_substitute_another_run(self):
        self.demo.prepare()
        self.demo.op("close", incomplete=True)
        original = self.read()
        with TemporaryDirectory() as tmp, closing(Demo(Path(tmp))) as other:
            other.prepare()
            substitute = json.loads((other.home/"ledger.json").read_text())["procedure"]
        proc = original["procedure"]
        edited = deepcopy(proc)
        edited["comparisons"]["diagnostics"]["lookalikes"]["searches"].pop()
        for altered in (substitute, edited, dict(proc, choices="standing"), dict(proc, revision="other"),
                        dict(proc, source="supervised"), dict(proc, planned_positions=proc["planned_positions"][:-1])):
            state = dict(original, procedure=altered)
            self.assertNotEqual(ledger._seal(state), original["closed"])
            state["closed"] = ledger._seal(state)
            with self.assertRaises(ValueError):
                ledger._report(self.home, state)
        self.assertFalse((self.home/"analysis.json").exists())

    def test_safari_registers_its_own_comparison_only(self):
        with closing(Demo(self.home, "safari-private")) as safari:
            safari.prepare()
            proc = self.read()["procedure"]
            self.assertEqual(len(proc["planned_positions"]), 18)
            self.assertEqual(proc["comparisons"]["primary"]["policy"]["challenger"], "C3")
            self.assertNotIn("diagnostics", proc["comparisons"])
            self.assertNotRegex(json.dumps(proc), r"C4M|FS4")
