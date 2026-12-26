# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""kirima-db make and kirima-db sources: databases from the files of a run."""
import gzip
import hashlib
import io
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "src"), os.path.join(HERE, "tests")]
from kirima_db import make, printed, reader, sources, spans  # noqa: E402
from test_samples import CHANGES, ENVIRONMENT, PROGRAM, SAMPLES, SEED, files_of, put, second  # noqa: E402

MATERIAL = os.path.join(SAMPLES, "material")
SUMMARY = """UVM_INFO uvm/base/uvm_report_server.svh(1009) @ {at}: reporter [UVM/REPORT/SERVER]\x20
--- UVM Report Summary ---

** Report counts by severity
UVM_INFO :{info:5}
UVM_WARNING :{warning:5}
UVM_ERROR :{error:5}
UVM_FATAL :{fatal:5}
** Report counts by id
{ids}

"""


def raw_of(*path):
    with open(os.path.join(*path), "rb") as file:
        return file.read()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def summary(at, ids, **counts):
    return SUMMARY.format(at=at, ids="\n".join(f"[{id}]{count:6}" for id, count in ids.items()), **{**dict.fromkeys(("info", "warning", "error", "fatal"), 0), **counts})


def result(steps="100", precision="1ns", reason="finish", exit_code=0, **more):
    counts = {**dict.fromkeys(("info", "warning", "error", "fatal", "assertion_failures"), 0), **more.pop("reports", {})}
    return {"schema": "kirimasim.result/1", "tool": {"name": "kirimasim"}, "args": ["tb.sv"], "seed": 0, "stage": "simulation", "exit_code": exit_code,
            "end": {"reason": reason, "time": {"steps": steps, "precision": precision, "text": "?"}}, "reports": counts, "files": {"waveforms": [], "coverage": []}, **more}


def scanned(text):
    return printed.scan(io.BytesIO(text.encode() if isinstance(text, str) else text))


def numbers(value):
    """A result as `make` reads it."""
    return reader.parse(json.dumps(value).encode())


def work(case):
    """A folder for a test, which works in it. It has two paths on every system, as the folder for temporary files has them on macOS."""
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    case.addCleanup(os.chdir, os.getcwd())
    folder = os.path.join(temporary.name, "work")
    os.mkdir(os.path.join(temporary.name, "real"))
    os.symlink("real", folder)
    os.chdir(folder)
    return folder


