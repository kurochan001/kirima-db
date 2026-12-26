# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""kirima-db regress: the databases of a regression of kirimasim-regress."""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "src"), os.path.join(HERE, "tests")]
from kirima_db import make, reader, regress  # noqa: E402
from test_make import MATERIAL, digest, raw_of, result, summary  # noqa: E402
from test_samples import CHANGES, ENVIRONMENT, PROGRAM, SEED, second  # noqa: E402

START = "kirimasim: info: kirimasim 0.7.4 (commit 0) seed=0 args: tb.sv\n"
LOG = START + "UVM_INFO @ 0: reporter [RNTST] Running test t...\n{}" + summary(100, {"A": 1, "RNTST": 1}, info=1, error=1) + "kirimasim: info: finish at ?\n"
PASSED = START + summary(100, {}) + "kirimasim: info: finish at ?\n"
FAILED = LOG.format("UVM_ERROR tb.sv(3) @ 50: uvm_test_top [A] bad\n")


class Regress(unittest.TestCase):
    """A regression is put together from its lines and files. `then` is where it took place, which is not where it lies."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.work, self.then, self.rows = temporary.name, "/then/out", []
        os.chdir(self.work)

    def write(self, name, content):
        os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
        with open(name, "wb") as file:
            file.write(content if isinstance(content, bytes) else content.encode() if isinstance(content, str) else json.dumps(content).encode())
        return name

    def attempt(self, name, klass="pass", files=None, **more):
        """An attempt with its files, and its line in results.jsonl."""
        test, seed, number = name.split("/")
        self.rows.append({"schema": "kirimasim-regress.results/1", "kind": "test", "item": "I", "test": test, "seed": None if seed == "unseeded" else int(seed), "attempt": int(number[8:]),
                          "command": [], "class": klass, "reason": "", "directory": "runs/" + name, "wave": False, **more})
        for path, content in (files or {}).items():
            self.write(f"reg/runs/{name}/{path}", content)

    def made(self, head=None, keep_it=False, **more):
        """The exit code, what is said, and what the readers say of each database, which is complete."""
        if self.rows is not None:
            self.write("reg/results.jsonl", "".join(json.dumps(row) + "\n" for row in self.rows))
        if head is not False:
            self.write("reg/regression.json", {"schema": "kirimasim-regress.regression/1", "places": {"root": "/then", "out": self.then, "home": None}, "finished": True, **(head or {})})
        code, out, remarks = regress.Regression("reg", "db", **more).run()
        self.assertEqual({line.split()[0] for line in [*out, *remarks]} - {"made", "regression", "without", "unproven", "note", "error"}, set())
        self.assertEqual([name for name in os.listdir() if name.startswith("db.")], [])  # nothing is left beside it
        read = {}
        for folder, folders, files in os.walk("db"):
            for name in [*folders, *files]:
                if name.endswith(".ksdb"):
                    path = os.path.join(folder, name)
                    read[path[3:-5]] = lines = reader.read(path)
                    self.assertEqual(lines, second(path) if os.path.isdir(path) else lines)
                    self.assertEqual(lines[0], "open complete", path)
            folders[:] = [name for name in folders if not name.endswith(".ksdb")]
        self.assertEqual(sorted(read), sorted(line.said["path"][3:-5] for line in out if line.said["line"] == "made"))
        if not keep_it:
            shutil.rmtree("db", ignore_errors=True)
        return code, [*map(str, out)], [*map(str, remarks)], read

    def run_(self, *arguments):
        done = subprocess.run([*PROGRAM, *arguments], capture_output=True, encoding="utf-8", env=ENVIRONMENT, timeout=60, cwd=self.work)
        return done.returncode, done.stdout, done.stderr

    # -- attempts --------------------------------------------------------------
    def test_the_example_of_the_manual(self):
        """The commands of the manual on the small regression of the material. It took place in a folder that is not there any more."""
        shutil.copytree(MATERIAL, "material")
        for name in ("USER_MANUAL.md", "USER_MANUAL.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                (command, output), = re.findall(r"```sh\ncd samples/material\n(kirima-db regress .*?)\n```\n\n```text\n(.*?)```", file.read(), re.S)
                os.chdir("material")
                done = subprocess.run([*PROGRAM, *command.split()[1:]], capture_output=True, encoding="utf-8", env=ENVIRONMENT, timeout=60)
                self.assertEqual((done.returncode, done.stderr + done.stdout), (0, output))
                read = reader.read("databases/random/2/attempt-2.ksdb")
                self.assertIn('span waves sim from="0" to="60"', read)
                with open("databases/random/2/attempt-2.ksdb/events/messages.jsonl", encoding="utf-8") as log:
                    self.assertIn('"source":{"file":"random_tb.sv","line":16}', log.read())
                self.assertTrue(os.path.isfile("databases/random/1/attempt-1.ksdb"))  # what passed is one file
                shutil.rmtree("databases")
                os.chdir(self.work)

    def test_a_runner_script(self):
        """Its files lie under out/. A waveform in the folder of the attempt belongs to the attempt, also without a digest, and is found where the folder lies now."""
        raw = raw_of(MATERIAL, "adder.vcd")
        wave = f"{self.then}/runs/t/1/attempt-2/out/waves.vcd"
        self.attempt("t/1/attempt-1", "fail", {"output.log": "t: 1 UVM_ERROR\n", "out/result.json": result(), "out/run.log": FAILED})
        self.attempt("t/1/attempt-2", "fail", {"output.log": "t: 1 UVM_ERROR\n", "out/result.json": result(files={"waveforms": [wave], "coverage": []}), "out/run.log": FAILED, "out/waves.vcd": raw}, wave=True)
        note = "note t/1/attempt-1: attempt-2 is another run of this test with this seed, and has a waveform"
        self.attempt("t/2/attempt-1", "pass", {"output.log": "t: passed\n", "out/result.json": result(), "out/run.log": PASSED})
        os.utime("reg/runs/t/1/attempt-2/out/result.json", (1, 1))  # older than the waveform
        code, out, remarks, read = self.made(log="out/run.log")
        self.assertEqual((code, out, remarks), (0, ["made db/t/1/attempt-1.ksdb, keep failure: kirimasim-regress says fail, and a message is an error or a fatal",
                                                    "made db/t/1/attempt-2.ksdb, keep failure, with waves: kirimasim-regress says fail, and a message is an error or a fatal",
                                                    "made db/t/2/attempt-1.ksdb, keep summary: kirimasim-regress says pass", "regression 3 attempts, 2 failed: 3 databases, 1 with waves"], [note]))
        self.assertIn("part make attachment ok", read["t/1/attempt-1"])
        self.assertNotIn("part make attachment ok", read["t/1/attempt-2"])
        self.assertIn("stream messages message 3 records, kept all", read["t/1/attempt-1"])
        self.rows[1]["class"] = "timeout"
        self.write("reg/runs/t/1/attempt-2/out/result.json", result(files={"waveforms": [wave], "waveforms_sha256": [digest(b"")], "coverage": []}))
        code, out, remarks, _ = self.made(log="out/run.log")
        self.assertEqual((code, out[1], remarks), (1, "made db/t/1/attempt-2.ksdb, keep failure: kirimasim-regress says timeout, and a message is an error or a fatal",
                                                   [f'without waves of t/1/attempt-2: "{wave}" has another digest than the one in the result, so it comes from another run']))

    def test_the_log_of_a_runner(self):
        """Without --log it is output.log. When nothing in it tells of kirimasim, that is said once for all attempts."""
        for seed in (1, 2, 3):
            self.attempt(f"t/{seed}/attempt-1", "fail", {"output.log": "t: 1 UVM_ERROR\n" if seed < 3 else FAILED, "out/result.json": result(), "out/run.log": FAILED})
        code, _, remarks, _ = self.made()
        self.assertEqual((code, [line.split(":")[0] for line in remarks]), (1, ["unproven log of t/1/attempt-1 and 1 more", "unproven messages of t/1/attempt-1 and 1 more"]))
        self.assertIn("--log names the log of the simulator", remarks[0])
        code, _, remarks, _ = self.made(log="out/other.log")
        self.assertEqual((code, remarks[0]), (1, "unproven log of t/1/attempt-1 and 1 more: out/other.log is not there. output.log is what a runner script printed, and nothing in it tells of kirimasim"))
        self.assertEqual(self.made(log="out/run.log")[::2], (0, []))

    def test_several_runs_in_one_attempt(self):
        """A runner may start several simulations, each in a folder of its own. Each gets a database, since a database holds one run."""
        files = {"output.log": "a passed, b failed, c was stopped\n", "out/junit.xml": "", "out/a/result.json": result(), "out/a/run.log": PASSED, "out/b/result.json": result(), "out/b/run.log": FAILED,
                 "out/c/run.log": START, "out/d/note.txt": ""}
        self.attempt("t/1/attempt-1", "fail", files)
        says = "kirimasim-regress says fail of the attempt, which has 3 runs"
        code, out, remarks, _ = self.made(log="out/run.log")
        self.assertEqual((code, out), (1, [f"made db/t/1/attempt-1.a.ksdb, keep failure: {says}", f"made db/t/1/attempt-1.b.ksdb, keep failure: {says}, and a message is an error or a fatal",
                                           f"made db/t/1/attempt-1.c.ksdb, keep failure: {says}, and no result says that the run came to its end", "regression 1 attempt, 1 failed: 3 databases, 0 with waves"]))
        self.assertEqual(remarks, ["unproven messages of t/1/attempt-1.c: No result says how many messages of $error and its like there were"])
        code, _, remarks, read = self.made()
        self.assertEqual((code, sorted(read), len(remarks)), (1, ["t/1/attempt-1.a", "t/1/attempt-1.b"], 1))
        self.assertTrue(remarks[0].startswith("without log of t/1/attempt-1.a and 1 more: the attempt has several runs, and nothing says where their logs are. "), remarks)
        self.rows[0]["class"] = "pass"
        self.assertEqual(self.made()[::2], (0, []))  # of what passed, a log that is not there is not missed

    def test_a_run_that_kirimasim_regress_started_itself(self):
        """Its files lie in the folder of the attempt, and it names the sources from there, also when it was stopped and left no result."""
        here = f"{self.then}/runs/t/1/attempt-1"
        line = "....../../../../../tb/tb.sv:5: error: bad [tb @ 50ns]\n"
        command = ["kirimasim", f"--result={here}/result.json", "/then/tb/tb.sv"]
        self.attempt("t/1/attempt-1", "fail", {"output.log": START.replace("tb.sv", "/then/tb/tb.sv") + line, "result.json": result(args=["/then/tb/tb.sv"], reports={"error": 1}, exit_code=1)}, command=command)
        code, _, remarks, _ = self.made(keep_it=True)
        self.assertEqual((code, remarks), (0, []))
        source = '"source":{"file":"tb/tb.sv","line":5}'  # the dots are no part of the name, as the command line tells
        self.assertIn(source, raw_of("db/t/1/attempt-1.ksdb/events/messages.jsonl").decode())
        shutil.rmtree("db")
        os.remove("reg/runs/t/1/attempt-1/result.json")
        self.write("reg/runs/t/1/attempt-1/output.log", START + line[4:])
        code, out, remarks, _ = self.made(keep_it=True)
        self.assertEqual((code, out[0]), (1, "made db/t/1/attempt-1.ksdb, keep failure: kirimasim-regress says fail, and no result says that the run came to its end"))
        self.assertIn(source, raw_of("db/t/1/attempt-1.ksdb/events/messages.jsonl").decode())

    def test_attempts_without_a_run(self):
        """A runner need not start kirimasim. An attempt that failed without it is named. One whose folder was taken away has no database, and that is an error."""
        self.attempt("a/1/attempt-1", "pass", {"output.log": "formal: proven\n"})
        self.attempt("b/1/attempt-1", "pass", {"output.log": "", "out/x.txt": ""})
        self.attempt("c/unseeded/attempt-1", "error", {"output.log": "no licence\n"})
        code, out, remarks, _ = self.made()
        self.assertEqual((code, out, remarks), (2, [], ["error no run of kirimasim is in the 3 attempts of reg. No database was written"]))
        self.assertFalse(os.path.exists("db"))
        self.attempt("d/1/attempt-1", "not run", {"output.log": "runner\n" + START})
        self.rows += [{**self.rows[0], "class": "not run", "directory": None}, {**self.rows[0], "kind": "build"}]
        code, out, remarks, read = self.made()
        self.assertEqual((code, out[-1], list(read)), (1, "regression 4 attempts, 2 failed: 1 database, 0 with waves", ["d/1/attempt-1"]))
        self.assertEqual(remarks[:2], ["note a/1/attempt-1 and 1 more: no run of kirimasim is in its folder", "without c/unseeded/attempt-1: no run of kirimasim is in its folder"])
        shutil.rmtree("reg/runs/a")
        code, _, remarks, _ = self.made()
        self.assertEqual((code, remarks[0]), (2, "without a/1/attempt-1: its folder is not there"))
        shutil.rmtree("reg/runs/d")
        code, out, remarks, _ = self.made()
        self.assertEqual((code, out, os.path.exists("db")), (2, ["regression 4 attempts, 2 failed: 0 databases, 0 with waves"], False))
        self.assertIn("without a/1/attempt-1 and 1 more: its folder is not there", remarks)

    def test_a_result_that_cannot_be_read(self):
        """kirimasim was stopped while it wrote. The log still makes a database."""
        self.attempt("t/1/attempt-1", "error", {"output.log": START, "result.json": '{"schema": "kirimasim.result/1", "to'})
        self.attempt("t/2/attempt-1", "error", {"result.json": "{}"})
        self.attempt("t/3/attempt-1", "fail", {"result.json": result(exit_code=1)})
        self.assertIn("without log of t/3/attempt-1: output.log is not there", self.made()[2])
        self.rows.pop()
        code, out, remarks, read = self.made()
        self.assertEqual((code, list(read)), (2, ["t/1/attempt-1"]))
        self.assertEqual(remarks[0], "without result of t/1/attempt-1: reg/runs/t/1/attempt-1/result.json is not JSON")
        self.assertEqual(remarks[-1], "without t/2/attempt-1: neither a result that can be read nor a log is in its folder")
        self.assertNotIn("part result result ok", read["t/1/attempt-1"])

    def test_a_link_out_of_the_folder(self):
        """A regression of somebody else must not make this program read other files of this machine."""
        self.write("secret/output.log", FAILED)
        self.write("secret/waves.vcd", raw_of(MATERIAL, "adder.vcd"))
        self.attempt("t/1/attempt-1", "fail", {"result.json": result(files={"waveforms": [f"{self.then}/runs/t/1/attempt-1/waves.vcd"], "coverage": []}, exit_code=1)})
        for name in ("output.log", "waves.vcd"):
            os.symlink(os.path.join(self.work, "secret", name), "reg/runs/t/1/attempt-1/" + name)
        os.utime("reg/runs/t/1/attempt-1/result.json", (1, 1))
        code, _, remarks, read = self.made()
        self.assertEqual((code, len(remarks)), (1, 2), remarks)
        self.assertIn("without log of t/1/attempt-1: output.log is not there", remarks)
        self.assertEqual([line for line in read["t/1/attempt-1"] if line.startswith("part")], ["part result result ok", "part make attachment ok"])

    def test_the_sources(self):
        """They are compared once for all attempts. The names in the databases begin at the root of the plan."""
        self.then = os.path.join(self.work, "reg")
        for name in ("tb.sv", "rtl/a.sv"):
            self.write(name, name)
        self.write("sources.json", self.run_("sources", "tb.sv", "rtl")[1])
        for seed in (1, 2):
            self.attempt(f"t/{seed}/attempt-1", "fail", {"result.json": result(exit_code=1), "output.log": PASSED})
        places = {"places": {"root": self.work, "out": self.then}}
        code, _, _, _ = self.made(places, sources="sources.json", keep_it=True)
        names = [[one["file"] for one in json.loads(raw_of(f"db/t/{seed}/attempt-1.ksdb/manifest.json"))["sources"]["files"]] for seed in (1, 2)]
        self.assertEqual((code, names), (0, [["tb.sv", "rtl/a.sv"]] * 2))
        shutil.rmtree("db")
        code, _, _, _ = self.made(places, sources="sources.json", root="rtl", keep="all")
        self.assertEqual(code, 1)  # tb.sv lies outside of it
        self.write("rtl/a.sv", "changed")
        code, _, remarks, _ = self.made(places, sources="sources.json")
        self.assertEqual((code, remarks), (1, ['without source "rtl/a.sv" of t/1/attempt-1 and 1 more: it is not there, or no longer the text that it was before the run']))
        self.assertEqual(self.made(places, sources="tb.sv")[:3], (2, [], ["error tb.sv: it is no file of kirima-db sources"]))

    def test_what_to_keep(self):
        """What kirimasim-regress says counts, and not a sign in the files. --keep takes one choice for all."""
        self.attempt("t/1/attempt-1", "pass", {"result.json": result(), "output.log": FAILED})
        self.attempt("t/2/attempt-1", "fail", {"result.json": result(), "output.log": PASSED})
        self.assertEqual([line.split("keep ")[1] for line in self.made()[1][:2]], ["summary: kirimasim-regress says pass", "failure: kirimasim-regress says fail"])
        self.assertEqual([line.split("keep ")[1] for line in self.made(keep="all")[1][:2]], ["all: it was asked for"] * 2)
        self.rows[1]["class"] = 5
        self.assertEqual(self.made()[1][1].split("keep ")[1], "failure: kirimasim-regress says 5")

    def test_the_order(self):
        """results.jsonl has the attempts in the order in which they ended. What is said goes by test, seed and attempt."""
        names = ["a/2/attempt-1", "a/2/attempt-2", "a/2/attempt-10", "a/10/attempt-1", "a/unseeded/attempt-1", "b/-1/attempt-1"]
        for name in random.Random(1).sample(names, len(names)):
            self.attempt(name, "fail", {"result.json": result(), "output.log": PASSED}, wave=name.endswith("2"))
        self.assertEqual([re.search(r"db/(.*)\.ksdb", line)[1] for line in self.made()[1][:-1]], names)

    # -- the files of a regression ---------------------------------------------
    def test_a_regression_that_did_not_end(self):
        """What was written until then is read. That more may have run is said."""
        self.attempt("t/1/attempt-1", "pass", {"result.json": result(), "output.log": PASSED})
        for head in ({"finished": False}, False):
            if head is False:
                os.remove("reg/regression.json")
            code, out, remarks, _ = self.made(head)
            self.assertEqual((code, len(out), remarks), (0, 2, ["note the regression did not come to its end. An attempt that was cut short may not be in results.jsonl"]))
        self.write("reg/results.jsonl", json.dumps(self.rows[0]) + '\n{"schema": "kiri')
        self.rows = None
        self.assertEqual(self.made()[::2], (1, ["without the last line of results.jsonl: it was not written to its end"]))

    def test_what_makes_no_databases(self):
        """There is a reason, and nothing is left behind."""
        self.assertEqual(self.made(False)[:3], (2, [], ["error no run of kirimasim is in the 0 attempts of reg. No database was written"]))
        self.attempt("t/1/attempt-1", "pass", {"result.json": result(), "output.log": PASSED})
        good = json.dumps(self.rows[0]) + "\n"
        for raw, why in ((good + "{\n", "error line 2 of reg/results.jsonl is not JSON"), ("[]\n", "error line 1 of reg/results.jsonl does not have the schema kirimasim-regress.results/1"),
                         *((json.dumps({**self.rows[0], "directory": folder}) + "\n", "error line 1 of reg/results.jsonl names no folder of an attempt")
                           for folder in ("runs/../../t", "/etc/x", "runs//t", "x", "", 5, "a/b\0", "./runs/t"))):
            with self.subTest(raw[-60:]):
                self.write("reg/results.jsonl", raw)
                rows, self.rows = self.rows, None
                self.assertEqual(self.made()[:3], (2, [], [why]))
                self.rows = rows
        for head, why in (("{", "error reg/regression.json is not JSON"), ('{"schema": "x"}', "error reg/regression.json does not have the schema kirimasim-regress.regression/1")):
            self.write("reg/regression.json", head)
            self.assertEqual(self.made(False)[:3], (2, [], [why]))
        self.write("db/x", "")
        self.assertEqual(self.run_("regress", "reg", "--out", "db"), (2, "", "error db is there already. Nothing is written over\n"))
        self.assertEqual(self.run_("regress", "nowhere", "--out", "db2"), (2, "", "error nowhere has no results.jsonl. The folder is the one that kirimasim-regress wrote with --out\n"))
        self.assertEqual(sorted(os.listdir()), ["db", "reg"])

    def test_a_disk_that_is_full(self):
        """The other databases are there, and the exit code tells that one is not."""
        for seed in (1, 2):
            self.attempt(f"t/{seed}/attempt-1", "fail", {"result.json": result(exit_code=1), "output.log": PASSED})
        close, count = make.Writer.close, iter((True, False))

        def full(self, one_file):
            if next(count):
                raise OSError(28, "No space left on device", self.path)
            return close(self, one_file)

        with unittest.mock.patch.object(make.Writer, "close", full):
            code, out, remarks, read = self.made()
        self.assertEqual((code, list(read), out[-1]), (2, ["t/2/attempt-1"], "regression 2 attempts, 2 failed: 1 database, 0 with waves"))
        self.assertTrue(remarks[0].startswith("error t/1/attempt-1: ") and remarks[0].endswith("db/t/1/attempt-1.ksdb: No space left on device. No database was written"), remarks)

    def test_calls_in_a_wrong_way(self):
        for arguments, said in ((("regress",), "required"), (("regress", "reg"), "--out"), (("regress", "reg", "--out", "db", "--log", "/run.log"), "--log names a file in the folder of an attempt"),
                                (("regress", "reg", "--out", "db", "--log", "out/../../run.log"), "--log names"), (("regress", "reg", "--out", "db", "--log", ""), "--log names"),
                                (("regress", "reg", "--out", "db", "--keep", "some"), "invalid choice")):
            code, out, wrong = self.run_(*arguments)
            self.assertEqual((code, out), (3, ""), arguments)
            self.assertIn(said, wrong)

    def test_changed_files_have_an_answer(self):
        """Whatever stands in the files of a regression, each database that comes of it is complete, or none is there and a reason is."""
        rng, seen = random.Random(SEED), set()
        names = {name: raw_of(MATERIAL, "regression", name) for name in ("results.jsonl", "regression.json", "runs/random/2/attempt-2/result.json", "runs/random/2/attempt-2/output.log", "runs/random/2/attempt-2/wave.vcd")}
        pieces = [b'"runs/random/1/attempt-1"', b'"directory"', b'"class"', b'"pass"', b"null", b'""', b"{}", b"[]", b"5", b"..", b"/", b"\n", b"\0", b"\xff", b'"', b"{", b"}", b",", b":", b"/tmp/adder", b"/tmp/adder/regression", b"#40\n", b"1e999"]
        self.rows = None
        for turn in range(CHANGES // 20):
            shutil.rmtree("reg", ignore_errors=True)
            shutil.copytree(os.path.join(MATERIAL, "regression"), "reg")
            for name in rng.sample(list(names), rng.choice((1, 1, 2))):
                raw = bytearray(names[name])
                for _ in range(rng.choice((1, 1, 2, 5))):
                    at = rng.randrange(len(raw) + 1)
                    raw[at:at + rng.choice((0, 1, 2, 5, 40))] = rng.choice(pieces)
                self.write("reg/" + name, bytes(raw))
            with self.subTest(turn):
                code, out, remarks, read = self.made(False, log=rng.choice((None, "out/run.log")), keep=rng.choice(make.KEEP))
                self.assertEqual((code == 2) and not read, not out, remarks)
                seen.add((code, len(read), *sorted({line.split()[0] for line in remarks})))
        self.assertGreater(len(seen), 5 if CHANGES >= 1000 else 0)


if __name__ == "__main__":
    unittest.main()
