"""CLI, blank print packets and separation between private and demonstration data."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory

from ops import v4
from ops.v5.protocol import schedule, template
from ops.v5.wave import COLLECTOR
from tests.v5_support import setup


def command(*args, stdin=b"", env=None):
    return subprocess.run([sys.executable, "-m", "ops.v5", *args], input=stdin,
                          capture_output=True, env=env, timeout=15)


class Commands(unittest.TestCase):
    def output(self, *args, **kwargs):
        result = command(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def test_safe_cli_failure(self):
        for args, body in [(("private-example",), b""), (("register", "private-example"), b"{}"),
                           (("preflight",), b'{"a":1,"a":"private-example"}'),
                           (("issue",), b'{"secret":"private-example","n":NaN}'),
                           (("retire",), b'{"a":1.0}'), (("retire",), b"{}"*300000),
                           (("verify",), b"[]"), (("template", "unknown"), b""),
                           (("schedule", "--study", "private-example"), b""),
                           (("verify", "--study", "challenge"), b"{}")]:
            run = command(*args, stdin=body, env={"PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual((run.returncode, run.stdout, run.stderr),
                             (2, b"", b"Fieldbook could not complete this operation.\n"))

    def test_printable_schedules(self):
        for study, count in (("challenge", 28), ("pilot", 140)):
            blank = self.output("packet", "--study", study)
            self.assertEqual(blank, Path("docs/study/v5", study+".html").read_bytes())
            self.assertEqual(blank.count(b'data-position="'), count)
            self.assertNotIn(b"<script", blank)
            self.assertNotIn(b"https://", blank)
            self.assertIn(b"@media print", blank)
            for word in (b"withdrawal", b"independent", b"permission", b"300", b"1,800",
                         b"fresh", b"retention", b"unseen", b"closure", b"wrong link"):
                self.assertIn(word, blank.lower())
            plan = json.loads(self.output("schedule", "--study", study))
            self.assertEqual(plan, schedule(study))
            for p in plan:
                self.assertEqual(blank.count(f'data-position="{p["visit"]}"'.encode()), 1)
            self.assertEqual(json.loads(self.output("template", "close", "--study", study)),
                             template(study, "close"))
            witness = json.loads(self.output("template", "register", "--study", study, "--witness"))
            self.assertEqual(witness, dict(generation=0, wave=None, seal=None, preflight=None,
                                           action="register", packet=template(study, "register")))

    def test_no_private_output(self):
        with TemporaryDirectory() as tmp:
            home, witness = Path(tmp)/"one", Path(tmp)/"two"
            for d in (home, witness):
                d.mkdir(mode=0o700)
            env = dict(os.environ, FIELDBOOK_V5_HOME=str(home), FIELDBOOK_V5_WITNESS=str(witness))
            data, _ = setup()
            reg = {k: data[k] for k in template("challenge", "register")}
            reg["collector"] = COLLECTOR
            request = witness/"witness.json"
            request.write_text(json.dumps(dict(wave=None, generation=0, seal=None,
                                               preflight=None, action="register", packet=reg)))
            request.chmod(0o600)
            receipt = self.output("register", stdin=json.dumps(reg).encode(), env=env)
            self.assertEqual(json.loads(receipt)["phase"], "enrollment")
            for phrase in (reg["collector"], reg["inventory"]["T1A"]["profile"], tmp, "T1A"):
                self.assertNotIn(phrase.encode(), receipt)
            self.assertFalse(request.exists())
            state = (home/"wave.json").read_bytes()
            for study in ("challenge", "pilot"):
                demo = json.loads(self.output("rehearse", "--study", study, env=env))
                self.assertEqual(demo["source"], "synthetic")
                self.assertIs(demo["may_advance"], False)
                scores = demo["metrics"]
                self.assertEqual(scores["decision"]["qualification"], "blocked")
                self.assertNotIn("T1A", json.dumps(demo))
                if study == "challenge":
                    self.assertEqual(demo["preflight"], "stop")
                    for case, result in v4.example()["cases"].items():
                        for field in ("correct", "wrong", "unknown", "false_links"):
                            self.assertEqual(result[field], scores["cases"][case][field])
                else:
                    self.assertTrue(all(c["eligible"] == 20 for c in scores["cases"].values()))
            self.assertEqual((home/"wave.json").read_bytes(), state)
            self.assertTrue(json.loads(self.output("retire", stdin=b"{}", env=env))["pending"])
            self.assertFalse((home/"wave.json").exists())
    def test_export_witness_forms_require_independent_inventory_and_time(self):
        for action in ("preflight", "close"):
            envelope = json.loads(self.output("template", action, "--study", "pilot", "--witness"))
            self.assertEqual(envelope["snapshot"], {"sha256": None, "captured_at": None})
            self.assertNotIn("snapshot", envelope["packet"])