class Make(unittest.TestCase):
    def setUp(self):
        self.work = work(self)

    def put(self, name, content):
        with open(name, "wb") as file:
            file.write(content if isinstance(content, bytes) else content.encode() if isinstance(content, str) else json.dumps(content).encode())
        return name

    def make(self, *arguments, name="run.ksdb", keep_it=False, **more):
        """The exit code, the lines, and what both readers say of the database, which is complete if there is one. The second reads folders only."""
        code, out, remarks = make.Maker(name, *arguments, **more).run()
        self.assertEqual({line.split()[0] for line in remarks} - {"without", "unproven", "note", "error"}, set())
        said = [*out, *remarks]
        read = reader.read(name) if os.path.exists(name) else []
        self.assertEqual(read[:1], ["open complete"] if code < 2 else [])
        self.assertEqual(read, second(name) if os.path.isdir(name) else read)
        self.assertEqual(sorted(n for n in os.listdir() if n.startswith(name + ".")), [])  # nothing is left beside it
        if read and not keep_it:
            os.remove(name) if os.path.isfile(name) else shutil.rmtree(name)
        return code, said, read

    def run_(self, *arguments, folder=None):
        done = subprocess.run([*PROGRAM, *arguments], capture_output=True, encoding="utf-8", env=ENVIRONMENT, timeout=60, cwd=folder or self.work)
        return done.returncode, done.stdout, done.stderr

    # -- a run ----------------------------------------------------------------
    def test_the_samples_from_their_files(self):
        """The messages that are found in the log are those that a report catcher saw from within UVM: from them the sample was made."""
        for name, design in (("printed", "adder.sv"), ("printed-fixed", "adder_fixed.sv")):
            with self.subTest(name):
                stem = os.path.join(MATERIAL, name.replace("-", "_"))
                code, out, wrong = self.run_("sources", design, "printed_tb.sv", folder=MATERIAL)
                self.assertEqual((code, wrong), (0, ""))
                taken = json.loads(out)
                taken.pop("revision", None)  # that of this repository, if the tests run in one
                path = os.path.join(self.work, name + ".ksdb")
                code, out, wrong = self.run_("make", path, "--result", stem + ".result.json", "--log", stem + ".stdout.txt", "--sources", self.put("sources.json", taken) and
                                             os.path.join(self.work, "sources.json"), folder=MATERIAL)
                self.assertEqual((code, wrong), (0, ""), out)
                with open(os.path.join(SAMPLES, "good", name + ".expected"), encoding="utf-8") as file:
                    self.assertEqual(reader.read(path), file.read().split("\n")[:-1])
                self.assertEqual(out.split("\n")[-2], "manifest " + digest(raw_of(path, "manifest.json")))

    def test_a_finding_that_the_next_run_confirms(self):
        """A failed run, a report on it, and the summary of a run that passed: together they confirm a finding."""
        for name, design in (("printed", "adder.sv"), ("printed_fixed", "adder_fixed.sv")):
            with open(name + ".json", "w", encoding="utf-8") as file:
                file.write(self.run_("sources", design, "printed_tb.sv", folder=MATERIAL)[1])
            code, out, _ = self.run_("make", os.path.join(self.work, name + ".ksdb"), "--result", name + ".result.json", "--log", name + ".stdout.txt",
                                     "--sources", os.path.join(self.work, name + ".json"), folder=MATERIAL)
            self.assertEqual(code, 0, out)
        first, second = (digest(raw_of(name + ".ksdb", "manifest.json")) for name in ("printed", "printed_fixed"))
        by = {"schema": "kirima-db.triage/1", "of": first, "by": {"kind": "ai", "model": "m"}}
        self.put("first.json", {**by, "findings": [{"about": [{"record": "messages#4"}], "cause": "design", "claim": "The carry is lost.", "evidence": [
            {"ref": {"record": "messages#4"}, "quote": {"text": "the sum should be 110"}}, {"ref": {"part": "log", "line": 20}, "quote": "'h10"},
            {"ref": {"source": {"file": "adder.sv", "line": 5}}, "quote": "low <= a + b"}], "against": [], "open": [], "next": "Run with a register of 9 bits."}]})
        self.put("second.json", {**by, "answers": [{"finding": "first#0", "answer": "confirmed", "why": "The same three sums were compared, and none is wrong.", "evidence": [{"ref": {"run": second}}]}]})
        for name in ("first", "second"):
            self.assertEqual(self.run_("add", "printed.ksdb", name + ".json", "--sources", MATERIAL, "--runs", self.work), (0, f"report {name} ok\nadded extensions/triage/{name}.json\n", ""))
        code, out, _ = self.run_("compare", "printed.ksdb", "printed_fixed.ksdb")
        self.assertIn("\ngone messages#4 ", out)
        self.assertIn("== What speaks against the second run as a proof\nNothing that this program can see.", out)
        self.assertIn("finding first#0 by ai, confirmed: design ", self.run_("brief", "printed.ksdb", "--runs", self.work, "--sources", MATERIAL)[1])

    def demo(self, log="demo.sv:14: error: no grant [tb @ 325ns]\ndemo.sv:14: error: no grant [tb @ 375ns]\n", **more):
        """The run of the sample assert-force, which names a waveform and its coverage, each with a digest."""
        for name in ("demo.fst", "demo.coverage.json"):
            shutil.copyfile(os.path.join(MATERIAL, name), name)
        with open(os.path.join(MATERIAL, "result.json"), "rb") as file:
            self.put("result.json", {**json.load(file), **more})
        return "result.json", self.put("log.txt", log)

    def test_what_the_result_names(self):
        """A waveform and coverage go in when they have the digest that the result gives, and else they stay out."""
        arguments = self.demo()
        code, said, read = self.make(*arguments)
        self.assertEqual((code, said[:5]), (0, ["made run.ksdb, keep failure: the result has a first error", "part result attachments/result.json", "part coverage attachments/demo.coverage.json",
                                                "part waves waves/demo.fst", "part log attachments/log.txt"]))
        self.assertIn('span waves sim from="0" to="1060"', read)
        self.assertEqual([line for line in read if line.startswith("stream")], ["stream messages message 2 records, kept all"])
        for name, id in (("demo.fst", "waves"), ("demo.coverage.json", "coverage")):
            self.demo()
            with open(name, "ab") as file:
                file.write(b" ")
            code, said, read = self.make(*arguments)
            self.assertEqual((code, [line for line in said if line.startswith("without")]), (1, [f'without {id}: "{name}" has another digest than the one in the result, so it comes from another run']))
            self.assertFalse(any(line.startswith("part " + id) for line in read))
            os.remove(name)
            code, said, _ = self.make(*arguments)
            self.assertEqual((code, [line for line in said if line.startswith("without")]), (1, [f'without {id}: "{name}", which the result names, is not there']))

    def test_a_file_without_a_digest(self):
        """It must not be newer than the result. If it is not, it goes in, and that nothing more is known is said."""
        arguments = self.demo(files={"waveforms": ["demo.fst"], "waveforms_sha256": [None], "coverage": ["demo.coverage.json"]})
        for age, codes in ((-5, 1), (0, 1), (5, 1)):
            for name in ("demo.fst", "demo.coverage.json"):
                stat = os.stat("result.json")
                os.utime(name, ns=(stat.st_atime_ns, stat.st_mtime_ns + age * 10**9))
            code, said, read = self.make(*arguments)
            word = "without" if age > 0 else "unproven"
            self.assertEqual((code, [line.split(":")[0] for line in said if line.startswith(("without", "unproven"))]), (codes, [word + " coverage", word + " waves"]))
            self.assertEqual(any(line.startswith("part waves") for line in read), age <= 0)

    def test_a_file_of_another_kind(self):
        """A result can name any file. Without a digest that proves it, one that is no waveform and no coverage stays out: it may be a key of who calls the program."""
        for content, codes in (("-----BEGIN KEY-----", 1), ("", 1), ("key = $x", 1), (" \n$date", 1), (raw_of(MATERIAL, "demo.fst"), 1)):
            self.put("id_key", content)
            self.put("result.json", result("5", files={"waveforms": ["id_key"], "coverage": ["id_key"]}))
            code, said, read = self.make("result.json", keep="all")
            waves = content and content[0] in (" ", 0)
            self.assertEqual((code, [line for line in said if line.startswith("without")]), (codes, [
                'without coverage: "id_key" does not begin as a coverage file of kirimasim does', *([] if waves else ['without waves: "id_key" does not begin as a waveform file of kirimasim does'])]))
            self.assertEqual("part waves waveform ok" in read, bool(waves))
            self.put("result.json", result("5", files={"waveforms": ["id_key"], "waveforms_sha256": [digest(raw_of("id_key"))], "coverage": []}))
            self.assertIn("part waves waveform ok", self.make("result.json", keep="all")[2])  # who knows its digest knows the file

    def test_where_a_name_is_looked_for(self):
        """In the folder in which kirimasim ran, which is the working directory, and then beside the result. The digest tells which one is meant."""
        self.demo()
        os.mkdir("out")
        for name in ("result.json", "demo.fst", "demo.coverage.json"):
            os.rename(name, "out/" + name)
        self.assertEqual(self.make("out/result.json", "log.txt")[0], 0)
        self.put("demo.fst", "another file")
        code, said, _ = self.make("out/result.json", "log.txt")
        self.assertEqual((code, said[3]), (0, "part waves waves/demo.fst"))

    def test_a_waveform_that_is_too_large(self):
        arguments = self.demo()
        with unittest.mock.patch.object(make, "LARGEST", 100):
            code, said, read = self.make(*arguments)
        self.assertEqual((code, [line for line in said if line.startswith("without")]), (1, ['without waves: "demo.fst" has 710 bytes, and a waveform is taken up to 100']))

    def test_names_of_files(self):
        """The name of a waveform becomes one that a path may have. Two with one name get two."""
        names = ["w\u00e4ves (1).vcd", "a/.x.vcd", "b/x.vcd", "c/X.vcd", "-.vcd", "..vcd", "n" * 150 + ".vcd"]
        raw = raw_of(MATERIAL, "adder.vcd")
        for name in names:
            os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
            self.put(name, raw)
        self.put("result.json", result("80", files={"waveforms": names, "waveforms_sha256": [digest(raw)] * len(names), "coverage": []}))
        code, said, read = self.make("result.json", keep="all", keep_it=True)
        self.assertEqual((code, files_of("run.ksdb/waves")), (0, sorted(["w_ves__1_.vcd", "x.vcd", "x-2.vcd", "X-3.vcd", "-.vcd", "vcd", "n" * 100 + ".vcd"])))
        self.assertEqual([line.split()[1] for line in read if line.startswith("part waves")], ["waves", *(f"waves{i}" for i in range(2, 8))])

    # -- what is kept ---------------------------------------------------------
    def test_what_is_kept(self):
        """`auto` keeps all that is needed when a sign of a failure is there, or no result says that the run came to its end."""
        info, error = "tb.sv:1: info: done [tb @ 5ns]\n", "tb.sv:1: error: wrong [tb @ 5ns]\n"
        for value, log, more, keep in (
                (result(reports={"info": 1}), info, {}, "summary"), (result(reports={"error": 1}), error, {}, "failure"), (result(exit_code=1, reports={"info": 1}), info, {}, "failure"),
                (result(reports={"info": 1}, first_error={"kind": "limit"}), info, {}, "failure"), (result(reports={"info": 1}), info, {"origin": make.Origin(failed=True, why="w")}, "failure"),
                (result(reports={"info": 1}, exit_code=1), info, {"origin": make.Origin(failed=False, why="w")}, "summary"),
                (result(reports={"error": 1}), error, {"keep": "summary"}, "summary"), (result(reports={"info": 1}), info, {"keep": "all"}, "all"), (None, info, {}, "failure"),
                (result(), None, {}, "summary"), (result(exit_code=4), None, {}, "failure")):
            with self.subTest(log=log, keep=keep, more=more):
                code, said, read = self.make(value and self.put("result.json", value), log and self.put("log.txt", log), keep_it=True, **more)
                with open("run.ksdb/manifest.json", encoding="utf-8") as file:
                    self.assertEqual(json.load(file)["keep"], keep)
                self.assertTrue(said[0].startswith(f"made run.ksdb, keep {keep}: "))
                self.assertEqual(code, 0 if value else 1)
                streams = {"messages", *(["counts"] if keep == "summary" else [])} if log else set()
                self.assertEqual({line.split()[1] for line in read if line.startswith("stream")}, streams)
                self.assertEqual([line for line in read if line.startswith("part log")], [] if not log else ["part log log external"] if keep == "summary" else ["part log log ok"])
                shutil.rmtree("run.ksdb")

    def test_a_summary(self):
        """The last message of each object and ID, and the number of all with one severity. When some cannot be told, both logs say so."""
        log = "".join(f"tb.sv:{line}: {word}: {text} [{scope} @ {at}ns]\n" for line, word, text, scope, at in (
            (1, "info", "one", "tb", 1), (2, "warning", "two", "tb", 2), (3, "info", "three", "tb.d", 3), (1, "info", "four", "tb", 4)))
        code, _, read = self.make(self.put("result.json", result(reports={"info": 3, "warning": 1})), self.put("log.txt", log))
        records = [line.split(" data=")[0] + " " + " ".join(re.findall(r'"(?:text|count|severity)":"(\w+)"', line)) for line in read if line.startswith("record")]
        self.assertEqual((code, records), (0, ['record messages#0 at="3" object=scope["tb","d"] info three', 'record messages#1 at="4" object=scope["tb"] info four',
                                               'record counts#0 at="1" to="4" object=scope["tb"] 2 info', 'record counts#1 at="2" to="2" object=scope["tb"] 1 warning',
                                               'record counts#2 at="3" to="3" object=scope["tb","d"] 1 info']))
        self.assertEqual([line for line in read if line.startswith("stream")], ["stream messages message 2 records, kept some", "stream counts message.count 3 records, kept all"])
        _, _, read = self.make(self.put("result.json", result(reports={"info": 4, "warning": 1})), "log.txt")
        self.assertEqual([line[-9:] for line in read if line.startswith("stream")], ["kept some"] * 2)
        self.put("log.txt", "".join(f"tb.sv:1: info: i [tb @ {at}ns]\n" for at in (30, 10, 20)))  # a log in another order than that of the times
        _, _, read = self.make(self.put("result.json", result(reports={"info": 3})), "log.txt")
        self.assertEqual([line.split(" object")[0] for line in read if line.startswith("record")], ['record messages#0 at="20"', 'record counts#0 at="10" to="30"'])

    # -- the messages of a log ------------------------------------------------
    def test_what_is_a_message(self):
        """Each form of UVM and of kirimasim, and what only looks like one."""
        for line, expected in (
                ("UVM_INFO @ 0: reporter [RNTST] Running test t...", ("uvm", "info", "RNTST", "Running test t...", "component", [], None, None, 0, 0, None)),
                ("UVM_ERROR tb/scb.svh(90) @ 60: uvm_test_top.env.scb[1.2] [SCB] a [b] c @ 5: d [e] f", ("uvm", "error", "SCB", "a [b] c @ 5: d [e] f", "component", ["uvm_test_top", "env", "scb[1.2]"], "tb/scb.svh", 90, 60, 0, None)),
                ("UVM_WARNING(UVM_LOW) a b.sv(1) @    1.250 ns: top [MY ID] ", ("uvm", "warning", "MY ID", "", "component", ["top"], "a b.sv", 1, 1250, 3, "ns")),
                ("UVM_FATAL t.sv(7) @ 5ps: top.sqr@@seq.sub [S] t", ("uvm", "fatal", "S", "t", "sequence", ["top", "sqr", "seq", "sub"], "t.sv", 7, 5, 0, "ps")),
                ("UVM_INFO t.sv(7) @ 5: reporter@@seq [S] t", ("uvm", "info", "S", "t", "sequence", ["seq"], "t.sv", 7, 5, 0, None)),
                ("t.sv:9: error: with [brackets] and @ 5ns] in it [tb.g[3] @ 0ps]", ("task", "error", None, "with [brackets] and @ 5ns] in it", "scope", ["tb", "g[3]"], "t.sv", 9, 0, 0, "ps")),
                ("t.sv:9: info:  [tb @ 13000ps]", ("task", "info", None, "", "scope", ["tb"], "t.sv", 9, 13000, 0, "ps")),
                ("t.sv:9:5: fatal: x [tb.\\a.b .c @ 1s]", ("task", "fatal", None, "x", "scope", ["tb", "a.b", "c"], "t.sv", 9, 1, 0, "s")),
                ("t.sv:9: error: x [tb.\\odd.name  @ 1us]", ("task", "error", None, "x", "scope", ["tb", "odd.name"], "t.sv", 9, 1, 0, "us")),
                ("t.sv:11: warning: unique case violation: no item matches [tb @ 3000ps]", ("tool", "warning", None, "unique case violation: no item matches", "scope", ["tb"], "t.sv", 11, 3000, 0, "ps")),
                ("t.sv:5: error: no solver [kirima-randomize-no-solver] [tb @ 1fs]", ("tool", "error", None, "no solver [kirima-randomize-no-solver]", "scope", ["tb"], "t.sv", 5, 1, 0, "fs")),
                ("UVM_ERROR of no report", None), ("UVM_ERROR : 5", None), (" UVM_INFO @ 0: reporter [A] b", None), ("UVM_INFO @ 0 clocks: reporter [A] b", None), ("UVM_INFO @ 0: a b [A] c", None),
                ("t.sv:9: warning: elaboration [tb]", None), ("t.sv:9:3: warning: unknown escape [-Wunknown]", None), ("kirimasim: error: x [tb @ 5ns]", None), ("[tb @ 5ns]", None), ("", None),
                ("UVM_INFO @ 0: " + "a" * 10001 + " [A] b", None)):
            with self.subTest(line[:60]):
                found = [(m.by, m.severity, m.id, m.text, m.type, m.path, m.file, m.row, m.number, m.places, m.unit) for m in scanned(line + "\r\n").messages]
                self.assertEqual(found, [expected] if expected else [])

    def test_a_message_of_several_lines(self):
        """`lines` goes up to the next message, whatever stands there. A message of $error has its scope and its time in the last of its lines."""
        log = scanned("compiled\nt.sv:3:1: warning: w\nUVM_INFO @ 0: reporter [A] a\n table\n\nt.sv:9: warning: two\nlines and\nmore [tb @ 5ns]\nprinted\nt.sv:9: error: \n [tb @ 6ns]\nt.sv:1: error: begun\nUVM_INFO @ 7: reporter [B] b\nx [tb @ 8ns]\nlast")
        self.assertEqual([(m.line, m.lines, m.severity, m.text, m.path) for m in log.messages],
                         [(3, 3, "info", "a", []), (6, 4, "warning", "two", ["tb"]), (10, 3, "error", "", ["tb"]), (13, 3, "info", "b", [])])
        self.assertEqual(scanned("").messages, [])

    def test_text_of_any_bytes(self):
        """A byte that is not UTF-8 is written as an escape, and a control character stays below the limit of a line."""
        log = b"UVM_ERROR @ 0: reporter [A] caf\xe9 \x00\x1b[2J \xe2\x80\xa8\nUVM_INFO @ 0: reporter [B] " + b"\x01" * 300_000 + b"\n" + summary(0, {"A": 1, "B": 1}, error=1, info=1).encode()
        code, said, read = self.make(self.put("result.json", result("0")), self.put("log.txt", log))
        self.assertEqual((code, [line for line in said if line.startswith("note")]), (0, ["note the text of 1 message was cut after 100000 characters. The log has it whole"]))
        self.assertIn('"text":"caf\\\\xe9 \\u0000\\u001b[2J \u2028"', next(line for line in read if line.startswith("record messages#0")))

    def test_the_counts(self):
        """The messages are all there only if they are as many as UVM and the result count. Each reason against it is said."""
        a, b = "UVM_INFO @ 5: reporter [A] a\n", "UVM_ERROR @ 5: reporter [B] b\n"
        error = "t.sv:1: error: e [tb @ 1ns]\n"
        for text, reports, said in (
                (a + b + summary(5, {"A": 1, "B": 1}, info=1, error=1), {}, []), (error, {"error": 1}, []), ("", {}, []), ("nothing to see\n", {}, []),
                (a + summary(5, {"A": 1, "B": 1}, info=1, error=1), {}, ['UVM counts 1 message of the severity "error", and the log has 0', 'UVM counts 1 message with the ID "B", and the log has 0']),
                (a + b + summary(5, {"A": 1}, info=1), {}, ['UVM counts 0 messages of the severity "error", and the log has 1', 'UVM counts 0 messages with the ID "B", and the log has 1']),
                (a, {}, ["Something in the log names UVM"]), ("in file included from uvm/uvm_pkg.sv:57:\n[ERR] by a report server of its own\n", {}, ["Something in the log names UVM"]),
                (summary(5, {}) + a, {}, ["1 message of UVM came after its summary"]), (a + summary(5, {"A": 1}, info=1) + a + summary(5, {"A": 2, "UVM/REPORT/SERVER": 1}, info=3), {}, []),
                (a + summary(5, {"A": 1}, info=1) + summary(5, {"A": 1}, info=1), {}, ["UVM counts 1 message of the severity", 'UVM counts 0 messages with the ID "UVM/REPORT/SERVER"']),
                (error, {"error": 2}, ["The result counts 2 of $error, and the log has 1"]), (error, {"error": 1, "warning": 1}, ["The result counts 1 of $warning, and the log has 0"]),
                ("t.sv:1: warning: priority if violation: x [tb @ 1ns]\n", {}, []), ("t.sv:1: error: x [kirima-a] [tb @ 1ns]\n", {"error": 1}, []),
                ("", {"timing_violations": 0}, []), ("", {"timing_violations": 2}, ["The simulator reported 2 timing violations"]), (error, {"error": None}, ["The result counts null of $error"]),
                ("".join(f"UVM_INFO @ 5: reporter [{i}] a\n" for i in range(9)) + summary(5, {}, info=9), {}, [f'UVM counts 0 messages with the ID "{i}"' for i in range(5)] + ["The same holds for 4 more"])):
            with self.subTest(text[:40], reports=reports):
                found = printed.doubts(scanned(text), numbers(result(reports=reports)))
                self.assertEqual(len(found), len(said), found)
                for one, begin in zip(found, said):
                    self.assertTrue(one.startswith(begin), one)
        self.assertEqual(printed.doubts(scanned(error), {}), ["No result says how many messages of $error and its like there were"])

    def test_an_error_that_ended_the_run(self):
        """The result does not count it, and it is one of the simulator, also when it has no name of its own."""
        text = "t.sv:1: error: e [tb @ 1ns]\nt.sv:5: error: $readmemh: cannot open [tb @ 2ns]\nt.sv:9: error: in final [tb @ 2ns]\n"
        first = {"kind": "runtime", "message": "$readmemh: cannot open", "file": "t.sv", "line": 5}
        log = scanned(text)
        self.assertEqual(printed.doubts(log, numbers(result(reason="error", reports={"error": 2}, first_error=first))), [])
        self.assertEqual([m.by for m in log.messages], ["task", "tool", "task"])
        log = scanned(text)  # another error came first, so the result does not name it
        self.assertEqual(printed.doubts(log, numbers(result(reason="error", reports={"error": 2}, first_error={"kind": "error", "message": "e"}))), [])
        self.assertEqual([m.by for m in log.messages], ["task", "task", "tool"])
        self.assertEqual(printed.doubts(scanned("printed nothing\n"), numbers(result(reason="error", first_error=first))), [])

    def test_times(self):
        """In steps of the precision. A bare number has the unit with which the summary of UVM stands at the end of the run."""
        def log(*at, end=None):
            return "".join(f"UVM_INFO @ {time}: reporter [A] a\n" for time in at) + (summary(end, {"A": len(at)}, info=len(at)) if end is not None else "")

        for text, value, expected in (
                (log("0", "60", end="80"), ("80", "1ns"), [0, 60, 80]), (log("0", "60000", end="80000"), ("80000", "1ps"), [0, 60000, 80000]),
                (log("0.000", "60.000", end="80.000"), ("80000", "1ps"), [0, 60000, 80000]), (log("0", "0.060", end="0.080"), ("80", "1ns"), [0, 60, 80]),
                (log("0", "60.000 ns", end="80.000 ns"), ("800", "100ps"), [0, 600, 800]), (log("0", "6", end="8"), ("8", "10ns"), [0, 6, 8]),
                (log("0.0", "12.3", end="80.0"), ("80000", "1ps"), [(0, 50), (12250, 12350), (79950, 80000)]), (log("12", end="80"), ("80000", "1ps"), [(11500, 12500), (79500, 80000)]),
                (log("12 ns", end="80 ns"), ("80300", "1ps"), [(11500, 12500), (79500, 80300)]), (log("60", end="80"), ("80300", "1ps"), [(59500, 60500), (79500, 80300)]),
                ("t.sv:1: error: e [tb @ 1200ps]\n" + log("0", end="0"), ("12", "100ps"), [12, 0, 0]), ("t.sv:1: error: e [tb @ 1200ps]\n", ("12", "100ps"), [12]),
                (log("60", end="70"), ("80", "1ns"), "none fits"), (log("60"), ("60", "1ns"), "did not end with its summary"), (log("60", end="80") + log("80"), ("80", "1ns"), "did not end with its summary"),
                (log("60", "61.000", end="80.000"), ("80", "1ns"), "in more than one form"), (log("90", end="80"), ("80", "1ns"), "in line 1 of the log"),
                ("t.sv:1: error: e [tb @ 1250ps]\n", ("12", "100ps"), "in line 1 of the log"), ("t.sv:1: error: e [tb @ 1300ps]\n", ("12", "100ps"), "in line 1 of the log")):
            with self.subTest(text[:60], value=value):
                found = scanned(text)
                why = printed.times(found, numbers(result(*value)))
                if isinstance(expected, str):
                    self.assertIn(expected, why or "")
                else:
                    self.assertEqual((why, [(m.at, m.to) for m in found.messages]), (None, [one if isinstance(one, tuple) else (one, one) for one in expected]))
        for value in ({}, {"end": None}, {"end": {"reason": "finish"}}, {"end": {"time": {"steps": 5, "precision": "1ns"}}}, {"end": {"time": {"steps": "5", "precision": "1 minute"}}}):
            self.assertEqual(printed.times(scanned(log("0", end="0")), value), "No result says when the run ended")
        self.assertIn("did not end with its summary", printed.times(scanned(log("60", end="60")), numbers(result("60", "1ns", "time_limit"))))

    def test_a_precision_that_no_axis_has(self):
        """The time of the end is no use then, and nothing gets a time."""
        self.put("log.txt", "tb.sv:1: info: i [tb @ 15ns]\n")
        for precision in ("15ns", "1", "1 ns", 1, None, "1ks"):
            code, said, read = self.make(self.put("result.json", result("5", precision, reports={"info": 1})), "log.txt", keep="all")
            self.assertEqual((code, said[-1]), (1, "without times: No result says when the run ended. The messages have no time"), said)
            self.assertIn("record messages#0 object", "\n".join(read))

    def test_messages_without_a_time(self):
        """Then the log of messages has no axis, and the brief still finds the failure."""
        log = "UVM_ERROR t.sv(5) @ 60: top.scb [SCB] wrong\n" + summary(70, {"SCB": 1}, error=1)
        code, said, read = self.make(self.put("result.json", result("80")), self.put("log.txt", log), keep_it=True)
        self.assertEqual((code, [line for line in said if line.startswith("without")]), (1, ["without times: The times of UVM have no unit, and none fits the time at which the run ended. The messages have no time"]))
        self.assertTrue(any(line.startswith('record messages#0 object=component["top","scb"] data=') for line in read))
        self.assertIn("\nrecord messages#0 object=", self.run_("brief", "run.ksdb")[1])

    def test_the_log_alone(self):
        """A run that was killed leaves no result."""
        code, said, read = self.make(None, self.put("log.txt", "UVM_ERROR @ 5: top [A] a\nt.sv:1: error: e [tb @ 1ns]\n"))
        self.assertEqual((code, said[0]), (1, "made run.ksdb, keep failure: no result says that the run came to its end"))
        self.assertEqual([line for line in read if line.startswith(("part", "stream"))], ["part log log ok", "part messages stream ok", "part make attachment ok", "stream messages message 2 records, kept some"])
        self.assertFalse(any(" at=" in line for line in read))

    def test_the_log_of_another_run(self):
        """It names its command line, its seed, its end. When one of them is another one than in the result, it stays out."""
        def log(args="--top=tb a.sv", seed=7, end="finish at 80 ns"):
            return f"kirimasim: info: kirimasim 0.7.4 (commit 0) seed={seed} args: {args}\nt.sv:1: info: i [tb @ 1ns]\n" + (f"kirimasim: info: {end}\n" if end else "")

        value = result("80", args=["--top=tb", "a.sv"], seed=7, reports={"info": 1})
        value["end"]["time"]["text"] = "80 ns"
        self.put("result.json", value)
        for text, why in ((log(), None), (log(end=None), None), (log(seed=8), "command line or seed"), (log(args="--top=tb b.sv"), "command line or seed"),
                          (log(end="finish at 90 ns"), "time or reason"), (log(end="fatal at 80 ns"), "time or reason")):
            with self.subTest(text[40:]):
                code, said, read = self.make("result.json", self.put("log.txt", text))
                self.assertEqual((code, any(line.startswith("part log") for line in read)), (int(why is not None), why is None))
                self.assertEqual(any(line.startswith("without log: ") and why in line for line in said), True) if why else None

    def test_a_run_that_did_not_begin(self):
        """An error in the sources: there is a result and a log, and no simulation that could have had messages."""
        value = {"schema": "kirimasim.result/1", "args": ["a.sv"], "seed": 0, "stage": "elaboration", "exit_code": 2, "first_error": {"kind": "input", "message": "m"}, "files": {"waveforms": [], "coverage": []}}
        code, said, read = self.make(self.put("result.json", value), self.put("log.txt", "a.sv:1:1: error: m\n"))
        self.assertEqual((code, said[0], said[-1]), (0, "made run.ksdb, keep failure: the exit code is 2", 'note the run ended in its stage "elaboration". There are no messages of a simulation'))
        self.assertEqual(read[1:], ["part result result ok", "part log log ok", "part make attachment ok"])

    # -- the sources ----------------------------------------------------------
    def test_the_digests_of_sources(self):
        """Files and folders, each file once, without what begins with a dot. The commit only when no file differs from it."""
        for folder in ("rtl/sub", "rtl/.git", "rtl/old.ksdb", "tb"):
            os.makedirs(folder)
        for name in ("rtl/a.sv", "rtl/sub/b.svh", "rtl/.hidden", "rtl/.git/config", "rtl/old.ksdb/manifest.json", "tb/t b.sv", "tb/\u540d.sv", "c.f"):
            self.put(name, name)
        names = ["c.f", "rtl/a.sv", "rtl/sub/b.svh", "tb/t b.sv", "tb/\u540d.sv"]
        code, out, wrong = self.run_("sources", "c.f", "rtl", "./tb/", "rtl/a.sv")
        self.assertEqual((code, wrong, json.loads(out)), (0, "", {"schema": "kirima-db.sources/1", "files": [{"file": name, "sha256": digest(name.encode())} for name in names]}))
        self.assertEqual(json.loads(self.run_("sources", "../c.f", folder=os.path.join(self.work, "rtl"))[1])["files"][0]["file"], "../c.f")
        for path in ("no-such-file", "rtl/none.sv"):
            code, out, wrong = self.run_("sources", "c.f", path)
            self.assertEqual((code, out, wrong), (2, "", f"kirima-db sources: {path}: No such file or directory\n"))

        def git(*arguments):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True)

        git("init", "-q", ".")
        self.assertNotIn("revision", json.loads(self.run_("sources", "rtl")[1]))  # there is no commit yet
        git("add", "rtl", "tb")
        git("commit", "-q", "-m", "m")
        head = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, encoding="utf-8").stdout.strip()
        self.assertEqual(json.loads(self.run_("sources", "rtl", "tb")[1])["revision"], head)
        self.assertEqual(json.loads(self.run_("sources", "a.sv", "../tb", folder=os.path.join(self.work, "rtl"))[1])["revision"], head)
        self.assertNotIn("revision", json.loads(self.run_("sources", "rtl", "c.f")[1]))  # which is not in the commit
        self.put("rtl/a.sv", "changed")
        self.assertNotIn("revision", json.loads(self.run_("sources", "rtl", "tb")[1]))
        self.assertEqual(json.loads(self.run_("sources", "tb")[1])["revision"], head)

    def test_the_sources_of_a_run(self):
        """A file that no longer has the digest that was taken before the run stays out, and so does the name of the commit then."""
        os.makedirs("p/rtl")
        for name in ("p/rtl/a.sv", "p/b.sv", "c.sv"):
            self.put(name, name)
        self.put("result.json", result())
        taken = {**sources.take(["p", "c.sv"]), "revision": "r1"}
        self.put("sources.json", taken)

        def said(root=None):
            code, lines, read = self.make("result.json", None, "sources.json", None, root)
            return code, [line for line in read if line.startswith(("revision", "source"))], [line for line in lines if line.startswith(("without", "sources"))]

        def lines(*names):
            return [f'source "{name}" {digest(text.encode())}' for name, text in names]

        self.assertEqual(said(), (0, ['revision "r1"', *lines(("p/b.sv", "p/b.sv"), ("p/rtl/a.sv", "p/rtl/a.sv"), ("c.sv", "c.sv"))], ["sources 3 files, revision r1"]))
        self.assertEqual(said("p"), (1, ['revision "r1"', *lines(("b.sv", "p/b.sv"), ("rtl/a.sv", "p/rtl/a.sv"))], ["sources 2 files, revision r1", 'without source "c.sv": it lies outside of the root']))
        self.put("p/b.sv", "changed")
        os.remove("c.sv")
        why = "it is not there, or no longer the text that it was before the run"
        self.assertEqual(said(), (1, lines(("p/rtl/a.sv", "p/rtl/a.sv")), ["sources 1 file", f'without source "p/b.sv": {why}', f'without source "c.sv": {why}']))
        self.put("sources.json", {**taken, "files": [{"file": f"{i}.sv", "sha256": "0" * 64} for i in range(12)]})
        self.assertEqual((len(said()[2]), said()[2][-1]), (12, "without sources: the same holds for 2 more"))

    def test_the_place_of_a_message(self):
        """A source is named from the root. One outside of it has an empty name, and one that is not known none at all."""
        os.makedirs("p/rtl")
        log = "".join(f"{name}:5: info: i [tb @ 1ns]\n" for name in ("p/rtl/a.sv", os.path.join(self.work, "p", "b.sv"), "p/../c.sv", "/usr/x.sv")) + "?:0: info: i [tb @ 1ns]\np/rtl/a.sv:9007199254740993: info: i [tb @ 1ns]\n"
        self.put("result.json", result(reports={"info": 6}))
        self.make("result.json", self.put("log.txt", log), root="p", keep="all", keep_it=True)
        with open("run.ksdb/events/messages.jsonl", encoding="utf-8") as file:
            self.assertEqual([line.get("source", {}).get("file") for line in map(json.loads, file) if "n" in line], ["rtl/a.sv", "b.sv", "", "", None, None])

    def test_what_stands_before_a_message(self):
        """$write may have printed something on the line of a message. It is no part of the name of the file, which is one that is there."""
        os.mkdir("rtl")
        for name in ("tb.sv", "a b.sv", "rtl/x.sv"):
            self.put(name, "")
        names = {"tb.sv": "tb.sv", "....tb.sv": "tb.sv", "write 0 tb.sv": "tb.sv", "7tb.sv": "tb.sv", "a b.sv": "a b.sv", "b.sv": "b.sv", ". rtl/x.sv": "rtl/x.sv",
                 "t=5: " + self.work + "/tb.sv": "tb.sv", "old/tb.sv": "old/tb.sv", "gone.sv": "gone.sv", "a gone.sv": None, ". ?": None, "tb.sv ": None}
        log = "".join(f"{name}:5: info: i [tb @ 1ns]\n" for name in names)
        self.put("result.json", result(reports={"info": len(names)}))
        code, said, _ = self.make("result.json", self.put("log.txt", log), keep="all", keep_it=True)
        self.assertEqual((code, said[-2]), (0, "stream messages 13 records, kept all"))
        with open("run.ksdb/events/messages.jsonl", encoding="utf-8") as file:
            self.assertEqual([line.get("source", {}).get("file") for line in map(json.loads, file) if "n" in line], list(names.values()))

    # -- the files ------------------------------------------------------------
    def test_nothing_is_written_over(self):
        """What has the name of the database stays, whatever it is, and nothing is left beside it."""
        self.put("result.json", result())
        for prepare in (lambda: os.mkdir("run.ksdb"), lambda: self.put("run.ksdb", "x"), lambda: os.symlink("nowhere", "run.ksdb")):
            prepare()
            for one_file in (False, True):
                self.assertEqual((*make.Maker("run.ksdb", "result.json", one_file=one_file).run(), sorted(os.listdir())),
                                 (2, [], ["error run.ksdb is there already. Nothing is written over"], ["result.json", "run.ksdb"]))
            os.rmdir("run.ksdb") if os.path.isdir("run.ksdb") else os.remove("run.ksdb")
        for one_file in (False, True):  # somebody else is faster
            def slowly(maker, *arguments):
                os.mkdir("run.ksdb")
                self.put("run.ksdb/x", "y")
            with unittest.mock.patch.object(make.Maker, "fill", slowly):
                code, out, _ = make.Maker("run.ksdb", "result.json", one_file=one_file).run()
            self.assertEqual((code, out, files_of("run.ksdb"), sorted(os.listdir())), (2, [], ["x"], ["result.json", "run.ksdb"]))
            shutil.rmtree("run.ksdb")

    def test_the_database_keeps_what_was_said(self):
        """Who gets nothing but the database reads there what was left out and what could not be compared. What is said is data for him."""
        self.put("result.json", result("60", reports={"error": 1}, files={"waveforms": ["gone\n== x.vcd"], "coverage": []}))
        self.put("log.txt", "tb.sv:1: error: bad [tb @ 5ns]\n")
        code, said, read = self.make("result.json", "log.txt", keep_it=True)
        remarks = [line for line in said if line.startswith(("without", "unproven", "note"))]
        self.assertEqual((code, remarks), (1, ['without waves: "gone\\u000a== x.vcd", which the result names, is not there']))
        with open("run.ksdb/attachments/make.json", encoding="utf-8") as file:
            self.assertEqual(json.load(file), {"schema": "kirima-db.make/1", "remarks": [{"line": "without", "what": "waves", "text": '"gone\\u000a== x.vcd", which the result names, is not there'}]})
        self.assertIn("part make attachment ok", read)
        brief = self.run_("brief", "run.ksdb")[1]
        line = '- kirima-db make had to leave out "waves": "\\"gone\\\\u000a== x.vcd\\", which the result names, is not there"\n'
        self.assertIn("== What this database does not say\n" + line, brief)
        self.put("result2.json", result("70"))
        self.make("result2.json", self.put("log2.txt", ""), name="second.ksdb", keep_it=True)
        self.assertNotIn("kirima-db make", self.run_("compare", "run.ksdb", "second.ksdb")[1])
        self.assertIn("- Of the second run kirima-db make had to leave out", self.run_("compare", "second.ksdb", "run.ksdb")[1])
        for raw in (b"", b"[]", b'{"schema": "kirima-db.make/2", "remarks": [{"line": "note", "text": "x"}]}', b'{"schema": "kirima-db.make/1"}', b'{"schema": "kirima-db.make/1", "remarks": 5}',
                    b'{"schema": "kirima-db.make/1", "remarks": [5, {"line": 5, "text": "x"}, {"line": "note"}, {"line": "note", "text": "x", "what": 5}]}'):
            put("run.ksdb", "attachments/make.json", raw)
            code, brief, wrong = self.run_("brief", "run.ksdb")
            self.assertEqual((code, wrong, "kirima-db make" in brief), (0, "", False), raw)
        put("run.ksdb", "attachments/make.json", b'{"schema": "kirima-db.make/1", "remarks": [{"line": "new", "text": "a\\nb"}]}')
        self.assertIn('- kirima-db make says: "a\\u000ab"\n', self.run_("brief", "run.ksdb")[1])

    def test_what_makes_no_database(self):
        """A file that is not there or is another one. Then nothing is written."""
        self.put("result.json", result())
        for name, content in (("text", "x"), ("list", []), ("other", {"schema": "kirimasim.result/2"}), ("twice", b'{"schema":"kirimasim.result/1","schema":"kirimasim.result/1"}'), ("bytes", b"\xff")):
            self.put(name, content)
        for arguments in (("none",), ("text",), ("list",), ("other",), ("twice",), ("bytes",), ("result.json", "none"), ("result.json", None, "none"), ("result.json", None, "other"),
                          ("result.json", None, "text"), ("result.json", None, None, "none"), ("result.json", None, None, "result.json"), (".",), ("result.json", ".")):
            with self.subTest(arguments):
                before = sorted(os.listdir())
                code, out, remarks = make.Maker("run.ksdb", *arguments).run()
                self.assertEqual((code, out, len(remarks), sorted(os.listdir())), (2, [], 1, before))
                self.assertTrue(remarks[0].startswith("error "), remarks)
        self.put("file", "x")
        self.assertEqual(make.Maker("file/run.ksdb", "result.json").run()[0], 2)

    def test_a_design(self):
        self.put("result.json", result())
        code, _, read = self.make("result.json", None, None, os.path.join(MATERIAL, "design.json"))
        self.assertEqual((code, read[1:]), (0, ["part result result ok", "part design design ok"]))

    def test_the_input_stays_as_it_is(self):
        arguments = self.demo()
        before = {name: (raw_of(name), os.stat(name).st_mtime_ns) for name in os.listdir()}
        self.make(*arguments)
        self.assertEqual({name: (raw_of(name), os.stat(name).st_mtime_ns) for name in os.listdir()}, before)

    def test_one_file(self):
        """The same lines. The manifest comes first, and nothing of this machine is in it."""
        arguments = self.demo()
        _, _, folder = self.make(*arguments)
        code, said, read = self.make(*arguments, one_file=True, keep_it=True)
        self.assertEqual((code, read), (0, folder))
        with zipfile.ZipFile("run.ksdb") as archive:
            entries = archive.infolist()
            self.assertEqual(entries[0].filename, "manifest.json")
            self.assertEqual({(entry.date_time, entry.external_attr >> 16, entry.flag_bits & 1) for entry in entries}, {((1980, 1, 1, 0, 0, 0), 0o644, 0)})
        os.remove("run.ksdb")
        with unittest.mock.patch("os.link", side_effect=PermissionError(1, "no hard links")):  # as on some file systems
            self.assertEqual(self.make(*arguments, one_file=True)[2], folder)

    def test_a_large_log_is_compressed(self):
        """The printed text and the log of messages. Their lines are the same, and the reader counts them."""
        count = 9000
        text = "".join(f"t.sv:{i % 50 + 1}: info: message {i} of many [tb.u{i % 7} @ {i}ns]\n" for i in range(count)) + "z" * (1 << 20)
        code, said, read = self.make(self.put("result.json", result("9000", reports={"info": count})), self.put("log.txt", text), keep="all", keep_it=True)
        self.assertEqual((code, files_of("run.ksdb")), (0, ["attachments/log.txt.gz", "attachments/result.json", "events/messages.jsonl.gz", "manifest.json"]))
        self.assertIn(f"stream messages message {count} records, kept all", read)
        self.assertEqual(gzip.decompress(raw_of("run.ksdb", "attachments", "log.txt.gz")), text.encode())
        self.assertNotIn("note", " ".join(line.split()[0] for line in read))

    def test_spans(self):
        """From when to when a waveform holds values, from FST and VCD files with pauses."""
        def number(value):
            out = b""
            while value > 127:
                out, value = out + bytes([value & 127 | 128]), value >> 7
            return out + bytes([value])

        def fst(first, turns=(), step=-9):
            head = struct.pack(">QQ", first, 999) + bytes(48) + struct.pack("b", step) + bytes(256)
            blocks = [(0, head)] + ([(2, number(len(turns)) + b"".join(bytes([on]) + number(more) for on, more in turns))] if turns else []) + [(8, b"values")]
            return b"".join(bytes([kind]) + struct.pack(">Q", len(raw) + 8) + raw for kind, raw in blocks)

        def vcd(first, turns="", scale="1 ns"):
            return f"$date x $end\n$timescale\n {scale}\n$end\n$enddefinitions $end\n#{first}\n$dumpvars\n0!\n$end\n{turns}#90\n1!\n".encode()

        pause = "#40\n$dumpoff\nx!\n$end\n#300\n$dumpon\n0!\n$end\n"
        for raw, precision, last, expected in (
                (fst(0), "1ns", 1000, [(0, 1000)]), (fst(20), "1ns", 1000, [(20, 1000)]), (fst(0, [(0, 40), (1, 260)]), "1ns", 1000, [(0, 39), (300, 1000)]),
                (fst(0, [(0, 40)]), "1ns", 1000, [(0, 39)]), (fst(0, [(0, 0), (1, 5)]), "1ns", 10, [(5, 10)]), (fst(3), "1ps", 9000, [(3000, 9000)]), (fst(0, step=-12), "1ns", 10, None),
                (vcd(0), "1ns", 1000, [(0, 1000)]), (vcd(0, pause), "1ns", 1000, [(0, 39), (300, 1000)]), (vcd(20, "#40\n$dumpoff\nx!\n$end\n"), "1ns", 90, [(20, 39)]), (vcd(1, scale="10ns"), "1ns", 99, [(10, 99)]),
                (vcd(0, "$comment the dump limit of 300 bytes was reached $end\n"), "1ns", 90, None), (vcd(0, "#x\n$dumpoff\n"), "1ns", 90, None), (b"$date $end\n", "1ns", 5, None), (b"", "1ns", 5, None), (b"\0\0", "1ns", 5, None),
                (fst(0)[:200], "1ns", 5, None), (fst(0) + b"\2", "1ns", 5, None), (fst(0) + b"\2" + struct.pack(">Q", 1 << 62) + b"x", "1ns", 5, None), (b"\xfe" + bytes(400), "1ns", 5, None)):
            with self.subTest(raw[:3], last=last, expected=expected):
                self.assertEqual(spans.spans(self.put("wave", raw), precision, last), expected)
        self.assertIsNone(spans.spans("none", "1ns", 5))

    # -- the documents and the command ----------------------------------------
    def test_the_example_of_the_manual(self):
        """The commands of the manual, on the files of the sample, print what the manual shows. Lines left out are marked, and so are cut ones."""
        shutil.copytree(MATERIAL, "material")
        for name in ("USER_MANUAL.md", "USER_MANUAL.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                (commands, output), = re.findall(r"```sh\ncd samples/material\n(kirima-db sources .*?)```\n\n```text\n(.*?)```", file.read(), re.S)
                first, second = (command.split() for command in commands.splitlines())
                self.assertEqual((first[:2], first[-2:]), (["kirima-db", "sources"], [">", "sources.json"]))
                self.put("material/sources.json", self.run_(*first[1:-2], folder="material")[1])
                code, out, remarks = self.run_(*second[1:], folder="material")
                self.assertEqual((code, remarks), (0, ""))
                printed_ = iter(out.splitlines())
                for line in output.splitlines():
                    self.assertTrue(line == "\u2026" or any(line == p or line.endswith("\u2026") and p.startswith(line[:-1]) for p in printed_), line)
                shutil.rmtree("material/run.ksdb")

    def test_calls_in_a_wrong_way(self):
        self.put("result.json", result())
        for arguments in (("make", "run.ksdb"), ("make", "run", "--result", "result.json"), ("make", "--result", "result.json"), ("make", "run.ksdb", "--result", "result.json", "--keep", "some"),
                          ("make", "run.ksdb", "result.json"), ("sources",)):
            with self.subTest(arguments):
                code, out, wrong = self.run_(*arguments)
                self.assertEqual((code, out, wrong.startswith("usage: ")), (3, "", True))
        self.assertEqual(os.listdir(), ["result.json"])

    def test_no_text_of_a_run_makes_up_a_line(self):
        """A name in the result cannot look like a line of the program."""
        self.put("result.json", result(files={"waveforms": ["x\npart waves waves/x.vcd\x1b[2J"], "coverage": []}))
        code, out, remarks = self.run_("make", "run.ksdb", "--result", "result.json", "--keep", "all")
        self.assertEqual((code, len(out.splitlines())), (1, 4), out)
        self.assertEqual(remarks, 'without waves: "x\\u000apart waves waves/x.vcd\\u001b[2J", which the result names, is not there\n')

    def test_changed_files_have_an_answer(self):
        """Whatever stands in the files of a run, there is a database that a reader calls complete, or none and a reason."""
        rng, seen = random.Random(SEED), set()
        names = {name: raw_of(MATERIAL, name) for name in ("printed.result.json", "printed.stdout.txt", "printed.fst", "printed_fixed.result.json", "printed_fixed.stdout.txt", "adder.vcd")}
        pieces = [b"UVM_ERROR @ 5: reporter [A] b\n", b"--- UVM Report Summary ---\n", b"[A] 1\n", b"t.sv:1: error: x [tb @ 5ns]\n", b"t.sv:1: error: x\n", b"[", b"]", b"@", b":", b"(", b")", b"\n", b"\r", b"\0", b"\xff",
                  b"99999999999999999999999", b"0", b"-1", b"null", b'""', b"{", b"}", b"/", b"..", b"$dumpoff\n", b"#5\n", b" "]
        for turn in range(CHANGES // 10):
            stem, wave = rng.choice(("printed", "printed_fixed")), rng.choice(("printed.fst", "adder.vcd"))
            files = {"result.json": names[stem + ".result.json"], "log.txt": names[stem + ".stdout.txt"], "printed.fst": names[wave]}
            for name in rng.sample(list(files), rng.choice((1, 1, 2))):
                raw = bytearray(files[name])
                for _ in range(rng.choice((1, 1, 2, 5))):
                    at = rng.randrange(len(raw) + 1)
                    raw[at:at + rng.choice((0, 1, 2, 5, 40))] = rng.choice(pieces)
                files[name] = bytes(raw)
            if rng.random() < 0.7:  # the waveform is the one of the run
                files["result.json"] = re.sub(rb'"waveforms_sha256":\["[0-9a-f]{64}"', b'"waveforms_sha256":["' + digest(files["printed.fst"]).encode() + b'"', files["result.json"])
            for name, raw in files.items():
                self.put(name, raw)
            with self.subTest(turn):
                arguments = rng.choice((("result.json", "log.txt"), ("result.json", "log.txt"), ("result.json",), (None, "log.txt")))
                code, said, read = self.make(*arguments, keep=rng.choice(make.KEEP), one_file=rng.random() < 0.2)
                seen.add((code, *sorted({line.split()[0] for line in said})))
                self.assertFalse(any(line.startswith("error") or line.startswith("note") and line != "note span-unknown waves" for line in read), read[:5])
        self.assertGreater(len(seen), 5 if CHANGES >= 1000 else 0)


if __name__ == "__main__":
    unittest.main()
