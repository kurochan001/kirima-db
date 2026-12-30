# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""An independent formal run, and the checks it leaves in a database."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli import run  # noqa: E402
from test_samples import reader, second  # noqa: E402


VCD = b"""$timescale 1 ns $end
$scope module dut $end
$var wire 1 ! q $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
0!
$end
#5
1!
#10
0!
#15
1!
#20
0!
"""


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

    def manifest(self):
        return json.loads((self.db / "manifest.json").read_bytes())

    def test_counterexample(self):
        self.data = {"schema": "kirimasim-formal/1", "backend": "informal", "top": "dut", "depth": 3, "status": "FAILED",
                     "properties": [{"id": "a", "kind": "assert", "status": "FAILED", "sample": 1, "vcd": "a.vcd"}]}
        (self.root / "a.vcd").write_bytes(b"$comment informal trace of dut.a: 2 cycles $end\n" + VCD)
        self.make("--map", "a", "10", "5", "sampled", code=2)
        self.make()
        self.assertEqual(self.manifest()["maps"], [{"from": "samples-trace0", "to": "ticks-trace0", "scale": 10, "offset": 0, "point": "end"}])
        self.assertIn('status="FAILED" sample=1', run("brief", self.db)[1])
        self.assertIn('"/properties/0"', run("records", self.db, "--stream", "links")[1])

    def test_native(self):
        self.data = {"schema": "kirimasim-formal/1", "backend": "native", "top": "dut", "depth": 3, "status": "COVERED",
                     "properties": [{"id": "c", "kind": "cover", "status": "COVERED", "sample": 1, "trace": [{"q": 0}]}]}
        self.make(code=2)
        self.data["properties"][0]["trace"].append({"q": 1})
        (self.root / "a.vcd").write_bytes(VCD)
        self.make("--trace", "c", "a.vcd", "--map", "c", "10", "5", "sampled")
        self.assertIn("scale=10 offset=5 point=sampled", run("brief", self.db)[1])
        self.assertIn('"candidate"', run("records", self.db)[1])

    def test_named_twice(self):
        out = self.root / "out"
        out.mkdir()
        (out / "x.vcd").write_bytes(VCD)
        self.row.update(status="violated", trace="x.vcd")
        self.data["checks"].append(dict(self.row, name="b"))
        self.assertIn("missing", self.make(code=2))
        self.make("--root", out)
        self.assertNotIn("maps", self.manifest())
        self.assertEqual(self.manifest()["streams"][0]["records"], 2)
        self.assertEqual(self.manifest()["recorded"], [{"part": "trace0", "axis": "ticks-trace0", "from": "0", "to": "20"}])

    def test_fst(self):
        sample = Path(__file__).resolve().parents[1] / "samples/good/assert-force.ksdb/waves/demo.fst"
        shutil.copyfile(sample, self.root / "a.fst")
        self.row.update(status="violated", trace="a.fst")
        self.make()
        self.assertEqual(self.manifest()["recorded"][0]["to"], "1060")

    def test_paths_and_maps(self):
        path = self.root / "a.vcd"
        path.write_bytes(VCD)
        (self.root / "link").symlink_to(self.root, target_is_directory=True)
        for trace in (str(path), "link/a.vcd", "../a.vcd", "./a.vcd", "a.sv", "C:/a.vcd", "a\\b", ""):
            self.row["trace"] = trace
            self.make(code=2)
        self.row["trace"] = "a.vcd"
        for fields in (("x", "1", "0", "end"), ("dut/a", "0", "0", "end"), ("dut/a", "1", "0", "begin")):
            self.make("--map", *fields, code=2)
        path.write_bytes(b"")
        self.make(code=2)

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
