# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The limits of the outer archive apply on reading and writing, even when the files compress well."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kirima_db import archive, make, reader, regress  # noqa: E402
from kirima_db.writer import Writer  # noqa: E402


class Archives(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.path = self.folder / "run.ksdb"
        self.files = [("manifest.json", b"{}"), ("waves/a.vcd", b"a" * 400), ("waves/b.vcd", b"b" * 400)]

    def pack(self, files):
        with zipfile.ZipFile(self.path, "x", compression=zipfile.ZIP_DEFLATED) as packed:
            for name, raw in files:
                packed.writestr(name, raw)

    def test_limits(self):
        self.pack(self.files)
        with patch.multiple(archive, ENTRIES=3, MANIFEST=2, TOTAL=802):
            with reader.folder_of(self.path) as where:
                self.assertEqual((Path(where) / "waves/a.vcd").read_bytes(), b"a" * 400)
            self.assertFalse(Path(where).exists())
            for key, limit in (("ENTRIES", 2), ("MANIFEST", 1), ("TOTAL", 801)):
                with patch.object(archive, key, limit), patch.object(zipfile.ZipFile, "open") as opened:
                    self.assertEqual(reader.read(self.path), ["open refused archive"])
                    opened.assert_not_called()

    def test_directory(self):
        self.pack([("waves/", b""), *self.files])
        with patch.object(archive, "DIRECTORY", 128):
            self.assertEqual(reader.read(self.path), ["open refused archive"])
        with patch.object(archive, "ENTRIES", 3):
            self.assertEqual(reader.read(self.path), ["open refused archive"])
        with reader.folder_of(self.path) as where:
            self.assertTrue(where)

    def test_order(self):
        self.pack(self.files[::-1])
        self.assertEqual(reader.read(self.path), ["open refused archive"])

    def test_failure_removes_partial_copy(self):
        self.pack([*self.files, ("waves", b"file in place of folder")])
        with patch.object(tempfile, "tempdir", str(self.folder)):
            self.assertEqual(reader.read(self.path), ["open refused archive"])
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_too_large_to_write(self):
        db = Writer(self.path, "all")
        try:
            with patch.object(archive, "MANIFEST", 1), self.assertRaises(archive.TooLarge):
                db.close(True)
            self.assertFalse(self.path.exists())
            self.assertTrue(db.close())
        finally:
            db.drop()
        self.assertEqual(reader.read(self.path)[0], "open complete")

    def test_writer_and_regression(self):
        sample = ROOT / "samples/material/regression"
        out = self.folder / "databases"
        with patch.object(archive, "TOTAL", 1):
            code, _, notes = make.Maker(str(self.path), log=str(sample / "runs/random/1/attempt-1/output.log"), one_file=True).run()
            self.assertEqual(code, 2)
            self.assertIn("without --one-file", notes[0])
            self.assertFalse(self.path.exists())
            code, _, notes = regress.Regression(str(sample), str(out)).run()
            self.assertEqual(code, 0, notes)
            self.assertTrue(any("kept as a folder" in line for line in notes))
            self.assertEqual(len(list(out.rglob("manifest.json"))), 4)


if __name__ == "__main__":
    unittest.main()
