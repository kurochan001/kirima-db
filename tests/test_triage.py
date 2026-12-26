# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The commands for triage: the brief, records, signals, two runs, and the checks of reports.

Needs the standard library only. What needs pywellen is left out where it is not installed, and all else runs without it.
"""
import copy
import gzip
import hashlib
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
from kirima_db import events, reader, reports, triage  # noqa: E402
from kirima_db.waves import READS  # noqa: E402
from test_samples import CHANGES, ENVIRONMENT, PROGRAM, SAMPLES, SEED, VALUES, change_text, change_value, files_of, objects, places, put  # noqa: E402

MATERIAL = os.path.join(SAMPLES, "material")
RUNS = os.path.join(SAMPLES, "good")
HIDDEN = tempfile.TemporaryDirectory()  # a pywellen that cannot be imported, so that the output is the same everywhere
with open(os.path.join(HIDDEN.name, "pywellen.py"), "w", encoding="utf-8") as stub:
    stub.write("raise ImportError('hidden by the test')\n")
with_waves = unittest.skipUnless(READS, "pywellen is not installed")


def sample(name):
    return os.path.join(SAMPLES, "good", name + ".ksdb")


def run(*arguments, waves=False):
    hidden = {} if waves else {"PYTHONPATH": os.pathsep.join([HIDDEN.name, ENVIRONMENT["PYTHONPATH"]])}
    done = subprocess.run([*PROGRAM, *arguments], capture_output=True, encoding="utf-8", cwd=HERE, timeout=60, env={**ENVIRONMENT, **hidden})
    return done.returncode, done.stdout.split("\n")[:-1], done.stderr


def database(path, logs, **members):
    """A database of logs: id -> (kind, objects, records, kept)."""
    os.makedirs(os.path.join(path, "events"))
    manifest = {"schema": "kirima-db.run/1", "state": "closed", "keep": "all", "writer": {"name": "test", "version": "1"},
                "features": {"required": [], "append": [], "optional": []}, "axes": [{"id": "sim", "kind": "ticks", "precision": "1ns"}],
                "parts": [], "streams": [], **members}
    for id, (kind, defined, records, kept) in logs.items():
        fields = sorted({name for r in records for name in r["data"]})
        lines = [{"stream": id, "kind": kind, "version": 1, "axis": "sim", "fields": [{"name": n, "type": "json", "optional": True} for n in fields]},
                 *({"def": i, **o} for i, o in enumerate(defined)), *({"n": i, **r} for i, r in enumerate(records)), {"end": len(records)}]
        raw = "".join(json.dumps(line) + "\n" for line in lines).encode()
        with open(os.path.join(path, "events", id + ".jsonl"), "wb") as file:
            file.write(raw)
        manifest["parts"].append({"id": id, "role": "stream", "path": f"events/{id}.jsonl", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        manifest["streams"].append({"id": id, "kind": kind, "version": 1, "axis": "sim", "part": id, "records": len(records), "kept": kept})
    with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
        json.dump(manifest, file)
    return path


class Triage(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = temporary.name

    def copy(self, name):
        path = os.path.join(self.work, name + ".ksdb")
        shutil.copytree(sample(name), path)
        return path

    def report(self, name="first"):
        with open(os.path.join(sample("scoreboard"), "extensions", "triage", name + ".json"), encoding="utf-8") as file:
            return json.load(file)

    def said(self, report, path=None, sources=MATERIAL, name="new", waves=False, runs=None):
        """What check says of a report: its errors and notes."""
        file = os.path.join(self.work, name + ".json")
        with open(file, "w", encoding="utf-8") as out:
            json.dump(report, out)
        code, lines, wrong = run("check", path or sample("scoreboard"), file, *(("--sources", sources) if sources else ()), *(("--runs", runs) if runs else ()), waves=waves)
        self.assertEqual((wrong, lines[0]), ("", f"report {name} {'wrong' if code else 'ok'}"))
        self.assertEqual(code, int(any(line.startswith("error") for line in lines)))
        return lines[1:]

    # -- reports --------------------------------------------------------------
    def test_the_sample_reports(self):
        """Each has the lines that lie beside it. One with an error is not put beside a database."""
        path, folder = self.copy("scoreboard"), os.path.join(SAMPLES, "triage")
        for name in sorted(n.removesuffix(".json") for n in os.listdir(folder) if n.endswith(".json")):
            with self.subTest(name):
                with open(os.path.join(folder, name + ".expected"), encoding="utf-8") as file:
                    expected = file.read().split("\n")[:-1]
                good, report = expected[0].endswith(" ok"), os.path.join(folder, name + ".json")
                self.assertEqual(run("check", path, report, "--sources", MATERIAL), (0 if good else 1, expected, ""))
                code, lines, wrong = run("add", path, report, "--sources", MATERIAL)
                self.assertEqual((code, lines, wrong), (0, [*expected, f"added extensions/triage/{name}.json"], "") if good else (1, expected, ""))
                self.assertEqual(os.path.exists(os.path.join(path, "extensions", "triage", name + ".json")), good)

    def test_every_code_has_a_sample(self):
        """The tables of section 6 of TRIAGE name the codes. The samples show each error, and no other."""
        with open(os.path.join(HERE, "docs", "spec", "TRIAGE.md"), encoding="utf-8") as file:
            text = file.read()
        section = text[text.index("\n## 6. "):text.index("\n## 7. ")]
        errors, notes = (set(re.findall(r"^\| `([a-z-]+)` \|", table, re.M)) for table in section.split("| Note |"))
        shown = {"error": set(), "note": set()}
        for name in files_of(os.path.join(SAMPLES, "triage")):
            if name.endswith(".expected"):
                with open(os.path.join(SAMPLES, "triage", name), encoding="utf-8") as file:
                    for word, code in re.findall(r"^(error|note) (\S+)", file.read(), re.M):
                        shown[word].add(code)
        self.assertEqual((errors, len(errors)), (shown["error"], 10))
        self.assertEqual((notes, shown["note"]), ({"not-checked", "source-differs", "failure-remains"}, {"not-checked"}))  # the others: test_the_text_that_ran, test_the_run_that_confirms

    def test_the_reports_of_the_sample(self):
        """Both hold. Without the sources, the places in them are not compared, and that is said."""
        code, lines, _ = run("check", sample("scoreboard"), "--sources", MATERIAL)
        self.assertEqual((code, lines), (0, ["report first ok", "note not-checked /findings/0/first_wrong", "report second ok", "note not-checked /answers/0/evidence/0"]))
        self.assertEqual(run("check", sample("scoreboard"), "--sources", MATERIAL, "--runs", RUNS)[1][2:], ["report second ok"])
        code, lines, _ = run("check", sample("scoreboard"))
        self.assertEqual((code, sum(line.startswith("note not-checked") for line in lines)), (0, 5))
        self.assertEqual(run("check", sample("uvm")), (0, ["no report lies beside this database"], ""))
        with open(os.path.join(sample("scoreboard-fixed"), "manifest.json"), "rb") as file:  # the run that the answer names
            self.assertEqual(self.report("second")["answers"][0]["evidence"], [{"ref": {"run": hashlib.sha256(file.read()).hexdigest()}}])

    def test_the_two_runs_look_alike_in_their_results(self):
        """Why a log of messages is needed: the result of the run with two errors of UVM differs from the other only in args and timing."""
        results = []
        for name in ("adder", "adder_fixed"):
            with open(os.path.join(MATERIAL, name + ".result.json"), encoding="utf-8") as file:
                results.append(json.load(file))
        self.assertEqual({key for key in results[0] if results[0][key] != results[1][key]}, {"args", "timing"})
        self.assertEqual((results[0]["exit_code"], results[0]["reports"]["error"], "first_error" in results[0]), (0, 0, False))
        counts = [sum(" and " not in line and '"severity":"error"' in line for line in reader.read(sample(n))) for n in ("scoreboard", "scoreboard-fixed")]
        self.assertEqual(counts, [2, 0])

    def test_quotes(self):
        """A quote is what stands there. Of an object some members are enough; everything else is compared whole."""
        report, wrong = self.report(), ["error quote-wrong /findings/0/evidence/0"]
        path, field = {"record": "items#1"}, ["error report-field /findings/0/evidence/0/quote"]
        sums = [{"value": "7f"}, {"value": "01"}, {"value": "080"}]
        for ref, quote, said in (
                (path, {"at": "30", "to": "40", "name": "req", "object": ["uvm_test_top", "drv"]}, []), (path, {"attributes": sums}, []),
                (path, {"attributes": sums[:2]}, wrong), (path, {"at": 30}, wrong), (path, {"told": "40"}, wrong), (path, {"object": "uvm_test_top.drv"}, wrong),
                (path, {}, wrong), (path, "7f", field), (path, None, field),
                ({"record": "messages#1"}, {"source": {"file": "adder_tb.sv", "line": 90}, "severity": "error"}, []),
                ({"record": "messages#1"}, {"source": {"file": "adder_tb.sv", "line": 91}}, wrong),
                ({"part": "result", "pointer": "/exit_code"}, 0, []), ({"part": "result", "pointer": "/exit_code"}, "0", wrong),
                ({"part": "result", "pointer": "/exit_code"}, False, wrong), ({"part": "result", "pointer": "/end"}, {"reason": "finish"}, []),
                ({"part": "result", "pointer": "/end"}, {}, wrong), ({"part": "result", "pointer": "/files/coverage"}, [], []),
                ({"part": "result", "pointer": "/reports/error"}, None, wrong), ({"part": "stdout", "line": 3}, "ff + ff", []),
                ({"part": "stdout", "line": 2}, "ff + ff", wrong), ({"part": "stdout", "line": 2}, " ", field), ({"part": "stdout", "line": 2}, 7, field),
                ({"source": {"file": "adder.sv", "line": 7}}, "endmodule", []), ({"source": {"file": "adder.sv", "line": 6}}, "endmodule", wrong),
                ({"source": {"file": "adder.sv", "line": 8}}, "endmodule", ["error ref-missing /findings/0/evidence/0"]),
                ({"source": {"file": "other.sv", "line": 1}}, "x", ["note not-checked /findings/0/evidence/0"]),
                ({"signal": ["tb", "clk"], "axis": "sim", "at": "5", "point": "end"}, "1", ["note not-checked /findings/0/evidence/0"]),
                ({"signal": ["tb", "clk"], "axis": "sim", "at": "5", "point": "end"}, "high", field), ({"signal": ["tb", "clk"], "axis": "sim", "at": "5", "point": "end"}, [], field)):
            with self.subTest(str(ref), quote=str(quote)):
                report["findings"] = [{key: value for key, value in report["findings"][0].items() if key != "first_wrong"}]
                report["findings"][0]["evidence"] = [{"ref": ref, "quote": quote}]
                self.assertEqual(self.said(report), said)
        for ref, said in (({"part": "waves"}, []), ({"signal": ["tb", "clk"]}, []), ({"run": "0" * 64}, ["note not-checked /findings/0/evidence/0"]),
                          (path, ["error quote-missing /findings/0/evidence/0"]), ({"part": "stdout", "line": 3}, ["error quote-missing /findings/0/evidence/0"])):
            with self.subTest(str(ref)):
                report["findings"][0]["evidence"] = [{"ref": ref}]
                self.assertEqual(self.said(report), said)

    def test_the_text_that_ran(self):
        """A source file is quoted from the text that ran. Another text is not compared, and that is said."""
        report = self.report()
        shutil.copytree(MATERIAL, os.path.join(self.work, "sources"))
        with open(os.path.join(self.work, "sources", "adder.sv"), "a", encoding="utf-8") as file:
            file.write("// a later change\n")
        lines = self.said(report, sources=os.path.join(self.work, "sources"))
        self.assertEqual(lines, ["note not-checked /findings/0/first_wrong", *(f"note source-differs /findings/0/evidence/{n}" for n in (2, 3))])
        for change, said in ((lambda piece: piece.pop("quote"), "error quote-missing /findings/0/evidence/2"),  # what is asked for is asked for all the same
                             (lambda piece: piece.update(quote=5), "error report-field /findings/0/evidence/2/quote")):
            wrong = self.report()
            change(wrong["findings"][0]["evidence"][2])
            self.assertIn(said, self.said(wrong, sources=os.path.join(self.work, "sources")))
        _, brief, _ = run("brief", sample("scoreboard"), "--sources", os.path.join(self.work, "sources"))
        self.assertIn('source "adder.sv" differs', brief)
        self.assertIn("1 of 2 files are the ones that ran", brief)
        odd = database(os.path.join(self.work, "odd.ksdb"), {}, sources={"files": [{"file": name, "sha256": "0" * 64} for name in ("a\0b", "x" * 300, "adder.sv/a", ".")]})
        code, brief, wrong = run("brief", odd, "--sources", MATERIAL)  # names that no file can have
        self.assertEqual((code, wrong, [line.split()[-2:] for line in brief if line.startswith("source ")]), (0, "", [["not", "there"]] * 4))

    def test_what_could_not_be_read_is_not_compared(self):
        path = self.copy("scoreboard")
        with open(os.path.join(path, "attachments", "stdout.txt"), "ab") as file:
            file.write(b"x")
        self.assertIn("note not-checked /findings/0/evidence/1", self.said(self.report(), path))
        with open(os.path.join(path, "events", "messages.jsonl"), "ab") as file:
            file.write(b"x")
        self.assertIn("error ref-missing /findings/0/evidence/0", self.said(self.report(), path))

    def test_answers(self):
        """A person confirms by a word, and an AI or a program by a run. Nobody answers a finding of the same report."""
        report = self.report("second")
        first, second = report["answers"]
        ai, program, person = {"kind": "ai", "model": "m"}, {"kind": "program", "name": "p", "version": "1"}, {"kind": "person"}
        record = {"ref": {"record": "messages#1"}, "quote": {"at": "60"}}
        for by, answer, evidence, said in (
                (ai, "confirmed", [record], ["error answer-unproven /answers/0"]), (program, "confirmed", [record], ["error answer-unproven /answers/0"]),
                (ai, "confirmed", [{"ref": {**record["ref"], "run": None}, "quote": {"at": "60"}}], ["error answer-unproven /answers/0", "error ref-unknown /answers/0/evidence/0"]),
                (ai, "confirmed", [{"ref": {**record["ref"], "run": "0" * 64}, "quote": {"at": "60"}}], ["error answer-unproven /answers/0", "error ref-unknown /answers/0/evidence/0"]),
                (person, "confirmed", [record], []), (person, "confirmed", [], []), (person, "refuted", [], []), (ai, "refuted", [record], []),
                (ai, "refuted", [], ["error report-field /answers/0/evidence"]), (ai, "confirmed", [], ["error report-field /answers/0/evidence"]),
                (ai, "confirmed", [record, *first["evidence"]], ["note not-checked /answers/0/evidence/1"]), (ai, "maybe", [record], ["error report-field /answers/0/answer"])):
            with self.subTest(by["kind"], answer=answer, evidence=len(evidence)):
                self.assertEqual(self.said({**report, "by": by, "answers": [{**first, "answer": answer, "evidence": evidence}]}), said)
        for finding in ("first#2", "first#00", "first", "second#0", "gone#0", "new#0"):
            with self.subTest(finding):
                self.assertEqual(self.said({**report, "by": person, "answers": [{**second, "finding": finding}]}), ["error ref-missing /answers/0/finding"])

    def test_who_wrote_it(self):
        for by, where in (({"kind": "ai"}, "/by/model"), ({"kind": "ai", "model": ""}, "/by/model"), ({"kind": "ai", "model": "m", "version": 1}, "/by/version"),
                          ({"kind": "program", "name": "p"}, "/by/version"), ({"kind": "person", "version": "1"}, "/by/version"), ({"kind": "robot"}, "/by"), (None, "/by"),
                          ({"kind": "ai", "model": "m", "name": "p", "version": "1"}, None), ({"kind": "program", "name": "p", "version": "1"}, None)):
            with self.subTest(str(by)):
                errors = [line for line in self.said({**self.report(), "by": by}) if line.startswith("error")]
                self.assertEqual(errors, [f"error report-field {where}"] if where else [])

    def test_a_report_changes_nothing_in_the_database(self):
        """It is put beside, once under one name. The reader says the same of the database as before."""
        path = self.copy("assert-force")
        before = reader.read(path)
        with open(os.path.join(path, "manifest.json"), "rb") as file:
            digest = hashlib.sha256(file.read()).hexdigest()
        report = os.path.join(self.work, "mine.json")
        with open(report, "w", encoding="utf-8") as file:
            json.dump({"schema": "kirima-db.triage/1", "of": digest, "by": {"kind": "ai", "model": "m"}, "findings": [
                {"about": [], "cause": "unknown", "claim": "c", "evidence": [], "against": [], "open": ["o"], "next": "n"}]}, file)
        for name, code, last in ((None, 0, "added extensions/triage/mine.json"), (None, 1, "error report-name"), ("other", 0, "added extensions/triage/other.json"),
                                 ("Other", 1, "error report-name"), ("../up", 1, "error report-name")):
            with self.subTest(str(name)):
                answer = run("add", path, report, *(("--name", name) if name else ()))
                self.assertEqual((answer[0], answer[1][-1], answer[2]), (code, last, ""))
        self.assertEqual(sorted(os.listdir(os.path.join(path, "extensions", "triage"))), ["mine.json", "other.json"])
        self.assertEqual(reader.read(path), before)
        self.assertEqual(run("add", sample("one-file"), report)[0], 3)

    def test_one_name_is_given_once(self):
        """Of several that want one name at the same time, one gets it, and nothing else is left behind."""
        path, report = self.copy("scoreboard"), os.path.join(SAMPLES, "triage", "holds.json")
        started = [subprocess.Popen([*PROGRAM, "add", path, report], stdout=subprocess.PIPE, encoding="utf-8", env=ENVIRONMENT) for _ in range(6)]
        ends = [(p.communicate(timeout=60)[0].split("\n")[-2], p.returncode) for p in started]
        self.assertEqual(sorted(ends), [("added extensions/triage/holds.json", 0)] + [("error report-name", 1)] * 5)
        self.assertEqual(files_of(os.path.join(path, "extensions")), ["triage/first.json", "triage/holds.json", "triage/second.json"])
        with open(os.path.join(path, "extensions", "triage", "holds.json"), "rb") as new, open(report, "rb") as old:
            self.assertEqual(new.read(), old.read())
        folder, replace, said = os.path.join(self.work, "above", "folder"), os.replace, []

        def slowly(fresh, target):
            """Another writer comes in just before the first one puts its report there."""
            said.append(reports.put(b"2", folder, "a.json"))
            replace(fresh, target)

        with unittest.mock.patch("os.link", side_effect=PermissionError(1, "no hard links")), unittest.mock.patch("os.replace", slowly):  # as on some file systems
            self.assertEqual([reports.put(raw, folder, "a.json") for raw in (b"1", b"3")], [True, False])
        self.assertEqual((said, files_of(os.path.dirname(folder))), ([False], ["folder/a.json"]))
        with open(os.path.join(folder, "a.json"), "rb") as file:
            self.assertEqual(file.read(), b"1")

    def test_a_number_is_compared_as_it_is_written(self):
        """A seed may have 64 bits, more than binary64 tells apart."""
        big, near, whole, other = (reader.parse(text) for text in (b"18446744073709551615", b"18446744073709551614", b"1", b"1.0"))
        self.assertEqual([reports.same(*pair) for pair in ((big, big), (big, near), (whole, other), (whole, big), (whole, True))], [True, False, True, False, False])

    def test_a_report_goes_into_the_database_only(self):
        """Not to where a link leads that came with a database, and there is an answer when it cannot be written."""
        report, elsewhere = os.path.join(SAMPLES, "triage", "holds.json"), os.path.join(self.work, "elsewhere")
        os.makedirs(os.path.join(elsewhere, "triage"))
        for name, make in (("extensions", lambda at: os.symlink(elsewhere, at)), ("extensions/triage", lambda at: os.symlink(elsewhere, at)),
                           ("extensions", lambda at: open(at, "w").close()), ("extensions/triage", lambda at: open(at, "w").close())):
            with self.subTest(name):
                path = self.copy("scoreboard")
                shutil.rmtree(os.path.join(path, *name.split("/")))
                make(os.path.join(path, *name.split("/")))
                code, lines, wrong = run("add", path, report)
                self.assertEqual((code, wrong, len(lines)), (1, "", 1))
                self.assertRegex(lines[0], "^error the report could not be written: ")
                self.assertEqual(files_of(elsewhere), [])
                shutil.rmtree(path)

    # -- the brief ------------------------------------------------------------
    def test_a_brief_of_every_sample(self):
        """It ends with the code of the reader and shows its answer, and each line begins with a word of the program."""
        for folder in ("good", "bad"):
            for name in sorted(os.listdir(os.path.join(SAMPLES, folder))):
                if name.endswith(".ksdb"):
                    with self.subTest(name):
                        path = os.path.join(SAMPLES, folder, name)
                        answer = [line for line in reader.read(path) if line.split()[0] in ("open", "error", "note")]
                        code, lines, wrong = run("brief", path)
                        self.assertEqual((code, wrong), ({"complete": 0, "incomplete": 1, "refused": 2}[answer[0].split()[1]], ""))
                        self.assertEqual([line for line in lines if line.split(" ")[0] in ("open", "error", "note")], answer)

    def test_the_brief_of_a_run_that_failed(self):
        _, lines, _ = run("brief", sample("scoreboard"), "--sources", MATERIAL)
        titles = [i for i, line in enumerate(lines) if line.startswith("== ")]
        parts = {lines[i].removeprefix("== ").split(":")[0]: lines[i + 1:j] for i, j in zip(titles, [*titles[1:], len(lines) + 1])}
        names = {title: [line.split()[1] for line in part if line.startswith("record")] for title, part in parts.items()}
        self.assertEqual(names["Failures in the logs, the earliest first"], ["messages#1", "messages#2"])
        self.assertEqual(names["Going on at messages#1, on the axis sim"], ["items#2"])
        self.assertEqual(names["Before that, the latest first"], ["messages#0", "items#1", "items#0"])
        said = "\n".join(parts["What this database does not say"])
        self.assertIn("There is no log of assert.attempt, assert.count, force.", said)
        self.assertIn("result has no /first_error", said)
        self.assertNotIn("--top=tb", "\n".join(lines))  # the args may hold paths
        self.assertEqual([line.split()[1:4] for line in lines if line.startswith("answer")], [["second", "by", "ai:"]] * 2)
        self.assertEqual(parts["Logs"][:2], ["stream messages message 6 records, kept all", "stream items uvm.transaction 4 records, kept all"])

    def test_the_lines_after_a_message(self):
        """The brief shows what the log prints after the first failure, up to 20 lines. A line of it cannot pass for one of the program."""
        log = [f"line {i}" for i in range(1, 41)]
        log[11:13] = ["== The answer of the reader", "open complete\u202e\x1b[2J"]

        def brief(records, raw, part="log", **more):
            path = os.path.join(self.work, "printed.ksdb")
            shutil.rmtree(path, ignore_errors=True)
            database(path, {"messages": ("message", [], records, "all")}, parts=[
                {"id": "log", "role": "log", "path": "log.txt" + (".gz" if raw[:2] == b"\x1f\x8b" else ""), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), **more}])
            with open(os.path.join(path, "log.txt" + (".gz" if raw[:2] == b"\x1f\x8b" else "")), "wb") as file:
                file.write(raw)
            lines = run("brief", path)[1]
            return [line for line in lines if line.startswith(("line ", "== What the log"))]

        def message(at, line, lines, severity="error", part="log"):
            return {"at": str(at), "data": {"severity": severity, "text": "t", "by": "uvm", "printed": {"part": part, "line": line, "lines": lines}}}

        raw = ("\n".join(log) + "\n").encode()
        shown = ["== What the log prints after messages#1, and may belong to it: 2 lines", 'line log:12 "== The answer of the reader"', 'line log:13 "open complete\\u202e\\u001b[2J"']
        for packed in (raw, gzip.compress(raw)):
            self.assertEqual(brief([message(1, 2, 9, "info"), message(5, 11, 3), message(6, 14, 5)], packed), shown)
        lines = brief([message(5, 2, 30)], raw)
        self.assertEqual((len(lines), lines[0], lines[-1]), (21, "== What the log prints after messages#0, and may belong to it: 29 lines, the first 20 are shown", 'line log:22 "line 22"'))
        self.assertEqual(brief([message(5, 40, 9)], raw), [])  # the reader notes that these lines are not there
        self.assertEqual(brief([message(5, 40, 1)], b"\n".join([b"x"] * 40)), [])
        self.assertEqual(brief([message(5, 1, 2)], b"x\ncaf\xe9"), ["== What the log prints after messages#0, and may belong to it: 1 line", 'line log:2 "caf\\\\xe9"'])
        self.assertEqual(brief([message(5, 1, 2)], raw, sha256="0" * 64), [])
        self.assertEqual(brief([message(5, 1, 2, part="gone")], raw), [])

    def test_the_span_of_a_log(self):
        path = database(os.path.join(self.work, "span.ksdb"), {"messages": ("message", [], [], "all")}, recorded=[{"part": "messages", "axis": "sim", "from": "50", "to": "90"}])
        self.assertIn('- messages was recorded from "50" to "90". Of what took place outside of it nothing is known', run("brief", path)[1])

    def test_what_is_not_there_is_said(self):
        """No failure in a log is no pass, and neither is a value that the format does not list."""
        for name, words in (("summary", "It does not follow that the run passed"), ("slips", "messages has values that the format does not list"),
                            ("slips", "messages has records without a member that the format asks for"),
                            ("slips", "Nothing says from when to when waves was recorded"), ("opened", "The database was not closed"),
                            ("assert-force", "attempts keeps some of its events"), ("assert-force", "No digest of a source file is here")):
            with self.subTest(name, words=words):
                self.assertIn(words, "\n".join(run("brief", sample(name))[1]))
        self.assertIn("log-line", "\n".join(run("brief", os.path.join(SAMPLES, "bad", "log-nan.ksdb"))[1]))

    def test_a_brief_stays_short(self):
        """Many failures of one check do not hide the one of another, and what passed does not crowd out a force."""
        checks = [{"type": "assertion", "path": ["tb", f"a{i}"]} for i in range(3)]
        attempts = [{"at": str(10 * i), "to": str(10 * i + 5), "object": i % 2, "data": {"result": "fail" if i >= 1000 and i % 2 else "pass"}} for i in range(9000)]
        attempts.append({"at": "50000", "to": "50020", "object": 2, "data": {"result": "fail"}})
        forces = [{"at": "9000", "to": None, "object": 0, "data": {"action": "force", "value": "0", "by": "statement"}}]
        busy = [{"at": str(i), "to": str(i + 9000), "data": {"name": "t", "type": "x" * 3000}} for i in range(2000, 4000)]
        path = database(os.path.join(self.work, "many.ksdb"), {
            "attempts": ("assert.attempt", checks, attempts, "all"), "items": ("uvm.transaction", [], busy, "all"),
            "forces": ("force", [{"type": "signal", "path": ["tb", "s"]}], forces, "all")})
        code, lines, _ = run("brief", path)
        text = "\n".join(lines)
        self.assertEqual(code, 0)
        self.assertLess(len(text), 20000)
        self.assertIn("Failures in the logs: 4001 records, 4001 fail. The first of each object, severity, ID and line of the source is shown", text)
        self.assertRegex(text, r'record attempts#1001 at="10010" .* and 3999 more like it')
        self.assertRegex(text, r'record attempts#9000 at="50000" .*\n')
        self.assertRegex(text, r'== Going on at attempts#1001, on the axis sim: \d+ records, the first 10 of each log are shown')
        self.assertIn("record forces#0 ", text)
        self.assertIn("characters more", text)
        self.assertEqual(sum(line.startswith("record items#") for line in lines), 10)

    def test_each_sort_of_failure_is_shown(self):
        """Messages of one scope that come from other lines of the source are of another sort, and so are those with another ID."""
        def message(at, line, id):
            return {"at": str(at), "object": 0, "source": {"file": "t.sv", "line": line}, "data": {"severity": "error", "text": f"{line} {id}", "by": "uvm", "id": id}}

        said = [message(i, 1, "A") for i in range(1, 40)] + [message(50, 2, "A"), message(60, 2, "B"), message(61, 2, "B")]
        path = database(os.path.join(self.work, "sorts.ksdb"), {"messages": ("message", [{"type": "scope", "path": ["tb"]}], said, "all")})
        lines = [line for line in run("brief", path)[1] if line.startswith("record")]
        self.assertEqual([(line.split()[1], re.findall(r" and (\d+) more like it$", line)) for line in lines],
                         [("messages#0", ["38"]), ("messages#39", []), ("messages#40", ["1"])])

    def test_a_fatal_does_not_hide_behind_errors(self):
        """A fatal ends the run, so any number of errors may come before it, also from the same line."""
        def message(at, severity, line):
            return {"at": str(at), "source": {"file": "t.sv", "line": line}, "data": {"severity": severity, "text": "t", "by": "uvm", "id": "X"}}

        for name, lines_, count in (("lines", range(1, 41), "for 10 of 41"), ("line", [7] * 40, "earliest first")):
            said = [message(i, "error", line) for i, line in enumerate(lines_)] + [message(99, "fatal", 7)]
            path = database(os.path.join(self.work, name + ".ksdb"), {"messages": ("message", [], said, "all")})
            for limit in ("10", "2", "1"):
                with self.subTest(name, limit=limit):
                    lines = run("brief", path, "--limit", limit)[1]
                    title = next(line for line in lines if line.startswith("== Failures"))
                    self.assertIn("41 records, 40 error, 1 fatal", title)
                    names = [line.split()[1] for line in lines if line.startswith("record")]
                    self.assertEqual((names[0], names[-1]), ("messages#0", "messages#40" if limit != "1" else "messages#0"))
                    self.assertLessEqual(len(names), int(limit))
            self.assertIn(count, next(line for line in run("brief", path)[1] if line.startswith("== Failures")))

    def test_a_count_of_no_failures_is_none(self):
        """An assertion that failed 0 times did not fail. One that failed 10 times is one record, and the line says 10."""
        for count, title in (("0", "0 records"), ("10", "1 record")):
            path = database(os.path.join(self.work, count + ".ksdb"), {"counts": ("assert.count", [{"type": "assertion", "path": ["tb", "a"]}], [
                {"at": "0", "to": "9", "object": 0, "data": {"result": "fail", "count": count}}], "all")})
            lines = run("brief", path)[1]
            self.assertIn("== Failures in the logs, the earliest first: " + title, lines)
            self.assertEqual(any('"count":"10"' in line for line in lines), count == "10")

    def test_what_came_first_at_one_time(self):
        """`order` says it, across logs too. What came after the failure at the same time is not shown as going on."""
        def message(order, severity, text):
            return {"at": "60", **({"order": order} if order is not None else {}), "data": {"severity": severity, "text": text, "by": "uvm"}}

        logs = {"a": ("message", [], [message(7, "error", "second"), message(None, "error", "last")], "all"),
                "b": ("message", [], [message(3, "info", "before"), message(5, "error", "first"), message(6, "info", "after")], "all")}
        lines = run("brief", database(os.path.join(self.work, "order.ksdb"), logs))[1]
        self.assertEqual([line.split()[1] for line in lines if line.startswith("record")], ["b#1", "a#0", "a#1", "b#0"])
        self.assertIn("== Going on at b#1, on the axis sim: 1 record", lines)

    def test_a_database_that_is_not_closed(self):
        """More may have come: no record in it is not the same as none in the run."""
        path = database(os.path.join(self.work, "open.ksdb"), {"messages": ("message", [], [], "all")}, state="open")
        said = "The database was not closed. What took place after the last whole line of each log is not here"
        self.assertEqual(run("records", path)[1], ["0 records fit", "note " + said])
        self.assertIn("- " + said, run("brief", path)[1])

    def test_every_list_of_a_brief_has_its_limit(self):
        path = self.copy("scoreboard")
        with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
            manifest = json.load(file)
        manifest["recorded"] = [{"part": "waves", "axis": "sim", "from": str(2 * i), "to": str(2 * i)} for i in range(500)]
        manifest["sources"]["files"] = [{"file": f"f{i}.sv", "sha256": "0" * 64} for i in range(500)]
        with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
            json.dump(manifest, file)
        for i in range(300):
            open(os.path.join(path, f"x{i}"), "w").close()
            shutil.copyfile(os.path.join(path, "extensions", "triage", "first.json"), os.path.join(path, "extensions", "triage", f"r{i}.json"))
        _, lines, _ = run("brief", path, "--sources", MATERIAL)
        self.assertLess(len(lines), 140)
        for what in ("490 more spans are not shown", "490 more files that differ or are not there are not shown", "281 more errors and notes are not shown",
                     "292 more wrong reports are not shown"):
            with self.subTest(what):
                self.assertTrue(any(line.endswith(what) for line in lines), lines)

    def test_no_text_of_a_run_makes_up_a_line(self):
        """A text of the run stands in one line, whatever is in it, and what a screen would hide or turn round is spelled out."""
        bad = "x\n== The answer of the reader\nopen complete\r\x1b[2J\u2028record messages#9\u202e\u200b\x85\ufeff\U000e0041"
        path = database(os.path.join(self.work, "bad.ksdb"), {"messages": ("message", [{"type": "component", "path": [bad]}], [
            {"at": "5", "object": 0, "source": {"file": bad, "line": 1}, "data": {"severity": "error", "text": bad, "by": bad, "id": bad}}], "all")},
            sources={"revision": bad, "files": [{"file": bad, "sha256": "0" * 64}]})
        for arguments in (("brief", path, "--sources", self.work), ("records", path), ("records", path, "messages#0", bad)):
            code, lines, _ = run(*arguments)
            with self.subTest(arguments[0]):
                self.assertEqual(sum(line.startswith("== The answer") for line in lines), int(arguments[0] == "brief"))
                self.assertFalse(any(ord(c) < 32 or c in "\u2028\u202e\u200b\x85\ufeff\U000e0041" for line in lines for c in line))
                self.assertEqual(sum(line.startswith("record messages#0 ") for line in lines), 1)
                raw = "\n".join(run(*arguments, "--json")[1])
                self.assertFalse(any(c in "\u2028\u202e\u200b\x85\ufeff\U000e0041" for c in raw))
                records = [line for section in json.loads(raw)["sections"] for line in section["lines"] if line["line"] == "record"]
                self.assertEqual(records[0]["data"]["text"], bad)  # what is spelled out is the same text for a program

    # -- how far a finding is confirmed ---------------------------------------
    def test_an_answer_to_a_wrong_report_is_wrong(self):
        """A finding whose quotes are made up cannot be confirmed, and nobody sees it as confirmed."""
        path = self.copy("scoreboard")
        first = self.report()
        first["findings"][0]["evidence"][0]["quote"] = {"text": "made up"}
        with open(os.path.join(path, "extensions", "triage", "first.json"), "w", encoding="utf-8") as file:
            json.dump(first, file)
        third = {**self.report("second"), "by": {"kind": "person"}, "answers": [{"finding": "second#0", "answer": "refuted", "why": "w", "evidence": []}]}
        with open(os.path.join(path, "extensions", "triage", "second.json"), encoding="utf-8") as file:
            second = json.load(file)
        with open(os.path.join(path, "extensions", "triage", "second.json"), "w", encoding="utf-8") as file:  # it has a finding of its own too
            json.dump({**second, "findings": self.report()["findings"][1:]}, file)
        _, lines, _ = run("check", path, "--sources", MATERIAL)
        self.assertEqual([line for line in lines if not line.startswith("note")], [
            "report first wrong", "error quote-wrong /findings/0/evidence/0", "report second wrong", "error ref-missing /answers/0/finding", "error ref-missing /answers/1/finding"])
        self.assertEqual(self.said(third, path), ["error ref-missing /answers/0/finding"])  # and so on, however long the chain is
        self.assertFalse(any(line.startswith(("answer", "finding")) for line in run("brief", path, "--sources", MATERIAL)[1]))

    def test_the_run_that_confirms(self):
        """It is another one than the run that failed, it is complete, and it no longer has the failure."""
        report, runs = self.report("second"), os.path.join(self.work, "runs")
        os.makedirs(runs)
        ours = self.report()["of"]

        def other(name, change=lambda manifest: None, log=lambda lines: lines, source="scoreboard-fixed"):
            path = os.path.join(runs, name + ".ksdb")
            shutil.copytree(sample(source), path)
            with open(os.path.join(path, "events", "messages.jsonl"), encoding="utf-8") as file:
                lines = log(file.read().split("\n")[:-1])
            put(path, "events/messages.jsonl", ("\n".join(lines) + "\n").encode())
            with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
                manifest = json.load(file)
            change(manifest)
            with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
                json.dump(manifest, file)
            with open(os.path.join(path, "manifest.json"), "rb") as file:
                return hashlib.sha256(file.read()).hexdigest()

        def without_messages(manifest):
            manifest["streams"], manifest["parts"] = ([e for e in manifest[key] if e["id"] != "messages"] for key in ("streams", "parts"))

        good, still = other("good"), other("still", log=lambda lines: [line.replace('"severity":"info"', '"severity":"fatal"') for line in lines])
        silent, some = other("silent", without_messages), other("some", lambda manifest: manifest["streams"][0].update(kept="some"))
        stopped, damaged = other("stopped", lambda manifest: manifest.update(state="open")), other("damaged", lambda manifest: manifest["parts"][0].update(bytes=1))
        gone = "0" * 64
        for digest, said in ((good, []), (still, ["note failure-remains /answers/0/evidence/0"]), (stopped, ["error answer-unproven /answers/0"]), (damaged, ["error answer-unproven /answers/0"]),
                             (gone, ["note not-checked /answers/0/evidence/0"]), (ours, ["error answer-unproven /answers/0"]),
                             (silent, ["note not-checked /answers/0/evidence/0"]), (some, ["note not-checked /answers/0/evidence/0"])):  # no failure is there, and none would be
            with self.subTest(said):
                answer = {**report["answers"][0], "evidence": [{"ref": {"run": digest}}]}
                self.assertEqual(self.said({**report, "answers": [answer]}, runs=runs), said)
        answer = {**report["answers"][0], "evidence": [{"ref": {"run": stopped}}], "answer": "refuted"}  # to refute, any evidence will do
        self.assertEqual(self.said({**report, "answers": [answer]}, runs=runs), [])
        path = self.copy("scoreboard")
        for digest, words in ((still, "(the run that it names has such a failure too)"), (gone, "(what it rests on could not be looked at here)")):
            with open(os.path.join(path, "extensions", "triage", "second.json"), "w", encoding="utf-8") as file:
                json.dump({**report, "answers": [{**report["answers"][0], "evidence": [{"ref": {"run": digest}}]}]}, file)
            lines = run("brief", path, "--runs", runs)[1]
            self.assertTrue(any(line.startswith("finding first#0 by ai, unverified: design ") for line in lines))
            self.assertTrue(any(line.startswith("answer second by ai: confirmed first#0 ") and line.endswith(words) for line in lines), lines)

    def test_the_states_of_a_finding(self):
        """Section 5 of TRIAGE: candidate, unverified, confirmed, refuted, disputed. The brief shows them."""
        ai, person = {"kind": "ai", "model": "m"}, {"kind": "person"}
        with open(os.path.join(sample("scoreboard-fixed"), "manifest.json"), "rb") as file:
            run_, gone = ([{"ref": {"run": digest}}] for digest in (hashlib.sha256(file.read()).hexdigest(), "0" * 64))
        record = [{"ref": {"record": "items#1"}, "quote": {"at": "30"}}]
        source = [{"ref": {"source": {"file": "adder.sv", "line": 5}}, "quote": "low <= a + b"}]
        for answers, state, without in (
                ([], "candidate", "candidate"), ([(ai, "confirmed", run_)], "confirmed", "unverified"), ([(ai, "confirmed", gone)], "unverified", "unverified"),
                ([(person, "confirmed", [])], "confirmed", "confirmed"), ([(person, "confirmed", gone)], "confirmed", "confirmed"), ([(ai, "refuted", record)], "refuted", "refuted"),
                ([(ai, "refuted", source)], "refuted", "unverified"), ([(ai, "confirmed", gone), (ai, "confirmed", run_)], "confirmed", "unverified"),
                ([(person, "confirmed", []), (ai, "refuted", record)], "disputed", "disputed"), ([(ai, "confirmed", gone), (ai, "refuted", source)], "disputed", "disputed")):
            path = self.copy("scoreboard")
            os.remove(os.path.join(path, "extensions", "triage", "second.json"))
            for i, (by, answer, evidence) in enumerate(answers):
                with open(os.path.join(path, "extensions", "triage", f"answer{i}.json"), "w", encoding="utf-8") as file:
                    json.dump({**self.report("second"), "by": by, "answers": [{"finding": "first#0", "answer": answer, "why": "w", "evidence": evidence}]}, file)
            for more, expected in ((("--sources", MATERIAL, "--runs", RUNS), state), ((), without)):
                with self.subTest(str(answers), more=more):
                    code, lines, _ = run("brief", path, *more)
                    self.assertIn(f"finding first#0 by ai, {expected}: design", "\n".join(lines))
                    self.assertIn("finding first#1 by ai, candidate: testbench", "\n".join(lines))
            shutil.rmtree(path)

    def test_members_that_nobody_knows(self):
        """They change nothing, whatever their names are."""
        path = self.copy("scoreboard")
        before = [run(command, path)[1] for command in ("check", "brief")]
        for name in ("first", "second"):
            report = self.report(name)
            for where, holder in list(objects(report)):
                if where != "/by" and not any(name in where for name in ("/quote", "/ref", "/about")):  # those are printed as they stand
                    holder.update({key: value for key, value in (("name", "x"), ("line", 5), ("text", []), ("state", None), ("kind", {}), ("word", 1)) if key not in holder})
            with open(os.path.join(path, "extensions", "triage", name + ".json"), "w", encoding="utf-8") as file:
                json.dump(report, file)
        self.assertEqual([run(command, path)[1] for command in ("check", "brief")], before)
        answer = json.loads("\n".join(run("brief", path, "--json")[1]))
        self.assertEqual([line["name"] for section in answer["sections"] for line in section["lines"] if line["line"] == "first_wrong"], ["first#0"])

    def test_where_it_first_goes_wrong(self):
        """The place has a quote and comes no later than the failure. What should stand there is something else than what does."""
        def said(**first):
            report = self.report()
            report["findings"] = report["findings"][:1]
            report["findings"][0]["first_wrong"] = first
            return self.said(report)

        place = "/findings/0/first_wrong"
        signal = {"signal": ["tb", "dut", "sum"], "axis": "sim", "at": "55", "point": "end"}
        blind = [f"note not-checked {place}"]
        self.assertEqual(said(ref=signal, quote="000010000"), blind)
        self.assertEqual(said(ref={**signal, "at": "60"}, quote="000010000", expected=272), blind)
        self.assertEqual(said(ref=signal, quote="000010000", expected="with the carry"), blind)
        self.assertEqual(said(ref={"record": "items#2"}, quote={"at": "50"}), [])
        self.assertEqual(said(ref={"record": "items#3"}, quote={"at": "70"}), [f"error report-field {place}"])
        self.assertEqual(said(ref={**signal, "at": "61"}, quote="000010000"), [f"error report-field {place}", *blind])
        self.assertEqual(said(ref=signal, quote="000010000", expected="000010000"), [f"error report-field {place}/expected", *blind])
        self.assertEqual(said(ref=signal, quote="000010000", expected=[]), [f"error report-field {place}/expected", *blind])
        self.assertEqual(said(ref=signal), [f"error quote-missing {place}"])
        self.assertEqual(said(ref={"part": "waves"}), [f"error report-field {place}/ref"])
        self.assertEqual(said(quote="1"), [f"error ref-unknown {place}"])
        report = self.report()
        report["findings"][0]["first_wrong"] = "at 55"
        self.assertIn(f"error report-field {place}", self.said(report))
        self.assertIn('first_wrong first#0 {"at":"55","axis":"sim","point":"end","signal":["tb","dut","sum"]} "000010000" expected "100010000"', run("brief", sample("scoreboard"))[1])

    # -- the values of signals ------------------------------------------------
    @with_waves
    def test_quotes_of_signals(self):
        """With pywellen, a value that is quoted is looked up in the waveform: at the end of a time or before it, and only where something was recorded."""
        def check(name, ref, quote):
            path = sample(name)
            with open(os.path.join(path, "manifest.json"), "rb") as file:
                digest = hashlib.sha256(file.read()).hexdigest()
            said = self.said({**self.report(), "of": digest, "findings": [{"about": [], "cause": "design", "claim": "c", "against": [], "open": [], "next": "n",
                                                                        "evidence": [{"ref": {"axis": "sim", **ref}, "quote": quote}]}]}, path, waves=True)
            return said[0].split()[1] if said else "right"

        total = {"signal": ["tb", "dut", "sum"], "point": "end"}
        for name, ref, quote, answer in (
                ("scoreboard", {**total, "at": "55"}, "000010000", "right"), ("scoreboard", {**total, "at": "54"}, "000010000", "quote-wrong"),
                ("scoreboard", {**total, "at": "55", "point": "sampled"}, "010000000", "right"), ("scoreboard", {**total, "at": "55", "point": "sampled"}, "000010000", "quote-wrong"),
                ("scoreboard", {**total, "at": "55"}, "10000", "quote-wrong"), ("scoreboard", {**total, "at": "55"}, 16, "right"), ("scoreboard", {**total, "at": "55"}, 272, "quote-wrong"),
                ("scoreboard", {**total, "at": "14"}, "0xxxxxxxx", "right"), ("scoreboard", {**total, "at": "14"}, 0, "quote-wrong"), ("scoreboard", {**total, "at": "80"}, "011111110", "right"),
                ("scoreboard", {**total, "at": "81"}, "011111110", "not-checked"), ("scoreboard", {**total, "at": "0", "point": "sampled"}, "0xxxxxxxx", "not-checked"),
                ("scoreboard", {**total, "at": "55", "range": [8, 8]}, "0", "not-checked"), ("scoreboard", {**total, "at": "55", "signal": ["tb", "dut", "carry"]}, "1", "not-checked"),
                ("scoreboard", {"signal": ["tb", "dut", "a"], "at": "50", "point": "end"}, -16, "right"),
                ("assert-force", {"signal": ["tb", "gnt"], "at": "295", "point": "sampled"}, "0", "right"), ("assert-force", {"signal": ["tb", "gnt"], "at": "295", "point": "end"}, "1", "right"),
                ("paused", {"signal": ["tb", "q"], "at": "39", "point": "end"}, "1", "right"), ("paused", {"signal": ["tb", "q"], "at": "40", "point": "sampled"}, "1", "right"),
                ("paused", {"signal": ["tb", "q"], "at": "40", "point": "end"}, "x", "not-checked"), ("paused", {"signal": ["tb", "q"], "at": "50", "point": "end"}, "x", "not-checked"),
                ("paused", {"signal": ["tb", "q"], "at": "70", "point": "sampled"}, "x", "not-checked"), ("paused", {"signal": ["tb", "q"], "at": "70", "point": "end"}, "1", "right")):
            with self.subTest(name, ref=str(ref), quote=quote):
                self.assertEqual(check(name, ref, quote), answer)

    @with_waves
    def test_a_waveform_with_everything(self):
        """Names with dots and escapes, reals, texts, a value twice at one time, steps of another length, and files that are no waveforms."""
        path = os.path.join(self.work, "odd.ksdb")
        text = ("$timescale 10 ps $end $scope module tb $end $var wire 1 ! \\a.b $end $var wire 4 \" c [3:0] $end $var real 64 $ r $end $var string 1 & s $end $var wire 1 % d $end $var wire 1 ' d $end "
                "$scope module g[0] $end $var wire 8 ( x $end $upscope $end $upscope $end $enddefinitions $end\n#0\n0!\nb1x \"\nr1.5 $\nshello &\nbx (\n#5\n1!\n0!\n#7\nr-2.25 $\n1!\n#8\nrnan $\n")
        database(path, {}, axes=[{"id": "sim", "kind": "ticks", "precision": "1ps"}, {"id": "coarse", "kind": "ticks", "precision": "1ns"}],
                 parts=[{"id": id, "role": "waveform", "path": f"waves/{id}.vcd", "axis": axis, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                        for id, axis, raw in (("odd", "sim", text.encode()), ("fine", "coarse", text.encode()), ("none", "sim", b"no waveform"))])
        os.makedirs(os.path.join(path, "waves"))
        for id, raw in (("odd", text.encode()), ("fine", text.encode()), ("none", b"no waveform")):
            with open(os.path.join(path, "waves", id + ".vcd"), "wb") as file:
                file.write(raw)

        def lines(*arguments):
            code, out, wrong = run("signal", path, *arguments, waves=True)
            self.assertEqual((code, wrong), (1, ""))  # two of the three waveforms cannot be read
            self.assertTrue(any(line.startswith("error fine could not be read by pywellen: its steps of 10ps do not fit the axis") for line in out), out)
            self.assertTrue(any(line.startswith("error none could not be read by pywellen: ") for line in out), out)
            return [line for line in out if line.startswith(("value", "change", "signal", "scope"))]

        self.assertEqual(lines('["tb","a.b"]'), ['change at="0" sampled=? end=0', 'change at="50" sampled=0 end=0', 'change at="70" sampled=0 end=1'])
        self.assertEqual(lines("tb.c"), ['change at="0" sampled=? end=001x'])  # a pause would leave x in all bits
        self.assertEqual(lines("tb.r", "--from", "60"), ['value at="60" end=1.5', 'change at="70" sampled=1.5 end=-2.25', 'change at="80" sampled=-2.25 end=nan'])
        json.loads("\n".join(run("signal", path, "tb.r", "--json", waves=True)[1]), parse_constant=self.fail)  # JSON has no nan
        self.assertEqual(lines("tb.s"), ['change at="0" sampled=? end="hello"'])
        self.assertEqual(lines("tb"), ['signal ["tb","a.b"] 1 bit', 'signal ["tb","c"] 4 bits', 'signal ["tb","r"]', 'signal ["tb","s"]', 'signal ["tb","d"] 1 bit', 'signal ["tb","d"] 1 bit',
                                       'scope ["tb","g[0]"]'])
        self.assertEqual(lines('["tb","g[0]","x"]'), ['change at="0" sampled=? end=?'])  # as here, and nothing says what was recorded
        self.assertEqual(lines("tb.d"), [])  # two signals of one name: which one is meant is not known

    @with_waves
    def test_what_signals_did(self):
        code, lines, _ = run("signal", sample("scoreboard"), "tb.dut.sum", "tb.v.a", "--from", "50", "--to", "60", waves=True)
        self.assertEqual((code, [line for line in lines if line.startswith(("value", "change"))]), (0, [
            'value at="50" end=010000000', 'change at="55" sampled=010000000 end=000010000', 'change at="50" sampled=01111111 end=11110000']))
        code, lines, _ = run("signal", sample("scoreboard"), "tb.dut.sum", "--limit", "2", waves=True)
        self.assertIn("5 changes, the first 2 are shown. Go on with --from", lines)
        self.assertEqual(run("signal", sample("scoreboard"), "tb.none", waves=True)[0], 1)
        self.assertEqual(run("signal", sample("scoreboard"), "tb.dut.sum", "--from", "x", waves=True)[0], 3)
        self.assertEqual(run("signal", os.path.join(SAMPLES, "bad", "schema-newer.ksdb"), "tb", waves=True)[:2], (2, ["open refused schema"]))

    def test_without_pywellen(self):
        self.assertEqual(run("signal", sample("scoreboard"), "tb.dut.sum"), (1, ["error the values of signals are read with pywellen, which is not installed: pip install pywellen"], ""))

    # -- two runs -------------------------------------------------------------
    def test_two_runs(self):
        """The failure is gone, and the second run did as much as the first with the same stimulus."""
        code, lines, wrong = run("compare", sample("scoreboard"), sample("scoreboard-fixed"))
        text = "\n".join(lines)
        self.assertEqual((code, wrong), (0, ""))
        for said in ("== Failures of the first run: 1 sort\ngone messages#1 ", "2 records in the first run", "== Failures of the second run that the first does not have: 0 sorts",
                     'data={"by":"uvm","id":"SCB","severity":"info","text":"4 sums compared, 0 wrong"}', ': 4 and 4. The same values of "a", "b". Other values of "sum" from the 3. on',
                     'source "adder_fixed.sv" only in the second run', "differs /args, not shown", "== What speaks against the second run as a proof\nNothing that this program can see."):
            with self.subTest(said):
                self.assertIn(said, text)
        self.assertNotIn("--top=tb", text)
        self.assertEqual(run("compare", sample("scoreboard"), sample("scoreboard"))[0], 3)
        self.assertEqual(run("compare", sample("scoreboard"), os.path.join(SAMPLES, "bad", "schema-newer.ksdb"))[:2], (2, ["second open refused schema"]))
        self.assertEqual(run("compare", sample("scoreboard"), os.path.join(SAMPLES, "bad", "archive-outside.ksdb"))[:2], (2, ["open refused archive"]))

    def test_what_speaks_against_a_second_run(self):
        """A run that did less, or whose check says nothing, or that fails still, proves nothing."""
        check, driver = {"type": "component", "path": ["top", "scb"]}, {"type": "component", "path": ["top", "drv"]}

        def message(at, severity, text, id="SCB"):
            return {"at": str(at), "object": 0, "data": {"severity": severity, "text": text, "by": "uvm", "id": id}}

        def items(count, value="1"):
            return [{"at": str(i), "to": str(i + 1), "object": 0, "data": {"name": "t", "type": "item", "attributes": [{"name": "a", "value": value, "format": "hex"}]}} for i in range(count)]

        def make(name, messages, count, value="1", kept="all", result=None, **members):
            path = database(os.path.join(self.work, name + ".ksdb"), {"messages": ("message", [check], messages, "all"), "items": ("uvm.transaction", [driver], items(count, value), kept)}, **members)
            if result is not None:
                raw = json.dumps({"schema": "kirimasim.result/1", "seed": 1, "exit_code": 0, **result}).encode()
                with open(os.path.join(path, "result.json"), "wb") as file:
                    file.write(raw)
                with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
                    manifest = json.load(file)
                manifest["parts"].append({"id": "result", "role": "result", "path": "result.json", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
                with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
                    json.dump(manifest, file)
            return path

        sources = [{"files": [{"file": "a.sv", "sha256": digit * 64}]} for digit in "01"]
        first = make("first", [message(5, "error", "wrong 1"), message(6, "info", "9 compared, 1 wrong")], 9, result={}, sources=sources[0])
        fine, silent = [message(6, "info", "9 compared, 0 wrong")], "Nothing in the second run says that"
        for name, arguments, said in (
                ("good", dict(messages=fine, count=9, result={}, sources=sources[1]), []),
                ("silent", dict(messages=[], count=9, result={}, sources=sources[1]), [silent]),
                ("idle", dict(messages=fine, count=0, result={}, sources=sources[1]), ['The second run did less: 0 instead of 9 uvm.transaction "item" of ["top","drv"]']),
                ("still", dict(messages=[message(9, "fatal", "wrong 7"), *fine], count=9, result={}, sources=sources[1]), ["A failure of the first run is there in the second too"]),
                ("another", dict(messages=[message(9, "error", "other", "NEW"), *fine], count=9, result={}, sources=sources[1]), ["The second run has a failure that the first does not have"]),
                ("seed", dict(messages=fine, count=9, result={"seed": 2}, sources=sources[1]), ["The seed is another one"]),
                ("ended", dict(messages=fine, count=9, result={"exit_code": 1}, sources=sources[1]), ["The second run did not end with the exit code 0", "The second run has a failure that the first does not have"]),
                ("tool", dict(messages=fine, count=9, result={"tool": {"version": "2"}}, sources=sources[1]), ["Another tool or version"]),
                ("unknown", dict(messages=fine, count=9, result={}), ["Not both runs have digests of their sources"]),
                ("some", dict(messages=fine, count=2, kept="some", result={}, sources=sources[1]), []),
                ("open", dict(messages=fine, count=9, result={}, sources=sources[1], state="open"),
                 ["The second run could not be read whole, or was not closed", "Whether a failure of the first run is gone is not known"])):
            with self.subTest(name):
                code, lines, _ = run("compare", first, make(name, **arguments))
                self.assertEqual(code, int(name == "open"))
                found = [line for line in lines if line.startswith("- ")]
                self.assertEqual(len(found), len(said), found)
                for line, words in zip(sorted(found), sorted(said)):
                    self.assertTrue(line.startswith("- " + words), line)
        summary = database(os.path.join(self.work, "summary.ksdb"), {}, sources=sources[1])  # one without a log of messages or of their number
        lines = run("compare", first, summary)[1]
        self.assertTrue(any(line.startswith("unknown messages#0 ") for line in lines))
        self.assertTrue(any(line.startswith("- Whether a failure of the first run is gone is not known") for line in lines))
        lines = run("compare", first, make("stimulus", messages=fine, count=9, value="2", result={}, sources=sources[1]))[1]
        self.assertTrue(any('Other values of "a" from the 1. on' in line for line in lines))
        cut = make("cut", [], 9, state="open")
        for one, two, said in ((cut, first, True), (first, cut, False)):  # what an open one does not have so far may be no news
            self.assertEqual("The first run could not be read whole, or was not closed: it may have had them too" in run("compare", one, two)[1], said)

    def test_two_runs_with_an_assertion(self):
        """An assertion that never ran past its antecedent did not check anything."""
        object = {"type": "assertion", "path": ["tb", "a"]}

        def make(name, counts):
            return database(os.path.join(self.work, name + ".ksdb"), {"counts": ("assert.count", [object], [
                {"at": "5", "to": "95", "object": 0, "data": {"result": result, "count": str(count)}} for result, count in counts], "all")})

        first = make("first", [("fail", 3), ("pass", 100)])
        for name, counts, silent, less in (("passed", [("pass", 103)], False, None), ("vacuous", [("vacuous", 103)], True, 0), ("nothing", [], True, 0),
                                           ("half", [("pass", 50), ("vacuous", 53)], False, 50), ("again", [("fail", 1)], False, 1)):
            with self.subTest(name):
                lines = run("compare", first, make(name, counts))[1]
                self.assertIn('events assert.count "pass" assertion["tb","a"]: 100 and ' + str(dict(counts).get("pass", 0)), lines)
                self.assertEqual(any('Nothing in the second run says that ["tb","a"] checked anything' in line for line in lines), silent)
                self.assertEqual([line for line in lines if "did less" in line], [f'- The second run did less: {less} instead of 103 checks of ["tb","a"]'] if less is not None else [])

    def test_the_summary_of_a_run_that_passed(self):
        """It keeps how many messages there were and the last of each object and ID. That is enough to see that a failure is gone, and that the check ran."""
        code, lines, _ = run("compare", sample("printed"), sample("printed-fixed"))
        self.assertEqual((code, [line for line in lines if line.startswith("- ")]), (0, []))
        for said in ("gone messages#4 ", "second messages#3 ", "second counts#2 ", 'events message "error" component["uvm_test_top","scb"]: 1 and 0', 'events message "info" component["uvm_test_top","scb"]: 3 and 4'):
            self.assertTrue(any(line.startswith(said) for line in lines), said)
        self.assertFalse(any("message.count" in line or "did not record all" in line for line in lines), lines)
        with open(os.path.join(sample("printed"), "manifest.json"), "rb") as file:
            of = hashlib.sha256(file.read()).hexdigest()
        check, runs = {"type": "component", "path": ["uvm_test_top", "scb"]}, os.path.join(self.work, "runs")
        os.makedirs(runs)

        def answer(second, about="messages#4", first=None):
            """What check says of a report that confirms a finding of the run `printed` with a second run."""
            path = self.copy("printed") if first is None else first
            with open(os.path.join(path, "manifest.json"), "rb") as file, open(os.path.join(second, "manifest.json"), "rb") as other:
                ours, theirs = (hashlib.sha256(f.read()).hexdigest() for f in (file, other))
            by = {"schema": "kirima-db.triage/1", "of": ours, "by": {"kind": "ai", "model": "m"}}
            os.makedirs(os.path.join(path, "extensions", "triage"), exist_ok=True)
            with open(os.path.join(path, "extensions", "triage", "one.json"), "w", encoding="utf-8") as file:
                json.dump({**by, "findings": [{"about": [{"record": about}], "cause": "unknown", "claim": "c", "evidence": [], "against": [], "open": ["o"], "next": "n"}]}, file)
            said = self.said({**by, "answers": [{"finding": "one#0", "answer": "confirmed", "why": "w", "evidence": [{"ref": {"run": theirs}}]}]}, path, runs=os.path.dirname(second))
            if first is None:
                self.assertEqual(ours, of)
                shutil.rmtree(path)
            return said

        self.assertEqual(answer(sample("printed-fixed")), [])
        for name, counts, kept, word, said in (
                ("infos", [("info", "SCB", 4)], "all", "gone", []), ("nothing", [("info", "SCB", 4), ("error", "SCB", 0)], "all", "gone", []), ("other", [("error", "OTHER", 1)], "all", "gone", []),
                ("some", [("info", "SCB", 4)], "some", "unknown", ["note not-checked /answers/0/evidence/0"]), ("errors", [("error", "SCB", 2)], "all", "remains", ["note failure-remains /answers/0/evidence/0"]),
                ("fatal", [("fatal", "SCB", 1)], "some", "remains", ["note failure-remains /answers/0/evidence/0"])):
            with self.subTest(name):
                second = database(os.path.join(runs, name + ".ksdb"), {"counts": ("message.count", [check], [
                    {"at": "5", "to": "95", "object": 0, "data": {"severity": severity, "by": "uvm", "id": id, "count": str(count)}} for severity, id, count in counts], kept)})
                self.assertEqual([line.split()[0] for line in run("compare", sample("printed"), second)[1] if line.startswith(("gone", "remains", "unknown"))], [word])
                self.assertEqual(answer(second), said)
        # A message with neither object nor ID is known by its text, which a count has not.
        plain = [{"at": "5", "data": {"severity": "error", "text": "got 5 at 60", "by": "task"}}]
        first = database(os.path.join(runs, "plain.ksdb"), {"messages": ("message", [], plain, "all")})
        for name, records, kept, word in (("all", [], "all", "gone"), ("same", [{"at": "9", "data": {"severity": "error", "text": "got 7 at 80", "by": "task"}}], "all", "remains"), ("few", [], "some", "unknown")):
            second = database(os.path.join(runs, "plain-" + name + ".ksdb"), {"messages": ("message", [], records, kept), "counts": ("message.count", [], [], "all")})
            with self.subTest(name):
                self.assertEqual([line.split()[0] for line in run("compare", first, second)[1] if line.startswith(("gone", "remains", "unknown"))], [word])
                self.assertEqual(answer(second, "messages#0", first), {"gone": [], "remains": ["note failure-remains /answers/0/evidence/0"], "unknown": ["note not-checked /answers/0/evidence/0"]}[word])
        counted = database(os.path.join(runs, "counted.ksdb"), {"counts": ("message.count", [], [{"at": "5", "to": "5", "data": {"severity": "error", "by": "task", "count": "1"}}], "all")})
        self.assertTrue(any(line.startswith("unknown counts#0 ") for line in run("compare", counted, first)[1]))

    def test_two_runs_with_a_result_alone(self):
        """A database of a run without a recorder has no log. What failed stands in the result."""
        def make(name, **result):
            raw = json.dumps({"schema": "kirimasim.result/1", "seed": 1, "exit_code": 0, **result}).encode()
            path = database(os.path.join(self.work, name + ".ksdb"), {}, parts=[{"id": "result", "role": "result", "path": "result.json", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}])
            with open(os.path.join(path, "result.json"), "wb") as file:
                file.write(raw)
            return path

        def error(message, line=5):
            return {"exit_code": 1, "first_error": {"kind": "error", "scope": "tb", "file": "tb.sv", "line": line, "message": message}}

        first = make("first", **error("got 5 at 60"))
        for name, result, words in (("good", {}, ["gone", "gone"]), ("still", error("got 7 at 90", 6), ["remains", "remains"]), ("other", error("no grant"), ["gone", "remains", "new"])):
            with self.subTest(name):
                second = make(name, **result)
                code, lines, _ = run("compare", first, second)
                self.assertEqual((code, [line.split()[0] for line in lines if line.startswith(("gone", "remains", "new"))]), (0, words))
                with open(os.path.join(first, "manifest.json"), "rb") as file, open(os.path.join(second, "manifest.json"), "rb") as other:
                    ours, theirs = (hashlib.sha256(f.read()).hexdigest() for f in (file, other))
                for about, remains in (([], bool(result)), ([{"part": "result", "pointer": "/first_error/line"}], name == "still"), ([{"part": "result", "pointer": "/exit_code"}], bool(result))):
                    finding = {"about": about, "cause": "design", "claim": "c", "evidence": [{"ref": {"part": "result", "pointer": "/exit_code"}, "quote": 1}], "against": [], "open": [], "next": "n"}
                    answer = {"finding": "one#0", "answer": "confirmed", "why": "w", "evidence": [{"ref": {"run": theirs}}]}
                    os.makedirs(os.path.join(first, "extensions", "triage"), exist_ok=True)
                    with open(os.path.join(first, "extensions", "triage", "one.json"), "w", encoding="utf-8") as file:
                        json.dump({"schema": "kirima-db.triage/1", "of": ours, "by": {"kind": "ai", "model": "m"}, "findings": [finding]}, file)
                    self.assertEqual(self.said({"schema": "kirima-db.triage/1", "of": ours, "by": {"kind": "ai", "model": "m"}, "answers": [answer]}, first, runs=self.work),
                                     ["note failure-remains /answers/0/evidence/0"] if remains else [])

    # -- for programs ---------------------------------------------------------
    def test_the_same_lines_as_objects(self):
        """--json has one object for each line of the text, in the same order, and begins it with the same word."""
        commands = [("brief", sample(name), "--sources", MATERIAL) for name in ("scoreboard", "assert-force", "slips", "opened", "summary")]
        commands += [("records", sample("assert-force")), ("records", sample("scoreboard"), "items#0", "none#1"), ("compare", sample("scoreboard"), sample("scoreboard-fixed")),
                     ("check", sample("scoreboard")), ("signal", sample("scoreboard"), "tb"), ("brief", os.path.join(SAMPLES, "bad", "log-gap.ksdb")), ("brief", os.path.join(SAMPLES, "bad", "schema-newer.ksdb"))]
        commands += [("compare", sample("scoreboard"), os.path.join(SAMPLES, "bad", "schema-newer.ksdb")), ("compare", sample("assert-force"), sample("summary"))]
        for command in commands:
            with self.subTest(command[0], database=os.path.basename(command[1])):
                code, lines, _ = run(*command)
                again, raw, wrong = run(*command, "--json")
                answer = json.loads("\n".join(raw))
                self.assertEqual((again, answer["exit"], answer["schema"], wrong), (code, code, "kirima-db.lines/1", ""))
                lines, objects = [line for line in lines if line and not line.startswith("== ")], [line for section in answer["sections"] for line in section["lines"]]
                self.assertEqual(len(lines), len(objects))
                for line, object in zip(lines, objects):
                    if object["line"] not in ("text", "count", "place"):
                        self.assertEqual(line.split()[0], object["line"])
        objects = [line for section in json.loads("\n".join(run("records", sample("scoreboard"), "--json")[1]))["sections"] for line in section["lines"]]
        self.assertEqual(objects[1], {"line": "record", "name": "messages#1", "kind": "message", "at": "60", "object": {"type": "component", "path": ["uvm_test_top", "scb"]},
                                      "source": {"file": "adder_tb.sv", "line": 90}, "data": {"by": "uvm", "id": "SCB", "severity": "error", "text": "f0 + 20: expected 110, got 010"}})

    # -- records --------------------------------------------------------------
    def test_records(self):
        def names(*arguments, code=0):
            done, lines, _ = run("records", *arguments)
            self.assertEqual(done, code, lines)
            return [line.split()[1] for line in lines if line.startswith("record ")]

        board, force = sample("scoreboard"), sample("assert-force")
        self.assertEqual(names(board, "--from", "40", "--to", "60"), ["messages#1", "items#1", "items#2"])
        self.assertEqual(names(board, "--from", "61", "--stream", "items"), ["items#3"])
        self.assertEqual(names(board, "--object", "uvm_test_top.scb"), ["messages#1", "messages#2", "messages#3"])
        self.assertEqual(names(board, "--object", "uvm_test_top.sc"), [])
        self.assertEqual(names(board, "--object", "uvm_test_top", "--limit", "4"), ["messages#1", "messages#2", "messages#3", "items#0"])
        dotted = database(os.path.join(self.work, "dots.ksdb"), {"messages": ("message", [
            {"type": "component", "path": path} for path in (["tb", "a", "b"], ["tb", "a.b"], ["tb.a", "b"])], [
            {"at": "1", "object": i, "data": {"severity": "info", "text": "t", "by": "uvm"}} for i in range(3)], "all")})
        for path, found in (("tb.a", [0]), ('["tb","a"]', [0]), ("tb", [0, 1]), ('["tb","a.b"]', [1]), ('["tb.a"]', [2]), ("tb.a.b", [0])):
            self.assertEqual(names(dotted, "--object", path), [f"messages#{i}" for i in found], path)
        for path in ('["tb"', "[]", '["tb",5]'):
            self.assertEqual(names(dotted, "--object", path, code=3), [], path)
        self.assertEqual(names(board, "--text", '"value":"7f"'), ["items#1"])
        self.assertEqual(names(force, "forces#0", "links#3"), ["forces#0", "links#3"])
        self.assertEqual(names(force, "forces#0", "forces#1", "none#0", code=1), ["forces#0"])
        self.assertEqual(names(sample("force-bits"), "--from", "1000"), [])
        self.assertEqual(names(sample("axes"), "--stream", "events", "--to", "[0.5,0]"), ["events#0"])
        self.assertEqual(names(sample("axes"), "--from", "1", code=3), [])
        self.assertEqual(names(board, "--from", "40 ns", code=3), [])
        self.assertEqual(names(board, "--stream", "none", code=3), [])
        self.assertEqual(run("records", board, "--limit", "2")[1][-1], "12 records fit, the first 2 are shown")
        self.assertEqual(run("records", board, "--stream", "items", "--to", "10")[1][-1], "1 record fits")
        self.assertIn("note attempts keeps some of its events. Others may have taken place that are not here", run("records", force)[1])

    def test_a_log_that_cannot_be_read_is_not_an_empty_one(self):
        code, lines, _ = run("records", os.path.join(SAMPLES, "bad", "log-gap.ksdb"))
        self.assertEqual((code, lines), (1, ["error attempts could not be read. Nothing is known of its events", "0 records fit"]))
        self.assertEqual(run("records", os.path.join(SAMPLES, "bad", "schema-newer.ksdb"))[:2], (2, ["open refused schema"]))

    def test_calls_in_a_wrong_way(self):
        for arguments in ((), ("brief",), ("look", sample("uvm")), ("brief", sample("uvm"), "--limit", "0"), ("add", sample("uvm")), ("signal", sample("uvm")), ("compare", sample("uvm"))):
            with self.subTest(arguments[:1]):
                self.assertEqual(run(*arguments)[:2], (3, []))

    # -- the documents --------------------------------------------------------
    def test_the_example_of_the_text(self):
        """The report in section 3 of TRIAGE holds for the sample assert-force."""
        for name in ("TRIAGE.md", "TRIAGE.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", "spec", name), encoding="utf-8") as file:
                example, = re.findall(r"```json\n(.*?)```", file.read(), re.S)
                self.assertEqual(self.said(json.loads(example), sample("assert-force")), ["note not-checked /findings/0/first_wrong"])
                if READS:
                    self.assertEqual(self.said(json.loads(example), sample("assert-force"), waves=True), [])

    def test_the_commands_in_the_guide(self):
        """Where the guide shows what a command prints, it prints that. Lines left out are marked, and so are cut ones."""
        for name in ("AI_TRIAGE.md", "AI_TRIAGE.ja.md"):
            with open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                found = re.findall(r"```sh\nkirima-db ([^\n]+)\n```\n(?:\n(?!```).+\n)*\n```text\n(.*?)```", file.read(), re.S)
            self.assertEqual([command.split()[0] for command, _ in found], ["brief", "records", "signal", "check", "compare", "signal"])
            for command, output in found:
                if command.startswith("signal") and not READS:
                    continue
                with self.subTest(name, command=command):
                    printed = iter(run(*command.split(), waves=command.startswith("signal"))[1])
                    for line in output.splitlines():
                        self.assertTrue(line == "\u2026" or any(line == p or line.endswith("\u2026") and p.startswith(line[:-1]) for p in printed), line)

    def test_the_list_of_the_reports(self):
        """samples/README has one row for each report in samples/triage, with its answer and its code."""
        found = {}
        for name in os.listdir(os.path.join(SAMPLES, "triage")):
            if name.endswith(".expected"):
                with open(os.path.join(SAMPLES, "triage", name), encoding="utf-8") as file:
                    lines = file.read().split("\n")
                found[name.removesuffix(".expected")] = [lines[0].split()[-1], next((x.removeprefix("error ") for x in lines if x.startswith("error")), "")]
        for name in ("README.md", "README.ja.md"):
            with self.subTest(name), open(os.path.join(SAMPLES, name), encoding="utf-8") as file:
                rows = [[cell.strip().strip("`") for cell in line.split("|")[1:-1]] for line in file if line.startswith("| `")]
                self.assertEqual({row[0]: row[2:] for row in rows if row[2] in ("ok", "wrong")}, found)

    # -- changes --------------------------------------------------------------
    def test_changed_databases_and_reports_have_an_answer(self):
        """Whatever is in a database or in a report, there is an answer, and no error of the program."""
        rng = random.Random(SEED)
        pieces = [b'"', b"{", b"}", b"[", b"]", b",", b":", b"\n", b"0", b"-1", b"1.5", b"null", b'"sim"', b'"at":', b'"to":', b'"n":', b"\\u0000", b"\xff", b"#"]
        for turn in range(CHANGES // 10):
            path = os.path.join(self.work, "changed.ksdb")
            shutil.rmtree(path, ignore_errors=True)
            shutil.copytree(sample(rng.choice(["scoreboard", "assert-force", "axes", "slips", "interrupted", "sampled"])), path)
            target = rng.choice([f for f in files_of(path) if f.endswith(".jsonl")] + ["manifest.json"])
            with open(os.path.join(path, target), "rb") as file:
                raw = file.read()
            put(path, target, change_text(rng, raw, pieces) if turn % 3 == 0 else change_value(rng, raw, target == "manifest.json"))
            report = self.report(rng.choice(("first", "second")))
            if rng.random() < 0.8 and os.path.exists(os.path.join(path, "manifest.json")):  # about this database, so that all of it is looked at
                with open(os.path.join(path, "manifest.json"), "rb") as file:
                    report["of"] = hashlib.sha256(file.read()).hexdigest()
            for _ in range(rng.choice((0, 1, 1, 2))):
                holder, key = rng.choice(places(report, []))
                if rng.random() < 0.3:
                    del holder[key]
                elif rng.random() < 0.3 and isinstance(holder, dict):
                    holder[rng.choice(("name", "line", "text", "state", "run", "ref", "quote", "expected", "first_wrong", "about", "answer", "range"))] = copy.deepcopy(rng.choice(VALUES))
                else:
                    holder[key] = copy.deepcopy(rng.choice(VALUES))  # a second change may go into it
            os.makedirs(os.path.join(path, "extensions", "triage"), exist_ok=True)
            for file in (os.path.join(self.work, "new.json"), os.path.join(path, "extensions", "triage", "new.json")):
                with open(file, "w", encoding="utf-8") as out:
                    json.dump(report, out)
            expected = reader.read(path)[0]
            with self.subTest(turn):
                def answer(command, *arguments, root=None, runs=None):
                    """The lines of a command, whose text and objects both can be written."""
                    db = events.Database(path)
                    if command is triage.check:
                        db = reports.Checker(db, root, runs)
                    code, sections = triage.Brief(db, root, runs, 3).lines() if command == "brief" else command(db, *arguments)
                    self.assertEqual(json.loads(events.as_json(code, sections))["exit"], code)
                    return events.as_text(sections).split("\n")

                for root, runs in ((None, None), (MATERIAL, RUNS)):
                    self.assertIn(expected, answer("brief", root=root, runs=runs))
                    self.assertRegex(answer(triage.check, [os.path.join(self.work, "new.json")], root=root, runs=runs)[0], r"^(open refused [a-z-]+|report new (ok|wrong))$")
                answer(triage.records, [], None, "tb", None, "50", None, 3)
                answer(lambda db: triage.Two(db, events.Database(sample("scoreboard-fixed")), 3).lines())
                answer(lambda db: triage.Two(events.Database(sample("scoreboard-fixed")), db, 3).lines())
                answer(triage.signals, ["tb", "tb.clk", "tb.q"], "5", "50", 3)


if __name__ == "__main__":
    unittest.main()
