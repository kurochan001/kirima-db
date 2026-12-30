# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""An independent formal run, and the checks it leaves in a database."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli import run  # noqa: E402
from test_samples import reader, second  # noqa: E402


class Formal(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.db = self.root / "run.ksdb"
        self.file = self.root / "formal.json"
        self.row = {"name": "dut/a", "kind": "assert", "mode": "bmc", "status": "bounded", "depth": 4}
        self.data = {"schema": "kirimasim-regress.formal/1", "tools": [{"name": "solver", "version": "1"}], "checks": [self.row]}

    def make(self, *options, code=0):
        self.file.write_text(json.dumps(self.data), encoding="utf-8")
        result, out, err = run("formal", self.db, "--report", self.file, *options)
        self.assertEqual(result, code, err)
        if code == 0:
            self.assertIn("manifest ", out)
            self.both()
        else:
            self.assertFalse(self.db.exists())
            self.assertNotIn("Traceback", err)
        return err

    def both(self):
        path = str(self.db)
        lines = reader.read(path)
        self.assertEqual(lines[0], "open complete", lines)
        if self.db.is_dir():
            self.assertEqual(lines, second(path))

    def test_common(self):
        self.row.update(seconds=0.2, engine="one", replay=["touch", str(self.root / "ran")])
        self.data["checks"].append(dict(self.row, name="b", status="timeout"))
        self.make()
        self.assertEqual((self.db / "attachments/formal.json").read_bytes(), self.file.read_bytes())
        code, out, _ = run("brief", self.db, "--limit", "1")
        self.assertEqual(code, 0)
        self.assertIn('formal /checks/0 name="dut/a"', out)
        self.assertIn('status="bounded" depth=4', out)
        self.assertIn("1 more formal checks", out)
        self.assertNotIn("touch", out)
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(run("formal", self.db, "--report", self.file)[0], 2)
        self.both()

    def test_unknown_depth(self):
        del self.row["depth"]
        self.make("--one-file")
        self.assertIn("depth unknown", run("brief", self.db)[1])
        self.assertNotIn('"proven"', run("brief", self.db, "--json")[1])

    def test_bad(self):
        for change in (dict(name="bad name"), dict(status=[]), dict(seconds=-1), dict(depth=True), dict(engine="\n"), dict(replay=[""]), dict(other=True)):
            self.data["checks"] = [dict(self.row, **change)]
            self.make(code=2)
        self.data["checks"] = [self.row, self.row]
        self.assertIn("duplicate", self.make(code=2))
        self.data["tools"] = [{}]
        self.make(code=2)
        self.file.write_bytes(b'{"checks":[],"checks":[]}')
        self.assertEqual(run("formal", self.db, "--report", self.file)[0], 2)
        self.assertEqual(list(self.root.iterdir()), [self.file])


if __name__ == "__main__":
    unittest.main()
