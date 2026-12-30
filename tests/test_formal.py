# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""An independent formal run, and the checks it leaves in a database."""
import hashlib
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

    def test_violation_beyond_the_limit(self):
        self.data["checks"].append(dict(self.row, name="b", status="violated"))
        self.make()
        brief = run("brief", self.db, "--limit", "1")[1]
        self.assertIn('formal /checks/1 name="b"', brief)
        self.assertIn("report names no trace", brief)
        self.assertNotIn('status="bounded"', brief)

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

    def analysis(self):
        self.unr = self.root / "unr"
        wave = "evidence/a/replay/replay-2/wave.vcd"
        decisions = {"schema": "kirimasim-unr.report/1", "mode": "analyze", "selected": 2, "results": [
            {"id": "hit", "verdict": "REACHABLE", "reason": "WITNESS_REPLAYED",
             "backends": {"native": {"sample": 1, "check": "evidence/a/", "witness": "REPLAYED"}}},
            {"id": "miss", "verdict": "UNREACHABLE", "reason": "CERTIFICATE_CHECKED", "candidate": False}]}
        self.data["checks"] = [dict(name="hit", kind="cover", mode="cover", status="reached", trace="run/unr/" + wave, depth=2, engine="native"),
                               dict(name="miss", kind="cover", mode="cover", status="unreached", depth=2)]
        outputs = []
        for name, raw in (("report.json", json.dumps(decisions).encode()), ("formal.json", json.dumps(self.data).encode()),
                          (wave, VCD.replace(b"module dut", b"module kirimasim_unr_replay")), ("evidence/b/certs/p.cert.aig", b"proof"),
                          ("evidence/b/dut.sv", b"private"), ("evidence/b/prove.tcl", b"never run")):
            path = self.unr / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            outputs.append({"path": name, "sha256": hashlib.sha256(raw).hexdigest()})
        return {"schema": "kirimasim-unr.manifest/1", "command": "analyze", "complete": True, "outputs": outputs}

    def import_unr(self, manifest, code):
        (self.unr / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        status, out, err = run("formal", self.db, "--unr", self.unr)
        self.assertEqual(status, code, err)
        self.assertNotIn("Traceback", err)
        if code:
            self.assertFalse(self.db.exists())
        else:
            self.both()
        return err

    def test_analysis(self):
        self.import_unr(self.analysis(), 0)
        out = run("brief", self.db)[1]
        self.assertIn('status="unreached" depth=2', out)
        self.assertIn('verdict="UNREACHABLE" reason="CERTIFICATE_CHECKED" candidate=false', out)
        self.assertIn("scale=10 offset=5 point=sampled", out)
        self.assertEqual((self.db / "attachments/unr/evidence/b/certs/p.cert.aig").read_bytes(), b"proof")
        self.assertFalse(list(self.db.rglob("*.sv")) + list(self.db.rglob("*.tcl")))
        self.assertIn('"/results/0"', run("records", self.db)[1])

    def test_incomplete_or_changed_analysis(self):
        manifest = self.analysis()
        self.import_unr(dict(manifest, complete=False), 2)
        outputs = manifest["outputs"]
        self.import_unr(dict(manifest, outputs=outputs + outputs), 2)
        self.import_unr(dict(manifest, outputs=[row for row in outputs if not row["path"].endswith(".vcd")]), 2)
        self.import_unr(dict(manifest, outputs=[*outputs, {"path": "../other", "sha256": "0" * 64}]), 2)
        (self.unr / "evidence/b/certs/p.cert.aig").write_bytes(b"other")
        self.assertIn("digest mismatch", self.import_unr(manifest, 2))
        self.assertEqual(list(self.root.iterdir()), [self.unr])

    def test_analysis_without_export(self):
        manifest = self.analysis()
        manifest["outputs"] = [entry for entry in manifest["outputs"] if entry["path"] != "formal.json"]
        self.import_unr(manifest, 0)
        self.assertIn('verdict="REACHABLE"', run("brief", self.db)[1])
        self.assertFalse(list(self.db.rglob("formal.json")))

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
