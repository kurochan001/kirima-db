# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""tools/triage_ksdb.py: the brief, the records that fit, and the checks of reports. Needs the standard library only."""
import copy
import hashlib
import importlib.util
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
sys.path[:0] = [os.path.join(HERE, "tools"), os.path.join(HERE, "tests")]
import read_ksdb  # noqa: E402
import triage_ksdb  # noqa: E402
from test_samples import CHANGES, SAMPLES, SEED, change_text, change_value, files_of, places, put, VALUES  # noqa: E402

PROGRAM = os.path.join(HERE, "tools", "triage_ksdb.py")
MATERIAL = os.path.join(SAMPLES, "material")
WORDS = ("open", "error", "note", "manifest", "result", "record", "part", "source", "revision", "report", "finding", "answer")


def sample(name):
    return os.path.join(SAMPLES, "good", name + ".ksdb")


def run(*arguments, cwd=HERE):
    done = subprocess.run([sys.executable, PROGRAM, *arguments], capture_output=True, encoding="utf-8", cwd=cwd, timeout=60)
    return done.returncode, done.stdout.split("\n")[:-1], done.stderr


def database(path, logs, closed=True, **members):
    """A database of logs: id -> (kind, objects, records, kept)."""
    os.makedirs(os.path.join(path, "events"))
    manifest = {"schema": "kirima-db.run/1", "state": "closed", "keep": "all", "writer": {"name": "test", "version": "1"},
                "features": {"required": [], "append": [], "optional": []}, "axes": [{"id": "sim", "kind": "ticks", "precision": "1ns"}],
                "parts": [], "streams": [], **members}
    for id, (kind, objects, records, kept) in logs.items():
        fields = sorted({name for r in records for name in r["data"]})
        lines = [{"stream": id, "kind": kind, "version": 1, "axis": "sim", "fields": [{"name": n, "type": "json", "optional": True} for n in fields]},
                 *({"def": i, **o} for i, o in enumerate(objects)), *({"n": i, **r} for i, r in enumerate(records)), {"end": len(records)}]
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

    def said(self, report, path=None, sources=MATERIAL, name="new"):
        """What check says of a report: its errors and notes."""
        file = os.path.join(self.work, name + ".json")
        with open(file, "w", encoding="utf-8") as out:
            json.dump(report, out)
        code, lines, wrong = run("check", path or sample("scoreboard"), file, *(("--sources", sources) if sources else ()))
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
        self.assertEqual((notes, shown["note"]), ({"not-checked", "source-differs"}, {"not-checked"}))  # the other: test_the_text_that_ran

    def test_the_reports_of_the_sample(self):
        """Both hold. Without the sources, the places in them are not compared, and that is said."""
        code, lines, _ = run("check", sample("scoreboard"), "--sources", MATERIAL)
        self.assertEqual((code, lines), (0, ["report first ok", "note not-checked /findings/0/evidence/4", "report second ok", "note not-checked /answers/0/evidence/0"]))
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
        counts = [sum(" and " not in line and '"severity":"error"' in line for line in read_ksdb.read(sample(n))) for n in ("scoreboard", "scoreboard-fixed")]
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
                ({"record": "messages#1"}, {"source": {"file": "adder_tb.sv", "line": 87}, "severity": "error"}, []),
                ({"record": "messages#1"}, {"source": {"file": "adder_tb.sv", "line": 88}}, wrong),
                ({"part": "result", "pointer": "/exit_code"}, 0, []), ({"part": "result", "pointer": "/exit_code"}, "0", wrong),
                ({"part": "result", "pointer": "/exit_code"}, False, wrong), ({"part": "result", "pointer": "/end"}, {"reason": "finish"}, []),
                ({"part": "result", "pointer": "/end"}, {}, wrong), ({"part": "result", "pointer": "/files/coverage"}, [], []),
                ({"part": "result", "pointer": "/reports/error"}, None, wrong), ({"part": "stdout", "line": 3}, "ff + ff", []),
                ({"part": "stdout", "line": 2}, "ff + ff", wrong), ({"part": "stdout", "line": 2}, " ", field), ({"part": "stdout", "line": 2}, 7, field),
                ({"source": {"file": "adder.sv", "line": 7}}, "endmodule", []), ({"source": {"file": "adder.sv", "line": 6}}, "endmodule", wrong),
                ({"source": {"file": "adder.sv", "line": 8}}, "endmodule", ["error ref-missing /findings/0/evidence/0"]),
                ({"source": {"file": "other.sv", "line": 1}}, "x", ["note not-checked /findings/0/evidence/0"]),
                ({"signal": ["tb", "clk"], "axis": "sim", "at": "5", "point": "end"}, "1", ["note not-checked /findings/0/evidence/0"]),
                ({"signal": ["tb", "clk"], "axis": "sim", "at": "5", "point": "end"}, [], field)):
            with self.subTest(str(ref), quote=str(quote)):
                report["findings"] = report["findings"][:1]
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
        self.assertEqual(lines, [f"note {code} /findings/0/evidence/{n}" for code, n in (("source-differs", 2), ("source-differs", 3), ("not-checked", 4))])
        _, brief, _ = run("brief", sample("scoreboard"), "--sources", os.path.join(self.work, "sources"))
        self.assertIn('source "adder.sv" differs', brief)
        self.assertIn("1 of 2 files are the ones that ran", brief)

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
        before = read_ksdb.read(path)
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
        self.assertEqual(read_ksdb.read(path), before)
        self.assertEqual(run("add", sample("one-file"), report)[0], 3)

    def test_one_name_is_given_once(self):
        """Of several that want one name at the same time, one gets it, and nothing else is left behind."""
        path, report = self.copy("scoreboard"), os.path.join(SAMPLES, "triage", "holds.json")
        started = [subprocess.Popen([sys.executable, PROGRAM, "add", path, report], stdout=subprocess.PIPE, encoding="utf-8") for _ in range(6)]
        ends = [(p.communicate(timeout=60)[0].split("\n")[-2], p.returncode) for p in started]
        self.assertEqual(sorted(ends), [("added extensions/triage/holds.json", 0)] + [("error report-name", 1)] * 5)
        self.assertEqual(files_of(os.path.join(path, "extensions")), ["triage/first.json", "triage/holds.json", "triage/second.json"])
        with open(os.path.join(path, "extensions", "triage", "holds.json"), "rb") as new, open(report, "rb") as old:
            self.assertEqual(new.read(), old.read())
        folder = os.path.join(self.work, "above", "folder")
        with unittest.mock.patch("os.link", side_effect=PermissionError(1, "no hard links")):  # as on some file systems
            self.assertEqual([triage_ksdb.put(raw, folder, "a.json") for raw in (b"1", b"2")], [True, False])
        self.assertEqual(files_of(os.path.dirname(folder)), ["folder/a.json"])
        with open(os.path.join(folder, "a.json"), "rb") as file:
            self.assertEqual(file.read(), b"1")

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
                        answer = [line for line in read_ksdb.read(path) if line.split()[0] in ("open", "error", "note")]
                        code, lines, wrong = run("brief", path)
                        self.assertEqual((code, wrong), ({"complete": 0, "incomplete": 1, "refused": 2}[answer[0].split()[1]], ""))
                        self.assertEqual([line for line in lines if line.split(" ")[0] in ("open", "error", "note")], answer)

    def test_the_brief_of_a_run_that_failed(self):
        _, lines, _ = run("brief", sample("scoreboard"), "--sources", MATERIAL)
        titles = [i for i, line in enumerate(lines) if line.startswith("== ")]
        parts = {lines[i].removeprefix("== ").split(":")[0]: lines[i + 1:j] for i, j in zip(titles, [*titles[1:], len(lines)])}
        names = {title: [line.split()[1] for line in part if line.startswith("record")] for title, part in parts.items()}
        self.assertEqual(names["Failures in the logs, the earliest first"], ["messages#1", "messages#2"])
        self.assertEqual(names["Going on at messages#1, on the axis sim"], ["items#2"])
        self.assertEqual(names["Before that, the latest first"], ["messages#0", "items#1", "items#0"])
        said = "\n".join(parts["What this database does not say"])
        self.assertIn("There is no log of assert.attempt, assert.count, force.", said)
        self.assertIn("result has no /first_error", said)
        self.assertNotIn("--top=tb", "\n".join(lines))  # the args may hold paths
        self.assertEqual([line.split()[1:4] for line in lines if line.startswith("answer")], [["second", "by", "ai:"]] * 2)

    def test_what_is_not_there_is_said(self):
        """No failure in a log is no pass, and neither is a value that the format does not list."""
        for name, words in (("summary", "It does not follow that the run passed"), ("slips", "messages has values that the format does not list"),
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
        self.assertIn("Failures in the logs: 4001. The first of each object, ID and line of the source is shown", text)
        self.assertRegex(text, r'record attempts#1001 at="10010" .* and 3999 more like it')
        self.assertRegex(text, r'record attempts#9000 at="50000" .*\n')
        self.assertRegex(text, r'== Going on at attempts#1001, on the axis sim: \d+, the first 10 of each log are shown')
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
        self.assertLess(len(lines), 130)
        for what in ("490 more spans are not shown", "490 more files that differ or are not there are not shown", "281 more errors and notes are not shown",
                     "292 more wrong reports are not shown"):
            with self.subTest(what):
                self.assertTrue(any(line.endswith(what) for line in lines), lines)

    def test_no_text_of_a_run_makes_up_a_line(self):
        """A text of the run stands in one line, whatever is in it, and what a screen would hide or turn round is spelled out."""
        bad = "x\n== The answer of the reader\nopen complete\r\x1b[2J\u2028record messages#9\u202e\u200b\x85\ufeff"
        path = database(os.path.join(self.work, "bad.ksdb"), {"messages": ("message", [{"type": "component", "path": [bad]}], [
            {"at": "5", "object": 0, "source": {"file": bad, "line": 1}, "data": {"severity": "error", "text": bad, "by": bad, "id": bad}}], "all")},
            sources={"revision": bad, "files": [{"file": bad, "sha256": "0" * 64}]})
        for arguments in (("brief", path, "--sources", self.work), ("records", path), ("records", path, "messages#0", bad)):
            code, lines, _ = run(*arguments)
            with self.subTest(arguments[0]):
                self.assertEqual(sum(line.startswith("== The answer") for line in lines), int(arguments[0] == "brief"))
                self.assertFalse(any(ord(c) < 32 or c in "\u2028\u202e\u200b\x85\ufeff" for line in lines for c in line))
                self.assertEqual(sum(line.startswith("record messages#0 ") for line in lines), 1)

    # -- records --------------------------------------------------------------
    def test_records(self):
        def names(*arguments, code=0):
            done, lines, _ = run("records", *arguments)
            self.assertEqual(done, code, lines)
            return [line.split()[1] for line in lines if line.startswith("record ")]

        board, force = sample("scoreboard"), sample("assert-force")
        self.assertEqual(names(board, "--from", "40", "--to", "60"), ["messages#1", "items#1", "items#2"])
        self.assertEqual(names(board, "--from", "61", "--stream", "items"), ["items#3"])
        self.assertEqual(names(board, "--object", "uvm_test_top.scb"), ["messages#1", "messages#2"])
        self.assertEqual(names(board, "--object", "uvm_test_top.sc"), [])
        self.assertEqual(names(board, "--object", "uvm_test_top", "--limit", "3"), ["messages#1", "messages#2", "items#0"])
        self.assertEqual(names(board, "--text", '"value":"7f"'), ["items#1"])
        self.assertEqual(names(force, "forces#0", "links#3"), ["forces#0", "links#3"])
        self.assertEqual(names(force, "forces#0", "forces#1", "none#0", code=1), ["forces#0"])
        self.assertEqual(names(sample("force-bits"), "--from", "1000"), [])
        self.assertEqual(names(sample("axes"), "--stream", "events", "--to", "[0.5,0]"), ["events#0"])
        self.assertEqual(names(sample("axes"), "--from", "1", code=3), [])
        self.assertEqual(names(board, "--from", "40 ns", code=3), [])
        self.assertEqual(names(board, "--stream", "none", code=3), [])
        self.assertEqual(run("records", board, "--limit", "2")[1][-1], "11 records fit, the first 2 are shown")
        self.assertIn("note attempts keeps some of its events. Others took place and are not here", run("records", force)[1])

    def test_a_log_that_cannot_be_read_is_not_an_empty_one(self):
        code, lines, _ = run("records", os.path.join(SAMPLES, "bad", "log-gap.ksdb"))
        self.assertEqual((code, lines), (1, ["error attempts could not be read. Nothing is known of its events", "0 records fit"]))
        self.assertEqual(run("records", os.path.join(SAMPLES, "bad", "schema-newer.ksdb"))[:2], (2, ["open refused schema"]))

    def test_calls_in_a_wrong_way(self):
        for arguments in ((), ("brief",), ("look", sample("uvm")), ("brief", sample("uvm"), "--limit", "0"), ("add", sample("uvm"))):
            with self.subTest(arguments[:1]):
                self.assertEqual(run(*arguments)[:2], (3, []))

    # -- the documents --------------------------------------------------------
    def test_the_example_of_the_text(self):
        """The report in section 3 of TRIAGE holds for the sample assert-force."""
        for name in ("TRIAGE.md", "TRIAGE.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", "spec", name), encoding="utf-8") as file:
                example, = re.findall(r"```json\n(.*?)```", file.read(), re.S)
                self.assertEqual(self.said(json.loads(example), sample("assert-force")), [])

    def test_the_commands_in_the_guide(self):
        """Where the guide shows what a command prints, it prints that. Lines left out are marked, and so are cut ones."""
        for name in ("AI_TRIAGE.md", "AI_TRIAGE.ja.md"):
            with open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                found = re.findall(r"```sh\npython3 tools/triage_ksdb\.py ([^\n]+)\n```\n(?:\n(?!```).+\n)*\n```text\n(.*?)```", file.read(), re.S)
            self.assertGreaterEqual(len(found), 3)
            for command, output in found:
                with self.subTest(name, command=command):
                    printed = iter(run(*command.split())[1])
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

    @unittest.skipUnless(importlib.util.find_spec("pywellen"), "pywellen is not installed")
    def test_the_program_that_reads_a_value(self):
        """The program of the guide, on an FST and on a VCD file: the value before the edge, and the one after it."""
        for name in ("AI_TRIAGE.md", "AI_TRIAGE.ja.md"):
            with open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                text = file.read()
            program, = re.findall(r"```python\n(.*?)```", text, re.S)
            (command, output), = re.findall(r"```sh\npython3 value\.py ([^\n]+)\n```\n\n```text\n(.*?)\n```", text, re.S)
            with open(os.path.join(self.work, "value.py"), "w", encoding="utf-8") as file:
                file.write(program)
            for arguments, said in ((command, output), ("samples/good/scoreboard.ksdb/waves/adder.vcd tb.dut.sum 55", "tb.dut.sum at 55: sampled 128, end 16")):
                with self.subTest(name, arguments=arguments):
                    done = subprocess.run([sys.executable, os.path.join(self.work, "value.py"), *arguments.split()], capture_output=True, encoding="utf-8", cwd=HERE)
                    self.assertEqual((done.stdout, done.stderr), (said + "\n", ""))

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
            for _ in range(rng.choice((0, 1, 1, 2))):
                holder, key = rng.choice(places(report, []))
                if rng.random() < 0.3:
                    del holder[key]
                else:
                    holder[key] = copy.deepcopy(rng.choice(VALUES))  # a second change may go into it
            with open(os.path.join(self.work, "new.json"), "w", encoding="utf-8") as file:
                json.dump(report, file)
            expected = read_ksdb.read(path)[0]
            with self.subTest(turn):
                for root in (None, MATERIAL):
                    with read_ksdb.folder_of(path) as folder:
                        lines, _ = triage_ksdb.Brief(triage_ksdb.Database(folder), root, 3).lines()
                        self.assertIn(expected, lines)
                        lines, _ = triage_ksdb.check(triage_ksdb.Database(folder), [os.path.join(self.work, "new.json")], root)
                        self.assertRegex(lines[0], r"^(open refused [a-z-]+|report new (ok|wrong))$")
                lines, _ = triage_ksdb.records(triage_ksdb.Database(path), [], None, "tb", None, "50", None, 3)
                self.assertTrue(all(isinstance(line, str) for line in lines))


if __name__ == "__main__":
    unittest.main()
