"""Public report generation must only receive validated aggregate counts."""
import json
from pathlib import Path
import re
import unittest

from ops import v4, v4_report


class V4Report(unittest.TestCase):
    def audit_payload(self, page):
        payload = re.search(r'<script id="audit" type="application/json">(.+?)</script>', page)
        self.assertIsNotNone(payload)
        self.assertNotRegex(payload[1], r'\bT[1-4][ABC]|receipt|digest|ticket|profile|unit_id')
        return json.loads(payload[1])

    def test_report_reproduces_and_exposes_only_fixed_counts(self):
        report = v4.example()
        page = v4_report.html(report)
        self.assertEqual(self.audit_payload(page), report)
        self.assertNotRegex(page, r'\b[0-9a-f]{16,}\b|https?://|localStorage|sessionStorage')
        self.assertIn("connect-src 'none'", page)
        self.assertEqual(page, Path("output/v4.html").read_text())

    def test_verified_collection_failure_is_valid_but_unscored(self):
        panel, readings = v4._example()
        failed = next(row for row in panel["visits"] if row["visit"] == "T3A-1")
        failed["outcome"] = "collection_failed"
        del readings[failed["visit"]]
        page = v4_report.html(v4._report(panel, readings, "operator", False))
        data = self.audit_payload(page)
        self.assertEqual(data["coverage"]["N-S"], {"valid": 3, "collection_failed": 1})
        case = data["cases"]["N-S"]
        self.assertEqual((case["valid"], case["scoreable"], case["unknown"]), (4, 3, 4))
        self.assertEqual(case["reasons"], {"tie": 3, "collection_failed": 1})
        self.assertEqual((case["conservative_errors"], case["conservative_total"]), (4, 4))
        self.assertIn("Valid visits include verified collection failures", page)

    def test_reject_injected_fields_and_inconsistent_counts(self):
        for edit in (
            lambda d: d.update(receipt="PRIVATE_RECORD"),
            lambda d: d.update(source="<script>"),
            lambda d: d.update(verdict="pass"),
            lambda d: d["cases"]["U"].update(false_links=-1),
            lambda d: d["cases"]["N-S"]["reasons"].update(other="PRIVATE_RECORD"),
            lambda d: d["enrollment"]["all"].update(ceiling=1.0),
            lambda d: d["enrollment"]["all"].update(unique="PRIVATE_RECORD"),
            lambda d: d["enrollment"]["normal"].update(unique=True),
            lambda d: d["coverage"]["anchor"].update(user=1),
            lambda d: d["coverage"].update(PRIVATE_RECORD={"valid": 4}),
            lambda d: d["issues"].update(anchor={"PRIVATE_RECORD": 1}),
            lambda d: d["issues"].update(PRIVATE_RECORD={"before_pool": 1}),
            lambda d: d["cases"]["P-C"].update(correct=3),
            lambda d: d["cases"]["P-C"].update(conservative_total=1),
        ):
            data = v4.example()
            edit(data)
            for render in (v4.summary, v4_report.html):
                with self.subTest(edit=edit, renderer=render.__name__):
                    with self.assertRaises(ValueError) as error:
                        render(data)
                    self.assertNotIn("PRIVATE_RECORD", str(error.exception))

    def test_preflight_incomplete_and_unmeasured_cases_render(self):
        for missing in [False, True]:
            for preflight in [False, True]:
                with self.subTest(missing=missing, preflight=preflight):
                    panel, readings = v4._example()
                    panel["visits"][0]["continuity"] = None if missing else True
                    for row in panel["visits"][-4:]:
                        row["newness"] = None
                    report = v4._report(panel, readings, "operator", preflight)
                    page = v4_report.html(report)
                    self.assertIn('"source":"operator"', page)
                    self.assertEqual(report["pool_complete"], not missing)
                    if preflight:
                        self.assertIsNone(report["cases"])
                    else:
                        self.assertEqual(report["cases"]["U"]["valid"], 0)

    def test_operator_html_reads_only_bound_records_and_preserves_the_intake(self):
        from tempfile import TemporaryDirectory
        from tests.test_v4_cli import intake, invoke

        with TemporaryDirectory() as directory:
            path = Path(directory) / "PRIVATE_RECORD.sqlite"
            wave = intake(path)
            initial = path.read_bytes()
            for action in ("--audit", "--preflight"):
                if action == "--preflight":
                    wave["visits"][8:] = v4.template()["visits"][8:]
                    for row in wave["visits"][8:]:
                        wave["bindings"][row["visit"]] = None
                options = (action, "--database", str(path))
                panel = json.dumps(wave)
                plain = invoke(*options, data=panel)
                html = invoke(*options, "--html", data=panel, launcher=True)
                self.assertEqual((plain.returncode, html.returncode, html.stderr), (0, 0, ""))
                self.assertEqual(html.stdout, v4_report.html(json.loads(plain.stdout)))
                self.assertNotRegex(html.stdout, r"PRIVATE_RECORD|\b[0-9a-f]{16,}\b")
                self.assertEqual(path.read_bytes(), initial)
            self.assertEqual(list(path.parent.iterdir()), [path])
