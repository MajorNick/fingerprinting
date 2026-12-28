"""Only synthetic single-visit records in the real intake schema."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ops import StudyError, v4_lab
from ops.field import MIGRATION


def observation(*values):
    groups = [{"status": "available", "token": value * 64} if value else {"status": "blocked"}
              for value in values]
    if len(groups) == 4:
        groups.append({"status": "skipped"})
    return json.dumps({"version": 1, "groups": groups})


class LabTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(MIGRATION.read_text())

    def accept(self, key, when=10000, *, values="1234", marker="fresh", address="e", operator=None):
        digest, receipt = key * 64, key * 32
        self.db.execute("INSERT INTO tickets VALUES (?, 7000, 20000)", (digest,))
        self.db.execute("INSERT INTO redemptions VALUES (?, ?)", (digest, receipt))
        self.db.execute("INSERT INTO evidence VALUES (?, ?)", (receipt, observation(*values)))
        self.db.execute("INSERT INTO quality VALUES (?, ?, ?, ?, ?)",
                        (receipt, when, marker, address and address * 64, operator and operator * 64))
        self.db.execute("INSERT INTO consents VALUES (?, 'study-v1', ?)", (receipt, len(values) == 5))
        return digest

    def test_scoped_relative_times_and_independent_classes_exclude_canvas(self):
        self.accept("0", 7100)
        self.db.execute("DELETE FROM consents")
        bindings = {
            "T4C-0": self.accept("b", 10600, values="1234a"),
            "T1A-1": self.accept("c", 10300, values=("1", "5", None, "4"), marker="present"),
            "T1A-0": self.accept("e", 10000, values="1234b"),
            "T3B-0": self.accept("a", 9990, values="2234"),
        }
        result = v4_lab.extract(self.db, bindings)
        self.assertEqual(result, {
            "T1A-0": dict(second=10, marker="fresh", edge=None, groups=[1, 1, 1, 1]),
            "T3B-0": dict(second=0, marker="fresh", edge=None, groups=[2, 1, 1, 1]),
            "T1A-1": dict(second=310, marker="present", edge="same", groups=[1, 2, None, 1]),
            "T4C-0": dict(second=610, marker="fresh", edge=None, groups=[1, 1, 1, 1]),
        })
        self.assertEqual(v4_lab.extract(self.db, dict(reversed(bindings.items()))), result)
        preflight = v4_lab.extract(self.db, {"T3B-0": bindings["T3B-0"]})
        self.assertEqual(preflight["T3B-0"]["groups"], [1, 1, 1, 1])

    def test_only_the_matching_anchor_address_can_verify_a_return(self):
        bindings = {
            "T1A-0": self.accept("1", operator="a"),
            "T1A-1": self.accept("2", operator="b"),
            "T1A-2": self.accept("3", address="f", operator="a"),
            "T1B-0": self.accept("4", address="f"),
            "T1B-1": self.accept("5", address=None),
            "T2A-0": self.accept("6", address=None),
            "T2A-1": self.accept("7"),
            "T3A-2": self.accept("8", marker="unverified"),
            "T1C-0": self.accept("9"),
        }
        result = v4_lab.extract(self.db, bindings)
        self.assertEqual([result[k]["edge"] for k in bindings], [
            None, "same", "diff", None, "unverified", None, "unverified", "unverified", None])
        self.assertEqual(result["T3A-2"]["marker"], "unverified")

    def test_adding_a_return_preserves_preflight_classes_for_later_trios(self):
        bindings = {"T1A-0": self.accept("a"), "T4B-0": self.accept("b", values="1256")}
        preflight = v4_lab.extract(self.db, bindings)
        bindings["T1A-1"] = self.accept("c", 10300, values="1276")
        result = v4_lab.extract(self.db, bindings)
        self.assertEqual(result["T4B-0"], preflight["T4B-0"])
        self.assertEqual(result["T1A-1"]["groups"], [1, 1, 3, 2])

    def test_rejects_invalid_or_reused_bindings_and_missing_requested_digests(self):
        valid = self.accept("a")
        invalid = [
            None, [], {}, {"T1C-1": valid}, {"T4B-3": valid}, {"T5A-0": valid},
            {"T1A-0\n": valid}, {False: valid}, {"T1A-0": valid, "T2A-0": valid},
            {"T1A-0": valid, "T2A-0": "b" * 64},
        ]
        for digest in [valid.upper(), valid[:-1], valid + "\n", "g" * 64, [], True, None]:
            invalid.append({"T1A-0": digest})
        for i, bindings in enumerate(invalid):
            with self.subTest(case=i), self.assertRaises(StudyError):
                v4_lab.extract(self.db, bindings)

    def test_no_partial_handoff_for_missing_or_corrupt_channels(self):
        bindings = {"T1A-0": self.accept("a"), "T2A-0": self.accept("b")}
        self.db.commit()
        self.db.execute("PRAGMA ignore_check_constraints=ON")
        for table in ("tickets", "redemptions", "consents", "quality", "evidence"):
            column = "digest" if table == "tickets" else "receipt"
            self.db.execute(f"DELETE FROM {table} WHERE {column} LIKE 'b%'")
            with self.subTest(missing=table), self.assertRaises(StudyError):
                v4_lab.extract(self.db, bindings)
            self.db.rollback()
        for table, column, value in [
            ("tickets", "valid_from", 10001),
            ("tickets", "valid_until", 10000),
            ("tickets", "valid_from", -1),
            ("quality", "received_at", -1),
            ("quality", "freshness", "private"),
            ("quality", "address_tag", "private"),
            ("quality", "operator_tag", "A" * 64),
            ("consents", "revision", "other"),
            ("consents", "canvas", 2),
            ("evidence", "observation", "private"),
            ("evidence", "observation", observation(*"12345")),
            ("evidence", "observation", observation(*"123x")),
            ("evidence", "observation", " " * 8192 + observation(*"1234")),
            ("evidence", "observation", '{"displayParts": {},' + observation(*"1234")[1:]),
            ("evidence", "observation", '{"version": 1,' + observation(*"1234")[1:]),
        ]:
            key = "digest" if table == "tickets" else "receipt"
            self.db.execute(f"UPDATE {table} SET {column}=? WHERE {key} LIKE 'b%'", (value,))
            with self.subTest(table=table, column=column):
                with self.assertRaises(StudyError) as refusal:
                    v4_lab.extract(self.db, bindings)
                self.assertNotIn("private", str(refusal.exception))
            self.db.rollback()

    def test_operator_without_verified_address_is_invalid(self):
        bindings = {"T1A-0": self.accept("a", address=None, operator="b")}
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, bindings)

    def test_malformed_copy_with_a_reused_receipt_is_rejected(self):
        bindings = {"T1A-0": self.accept("a"), "T1B-0": self.accept("b")}
        self.db.executescript("""
            ALTER TABLE redemptions RENAME TO original;
            CREATE TABLE redemptions (digest TEXT PRIMARY KEY, receipt TEXT NOT NULL)
                STRICT, WITHOUT ROWID;
            INSERT INTO redemptions SELECT digest, receipt FROM original;
            UPDATE redemptions SET receipt = (SELECT receipt FROM original WHERE digest LIKE 'a%');
        """)
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, bindings)
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, {"T1A-0": bindings["T1A-0"]})

    def test_duplicate_redemption_is_invalid_even_if_one_copy_lacks_evidence(self):
        bindings = {"T1A-0": self.accept("a")}
        self.db.executescript("""
            ALTER TABLE redemptions RENAME TO original;
            CREATE TABLE redemptions (digest TEXT NOT NULL, receipt TEXT PRIMARY KEY)
                STRICT, WITHOUT ROWID;
            INSERT INTO redemptions SELECT digest, receipt FROM original;
        """)
        self.db.execute("INSERT INTO redemptions VALUES (?, ?)", ("a" * 64, "b" * 32))
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, bindings)

    def test_rejects_views_in_place_of_real_intake_tables(self):
        bindings = {"T1A-0": self.accept("a")}
        self.db.executescript("""
            ALTER TABLE consents RENAME TO old_consents;
            CREATE VIEW consents AS SELECT receipt, 'study-v1' AS revision, 0 AS canvas FROM quality;
        """)
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, bindings)

    def test_refuses_acceptances_48_hours_apart(self):
        bindings = {"T1A-0": self.accept("a"), "T1B-0": self.accept("b", 10000 + 172800)}
        self.db.execute("UPDATE tickets SET valid_until=200000 WHERE digest LIKE 'b%'")
        with self.assertRaises(StudyError):
            v4_lab.extract(self.db, bindings)

    def snapshot(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        path = folder / "private ?%#.sqlite"
        path.touch(mode=0o600)
        self.db.commit()
        with closing(sqlite3.connect(path)) as target:
            self.db.backup(target)
        return path

    def test_opens_literal_path_read_only_and_closes_without_side_effects(self):
        bindings = {"T2A-0": self.accept("e")}
        path = self.snapshot()
        saved = path.read_bytes()
        extract = v4_lab.extract
        opened = []

        def check_readonly(db, requested):
            opened.append(db)
            with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
                db.execute("CREATE TABLE forbidden (x)")
            return extract(db, requested)

        with patch.object(v4_lab, "extract", check_readonly):
            result = v4_lab.read(path, bindings)
        self.assertEqual(result["T2A-0"]["groups"], [1, 1, 1, 1])
        with self.assertRaises(sqlite3.ProgrammingError):
            opened[0].execute("SELECT 1")
        self.assertEqual(path.read_bytes(), saved)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_rejects_unsafe_storage_without_echoing_paths_or_creating_files(self):
        bindings = {"T2B-0": self.accept("f")}
        path = self.snapshot()
        symlink = path.with_name("private-link")
        symlink.symlink_to(path)
        folder_link = path.with_name("private-folder")
        folder_link.symlink_to(path.parent)
        missing = path.with_name("private-missing")
        for i, candidate in enumerate((missing, symlink, folder_link / path.name, path.parent, str(path))):
            with self.subTest(case=i):
                with self.assertRaises(StudyError) as refusal:
                    v4_lab.read(candidate, bindings)
                self.assertNotIn("private", str(refusal.exception))
        self.assertFalse(missing.exists())
        with patch.object(v4_lab, "ROOT", path.parent), self.assertRaises(StudyError):
            v4_lab.read(path, bindings)
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = path.with_name(path.name + suffix)
            sidecar.touch()
            with self.subTest(suffix=suffix), self.assertRaises(StudyError):
                v4_lab.read(path, bindings)
            sidecar.unlink()
        path.chmod(0o640)
        with self.assertRaises(StudyError):
            v4_lab.read(path, bindings)
        path.chmod(0o600)
        path.write_bytes(b"private data outside the schema")
        with self.assertRaises(StudyError):
            v4_lab.read(path, bindings)
