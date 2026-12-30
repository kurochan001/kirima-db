# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""A trial recording must belong to the result. Missing callbacks must not imply complete coverage."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli import run  # noqa: E402
from test_samples import reader, second  # noqa: E402

ID = "1234" * 8
EVENTS = f"""ksdb-vpi-1 {ID} -9
start tb.a 5 5
force tb.ack 7 0
start tb.a 15 15
fail tb.a 5 15
release tb.ack 17 0
start tb.a 25 25
pass tb.a 15 25
force tb.b 29 1xz
end 30 8 1
"""


class Recording(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.result, self.events, self.db = [self.root / name for name in ("result.json", "input", "test.ksdb")]
        self.data = {"schema": "kirimasim.result/1", "args": ["+KSDB_RUN=" + ID], "exit_code": 0,
                     "end": {"time": {"steps": "30", "precision": "1ns"}}, "first_error": {"message": "assertion"}}

    def make(self, text=EVENTS, *options, code=0):
        self.result.write_text(json.dumps(self.data), encoding="utf-8")
        self.events.write_text(text, encoding="utf-8")
        status, out, err = run("make", self.db, "--events", self.events, "--result", self.result, *options)
        self.assertEqual(status, code, err)
        if code:
            self.assertNotIn("Traceback", err)
            self.assertEqual(sorted(self.root.iterdir()), [self.events, self.result])
            return err
        lines = reader.read(str(self.db))
        self.assertEqual(lines[0], "open complete")
        self.assertEqual(lines, second(str(self.db)))
        return "\n".join(lines)

    def test_intervals(self):
        records = self.make()
        self.assertIn('attempts#0 at="5" to="15" object=assertion["tb","a"] data={"result":"fail"}', records)
        self.assertIn('attempts#1 at="15" to="25"', records)
        self.assertIn('attempts#2 at="25" to=null', records)
        self.assertIn('forces#0 at="7" to="17" object=signal["tb","ack"]', records)
        self.assertIn('forces#1 at="29" to=null', records)
        self.assertIn('"value":"1xz"', records)
        self.assertIn("force 2 records, kept some", records)
        brief = run("brief", self.db)[1]
        self.assertIn("1 callback omitted", brief)
        self.assertIn("forces#0", brief)

    def test_counts(self):
        counts = self.make(EVENTS, "--keep", "summary")
        self.assertIn("assert.count 3 records, kept some", counts)
        self.assertIn('{"count":"1","result":"pending"}', counts)
        self.assertNotIn("forces#", counts)

    def test_unfinished_or_invalid(self):
        for old, new in ((ID, "abcd" * 8), ("-9", "-12"), ("end 30", "end 31"), ("end 30 8", "end 30 7"),
                         ("end 30 8 1\n", ""), ("end 30 8 1\n", "end 30 8 1"), ("tb.a ", "tb..a "),
                         ("5 15", "3 15"), ("release tb.ack", "release tb.b"), ("1xz", "1-1"), ("start tb.a 15 15", "start tb.a 5 5")):
            with self.subTest(old=old):
                self.make(EVENTS.replace(old, new), code=2)
        self.make(EVENTS + "more\n", code=2)
        self.data["args"] *= 2
        self.make(code=2)
        self.assertEqual(run("make", self.db, "--events", self.events)[0], 3)


if __name__ == "__main__":
    unittest.main()
