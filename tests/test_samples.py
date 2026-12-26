# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The samples, read by two readers. Needs a C++20 compiler (CXX, or c++) and zlib."""
import atexit
import functools
import gzip
import hashlib
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "src"), os.path.join(HERE, "tools")]
import make_samples  # noqa: E402
from kirima_db import reader  # noqa: E402

SAMPLES = os.path.join(HERE, "samples")
PROGRAM = [sys.executable, "-m", "kirima_db"]
ENVIRONMENT = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [os.path.join(HERE, "src"), os.environ.get("PYTHONPATH")]))}
CHANGES, SEED = (int(os.environ.get(name, usual)) for name, usual in (("KSDB_CHANGES", "3000"), ("KSDB_SEED", "1")))


def files_of(folder):
    return sorted(os.path.relpath(os.path.join(r, f), folder) for r, _, fs in os.walk(folder) for f in fs)


def content(folder, name):
    """What a file says. Another zlib may pack one log into other bytes, with another size and digest in the manifest."""
    with open(os.path.join(folder, name), "rb") as file:
        raw = file.read()
    if name.endswith(".gz") and raw.startswith(b"\x1f\x8b"):
        return gzip.decompress(raw)
    if name.endswith("manifest.json") and b'.gz"' in raw:
        manifest = json.loads(raw)
        for part in manifest["parts"]:
            if part["path"].endswith(".gz"):
                del part["bytes"], part["sha256"]
        return manifest
    return raw


def put(path, name, raw):
    """Writes a file of a database, with its size and digest where the manifest gives them."""
    with open(os.path.join(path, name), "wb") as file:
        file.write(raw)
    if name != "manifest.json":
        with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
            manifest = json.load(file)
        for part in manifest["parts"]:
            if part.get("path") == name and "sha256" in part:
                part.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
            json.dump(manifest, file)


VALUES = [None, True, False, 0, 1, -1, 2, 3, 7, 1.5, -0.0, 2**53 - 1, 2**53, -(2**53), 10**30, "", "0", "1", "00", "-1", "325", "18446744073709551615",
          "18446744073709551616", "1ns", "2ns", "100fs", "sim", "formal", "steps", "result", "waves", "links", "open", "closed", "all", "ticks",
          "seconds", "link", "force", "sampled", "end", "posedge", "a.b", "a..b", "A", "a/b", "/a", "a/../b", "tb", "01xz", "\u0000", "é", [], {}, [""], ["tb"], [0.5, 1], [1, 0.5], [3, 0], [1, 2, 3],
          {"record": "forces#0"}, {"record": "forces#00"}, {"part": "result"}, {"signal": []}, {"signal": ["tb"], "axis": "sim", "at": "5"}, {"signal": ["tb"], "axis": "sim", "at": "5", "point": "end"},
          {"signal": ["tb"], "axis": "formal", "at": 5}, {"path": ["tb"], "edge": "posedge"}, {"file": "a", "line": 0},
          "fail", "failed", "deposit", "vpi", "reads", "candidate", "stream", "waveform", "39", "/args/0", "/args/00", "/first_error/time~1", "/~2", "/", "first_error",
          {"part": "result", "pointer": "/first_error/time/steps"}, {"part": "result", "pointer": "/0"}, {"part": "waves", "pointer": ""}, {"part": "attempts", "pointer": 0},
          "error", "UVM_ERROR", "task", "stdout", {"part": "stdout", "line": 1}, {"part": "waves", "line": 40}, {"part": "result", "line": 2}, {"part": "result", "line": 1, "pointer": ""},
          {"files": []}, {"files": [{"file": "a.sv", "sha256": "0" * 64}], "revision": "1"}, {"files": [{"file": "../a", "sha256": "0" * 64}]}, "adder.sv",
          {"part": "log", "line": 1, "lines": 1}, {"part": "log", "line": 55, "lines": 2}, {"part": "gone", "line": 1, "lines": 1}]


def places(value, found):
    """Each (holder, key) in a JSON value."""
    for key in list(value) if isinstance(value, dict) else range(len(value)) if isinstance(value, list) else ():
        found.append((value, key))
        places(value[key], found)
    return found


def objects(value, where=""):
    """Each object in a JSON value, with the place where it stands."""
    if isinstance(value, dict):
        yield where, value
    for key, part in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield from objects(part, f"{where}/{key if isinstance(value, dict) else '*'}")


def change_text(rng, raw, pieces):
    raw = bytearray(raw)
    for _ in range(rng.choice((1, 1, 2))):
        at, size = rng.randrange(len(raw)), rng.choice((0, 1, 1, 2, 5))
        raw[at:at + size] = rng.choice(pieces) if rng.random() < 0.8 else b""
    return bytes(raw)


def change_value(rng, raw, whole):
    """Another value, a member gone, or a line gone or twice; still JSON."""
    lines = [raw] if whole else raw.split(b"\n")
    at = rng.randrange(max(1, len(lines) - 1))
    if not whole and rng.random() < 0.15:
        lines[at:at + 1] = rng.choice(([], [lines[at]] * 2))
        return b"\n".join(lines)
    value = json.loads(lines[at])
    holder, key = rng.choice(places(value, []))
    if rng.random() < 0.2:
        del holder[key]
    elif rng.random() < 0.1 and isinstance(holder, dict):
        holder[rng.choice(("at", "to", "n", "def", "end", "object", "source", "axis", "path", "told", "range", "point", "clock",
                           "parent", "pointer", "part", "role", "scopes", "result", "action", "by", "certainty", "line", "severity", "sources", "files", "revision",
                           "printed", "lines", "count"))] = rng.choice(VALUES)
    else:
        holder[key] = rng.choice(VALUES)
    lines[at] = json.dumps(value, ensure_ascii=False).encode()
    return b"\n".join(lines)


@functools.cache
def program():
    """The second reader, compiled once for all tests."""
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    source, path = os.path.join(HERE, "tools", "reader_cpp", "ksdb_dump.cpp"), os.path.join(folder.name, "ksdb_dump")
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-O2", "-Wall", "-Wextra", source, "-lz", "-o", path], check=True)
    return path


def second(path):
    """What the second reader says of a database."""
    done = subprocess.run([program(), path], capture_output=True, timeout=20)
    if done.returncode not in (0, 1, 2):
        raise AssertionError(done.stderr)
    return done.stdout.decode().split("\n")[:-1]


class Samples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.work, cls.program = cls.temporary.name, program()

    def second(self, path):
        return second(path)

    def cases(self, folder):
        for name in sorted(os.listdir(os.path.join(SAMPLES, folder))):
            if name.endswith(".expected"):
                path = os.path.join(SAMPLES, folder, name.removesuffix(".expected") + ".ksdb")
                with open(os.path.join(SAMPLES, folder, name), encoding="utf-8") as file:
                    yield path, file.read().split("\n")[:-1]

    def test_the_samples_are_what_the_program_makes(self):
        made = os.path.join(self.work, "made")
        make_samples.make(made)
        for folder in ("good", "bad", "triage"):
            mine, theirs = os.path.join(made, folder), os.path.join(SAMPLES, folder)
            self.assertEqual(files_of(mine), files_of(theirs))
            for name in files_of(mine):
                with self.subTest(name):
                    self.assertEqual(content(mine, name), content(theirs, name))

    def test_good(self):
        for path, expected in self.cases("good"):
            with self.subTest(os.path.basename(path)):
                self.assertEqual(reader.read(path), expected)
                if os.path.isdir(path):
                    self.assertEqual(self.second(path), expected)

    def test_bad(self):
        """Nothing that cannot be read passes for something that is empty."""
        for path, expected in self.cases("bad"):
            with self.subTest(os.path.basename(path)):
                lines = reader.read(path)
                self.assertEqual([x for x in lines if x.split()[0] in ("open", "error", "note")], expected)
                if os.path.isdir(path):
                    self.assertEqual(self.second(path), lines)

    def test_a_property_reads_the_sampled_value(self):
        """In a run of kirimasim, the value before the edge explains each result, and the one at the end of the time never does."""
        folder = os.path.join(SAMPLES, "good", "sampled.ksdb")
        with open(os.path.join(folder, "waves", "sampled.vcd"), encoding="utf-8") as file:
            text = file.read()
        code = re.search(r"\$var reg 1 (\S+) q ", text).group(1)
        changes, time = [], 0
        for line in text[text.index("$enddefinitions"):].splitlines():
            if line.startswith("#"):
                time = int(line[1:])
            elif line[1:] == code:
                changes.append((time, line[0]))

        def value(at, point):
            return [v for t, v in changes if t < at or t == at and point == "end"][-1]

        with open(os.path.join(folder, "events", "attempts.jsonl"), encoding="utf-8") as file:
            results = [r["data"]["result"] for r in map(json.loads, file) if "n" in r]
        with open(os.path.join(folder, "links", "links.jsonl"), encoding="utf-8") as file:
            links = [r["data"] for r in map(json.loads, file) if "n" in r]
        self.assertEqual(len(links), 6)
        for link in links:
            passed = results[int(link["from"]["record"].split("#")[1])] == "pass"
            to = link["to"]
            self.assertEqual(value(int(to["at"]), to["point"]) == "1", passed)
            self.assertEqual(value(int(to["at"]), "end") == "1", not passed)

    def test_a_pause(self):
        """The ends of a span have their value in the waveform, and what lies next to a span has x."""
        folder = os.path.join(SAMPLES, "good", "paused.ksdb")
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as file:
            before, after = json.load(file)["recorded"]
        with open(os.path.join(folder, "waves", "paused.vcd"), encoding="utf-8") as file:
            text = file.read()
        changes, time = [], 0
        for line in text[text.index("$enddefinitions"):].splitlines():
            if line.startswith("#"):
                time = int(line[1:])
            elif line[1:] == "!":
                changes.append((time, line[0]))

        def end(at):
            return [value for time, value in changes if time <= at][-1]

        self.assertEqual([end(int(t)) for t in (before["from"], before["to"], after["from"], after["to"])], ["0", "1", "1", "0"])
        self.assertEqual([end(int(t)) for t in (int(before["to"]) + 1, int(after["from"]) - 1)], ["x", "x"])

    def test_exit_codes(self):
        """Both programs end with the answer, and with 3 when they are called in a wrong way."""
        python = [*PROGRAM, "read"]
        for code, arguments in ((0, ["good/summary.ksdb"]), (1, ["good/interrupted.ksdb"]), (2, ["bad/schema-newer.ksdb"]), (3, []), (3, ["a", "b"])):
            for program in (python, [self.program]):
                with self.subTest(code, program=os.path.basename(program[-1])):
                    done = subprocess.run([*program, *(os.path.join(SAMPLES, a) for a in arguments)], capture_output=True, timeout=20, env=ENVIRONMENT)
                    self.assertEqual(done.returncode, code)

    def test_the_list_of_the_samples(self):
        """samples/README has one row for each sample, with its answer, and for a bad one its code."""
        for name in ("README.md", "README.ja.md"):
            with self.subTest(name), open(os.path.join(SAMPLES, name), encoding="utf-8") as file:
                rows = [[cell.strip().strip("`") for cell in line.split("|")[1:-1]] for line in file if line.startswith("| `")]
                listed = {row[0]: row[2:] for row in rows if row[2] in ("complete", "incomplete", "refused")}
                found = {}
                for folder in ("good", "bad"):
                    for path, lines in self.cases(folder):
                        answer = lines[0].split()[1:]
                        code = [] if folder == "good" else [" ".join(answer[1:]) or lines[1].removeprefix("error ")]
                        found[os.path.basename(path).removesuffix(".ksdb")] = [answer[0], *code]
                self.assertEqual(listed, found)

    def test_the_outputs_in_the_documents(self):
        """Where a document shows what kirima-db read prints, it prints that. Lines left out are marked."""
        shown = 0
        for name in ("README.md", "README.ja.md", os.path.join("docs", "USER_MANUAL.md"), os.path.join("docs", "USER_MANUAL.ja.md")):
            with open(os.path.join(HERE, name), encoding="utf-8") as file:
                text = file.read()
            for sample, output in re.findall(r"```sh\nkirima-db read (samples/\S+)\n```\n(?:\n(?!```).+\n)*\n```text\n(.*?)```", text, re.S):
                with self.subTest(name, sample=sample):
                    printed = iter(reader.read(os.path.join(HERE, sample)))
                    for line in output.splitlines():
                        self.assertTrue(line == "\u2026" or line in printed, line)
                    shown += 1
        self.assertEqual(shown, 4)

    def test_the_programs_in_the_manual(self):
        """The two programs of the manual do what the manual shows, and both readers take the database."""
        command = os.path.join(self.work, "bin", "kirima-db")  # as pip would install it
        os.makedirs(os.path.dirname(command))
        with open(command, "w", encoding="utf-8") as file:
            file.write(f'#!/bin/sh\nexec "{sys.executable}" -m kirima_db "$@"\n')
        os.chmod(command, 0o755)
        installed = {**ENVIRONMENT, "PATH": os.pathsep.join([os.path.dirname(command), os.environ["PATH"]])}
        for name in ("USER_MANUAL.md", "USER_MANUAL.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                text = file.read()
                programs = re.findall(r"```python\n(.*?)```", text, re.S)
                outputs = re.findall(r"```text\n(.*?)```", text, re.S)
                self.assertEqual((len(programs), len(outputs)), (2, 5))  # the first two outputs are those of make and regress: test_make, test_regress
                small = os.path.join(self.work, name + ".small.ksdb")
                force, waveform = (os.path.join("samples", *path) for path in (("good", "assert-force.ksdb"), ("material", "force_bits.vcd")))
                said = []
                for number, (program, arguments) in enumerate(zip(programs, ((force,), (waveform, small)))):
                    path = os.path.join(self.work, f"program{number}.py")
                    with open(path, "w", encoding="utf-8") as out:
                        out.write(program)
                    done = subprocess.run([sys.executable, path, *arguments], cwd=HERE, capture_output=True, encoding="utf-8", timeout=60, env=installed)
                    self.assertEqual((done.returncode, done.stderr), (0, ""))
                    said.append(done.stdout)
                self.assertEqual(said, [outputs[3], ""])
                self.assertEqual("\n".join(reader.read(small)) + "\n", outputs[4])
                self.assertEqual(self.second(small), reader.read(small))

    def test_the_kind_of_the_faq(self):
        """The log with a kind of one's own is read, with one note."""
        for name in ("FAQ.md", "FAQ.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", name), encoding="utf-8") as file:
                log, = re.findall(r"```json\n(.*?)```", file.read(), re.S)
                path = os.path.join(self.work, name + ".ksdb")
                shutil.copytree(os.path.join(SAMPLES, "good", "assert-force.ksdb"), path)
                with open(os.path.join(path, "manifest.json"), encoding="utf-8") as manifest:
                    whole = json.load(manifest)
                whole["parts"].append({"id": "stalls", "role": "stream", "path": "events/stalls.jsonl", "bytes": 0, "sha256": ""})
                whole["streams"].append({"id": "stalls", "kind": "mytool.stall", "version": 1, "axis": "sim", "part": "stalls", "records": 1, "kept": "all"})
                with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as manifest:
                    json.dump(whole, manifest)
                put(path, "events/stalls.jsonl", log.encode())
                lines = reader.read(path)
                self.assertEqual(lines[:2], ["open complete", "note kind-unknown stalls"])
                self.assertIn('record stalls#0 at="1200" to="1450" object=interface["tb","dut","axi"] data={"cycles":25}', lines)
                self.assertEqual(self.second(path), lines)

    def test_the_examples_in_the_text(self):
        for name in ("FORMAT.md", "FORMAT.ja.md"):
            with self.subTest(name), open(os.path.join(HERE, "docs", "spec", name), encoding="utf-8") as file:
                manifest, log = re.findall(r"```json\n(.*?)```", file.read(), re.S)
                path = os.path.join(self.work, name + ".ksdb")
                shutil.copytree(os.path.join(SAMPLES, "good", "assert-force.ksdb", "waves"), os.path.join(path, "waves"))
                os.makedirs(os.path.join(path, "events"))
                with open(os.path.join(path, "events", "attempts.jsonl"), "w", encoding="utf-8", newline="\n") as out:
                    out.write(log)
                whole = json.loads(manifest)
                whole["parts"].append({"id": "attempts", "role": "stream", "path": "events/attempts.jsonl", "bytes": len(log.encode()),
                                       "sha256": hashlib.sha256(log.encode()).hexdigest()})
                whole["streams"] = [{"id": "attempts", "kind": "assert.attempt", "version": 1, "axis": "sim", "part": "attempts", "records": 1, "kept": "some"}]
                with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as out:
                    json.dump(whole, out)
                lines = reader.read(path)
                self.assertEqual((lines[0], len(lines)), ("open complete", 6), lines)
                self.assertEqual(self.second(path), lines)

    def test_every_code_has_a_sample(self):
        """The tables of section 10 name the codes. The samples show each of them, and no other."""
        with open(os.path.join(HERE, "docs", "spec", "FORMAT.md"), encoding="utf-8") as file:
            text = file.read()
        section = text[text.index("\n## 10. "):text.index("\n## 11. ")]
        codes = {c for cell in re.findall(r"^\| (`[^|]*)\|", section, re.M) for c in re.findall(r"`([a-z-]+)`", cell)}
        said = {re.match(r"(?:open refused|error|note) (\S+)", line) for folder in ("good", "bad") for _, lines in self.cases(folder) for line in lines}
        self.assertGreater(len(codes), 30)
        self.assertEqual(codes, {found[1] for found in said if found})

    def test_an_empty_folder(self):
        empty = os.path.join(self.work, "empty.ksdb")
        os.makedirs(empty)
        self.assertEqual(reader.read(empty), ["open refused manifest-missing"])
        self.assertEqual(self.second(empty), ["open refused manifest-missing"])

    def test_names_of_files_that_need_care(self):
        """The name of a file ends no reader, and makes up no line of an answer."""
        path = os.path.join(self.work, "names.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "summary.ksdb"), path)
        os.symlink("loop", os.path.join(path, "loop"))
        notes = ["note file-unlisted loop"]
        for name, shown in ((b"a\nopen complete", "a\\u000aopen complete"), ("\u30e1\u30e2".encode(), "\u30e1\u30e2"), (b"caf\xe9", "caf\\xe9")):
            try:
                with open(os.path.join(os.fsencode(path), name), "wb"):
                    notes.append("note file-unlisted " + shown)
            except OSError:  # macOS takes only names in UTF-8
                self.assertEqual(name, b"caf\xe9")
        lines = reader.read(path)
        self.assertEqual([x for x in lines if x.startswith("note")], sorted(notes, key=str.encode))
        self.assertEqual(self.second(path), lines)

    @unittest.skipIf(os.geteuid() == 0, "root may open every file")
    def test_a_file_that_cannot_be_opened(self):
        """It is said, and does not pass for an empty one."""
        for number, (sample, name, said) in enumerate((
                ("interrupted", "events/attempts.jsonl", "error part-missing attempts"),
                ("interrupted", "events", "error part-missing attempts"),
                ("summary", "manifest.json", "open refused manifest-missing"),
                ("summary", "", "open refused manifest-missing"))):
            with self.subTest(sample, name=name):
                path = os.path.join(self.work, f"shut{number}.ksdb")
                shutil.copytree(os.path.join(SAMPLES, "good", sample + ".ksdb"), path)
                os.chmod(os.path.join(path, name), 0)
                try:
                    lines, other = reader.read(path), self.second(path)
                finally:
                    os.chmod(os.path.join(path, name), 0o700)  # so that it can be removed
                self.assertIn(said, lines)
                self.assertEqual(other, lines)

    def test_a_link_to_a_database(self):
        """It is read as the database that it leads to, a folder or one file. One that leads to itself holds nothing."""
        for name in ("assert-force", "one-file", "itself"):
            with self.subTest(name):
                path, target = os.path.join(self.work, name + ".ksdb"), os.path.join(SAMPLES, "good", name + ".ksdb")
                os.symlink(path if name == "itself" else target, path)
                expected = ["open refused manifest-missing"] if name == "itself" else reader.read(target)
                self.assertEqual(reader.read(path), expected)
                if name != "one-file":
                    self.assertEqual(self.second(path), expected)

    def test_where_a_pointer_leads(self):
        """RFC 6901, in a part that is JSON. What leads to nothing is noted, and so is what is no pointer."""
        path = os.path.join(self.work, "pointer.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "slips.ksdb"), path)
        put(path, "attachments/result.json", json.dumps({"list": [5, {"x": None}], "a/b": 1, "m~n": {"": 2}, "~1": 3, "z": 4}).encode())
        with open(os.path.join(path, "links", "links.jsonl"), encoding="utf-8") as file:
            header = file.readline()
        with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
            manifest = json.load(file)
        next(s for s in manifest["streams"] if s["id"] == "links")["records"] = 1
        manifest["parts"].append({"id": "design", "role": "design", "external": True, "bytes": 1, "sha256": "0" * 64})
        with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
            json.dump(manifest, file)
        for part, pointers, note in (
                ("result", ("", "/list", "/list/0", "/list/1/x", "/a~1b", "/m~0n/", "/~01", "/z"), None),
                ("result", ("/", "/lis", "/list/2", "/list/-", "/list/00", "/list/-1", "/list/0/0", "/list/" + "9" * 5000, "/a/b", "/~1", "/z\0"), "ref-missing"),
                ("result", ("list", "~0", "/~", "/m~n", "/a~2", 0, None, ["list"]), "ref-unknown"),
                ("waves", ("", "/0"), "ref-missing"), ("attempts", ("/stream",), "ref-missing"), ("gone", ("/z",), "ref-missing"), ("gone", ("z",), "ref-unknown"),
                ("design", ("", "/no"), None), ("design", ("no",), "ref-unknown")):
            for pointer in pointers:
                with self.subTest(part, pointer=str(pointer)[:20]):
                    link = {"from": {"part": "result"}, "to": {"part": part, "pointer": pointer}, "relation": "reads", "certainty": "observed", "by": "t"}
                    put(path, "links/links.jsonl", (header + json.dumps({"n": 0, "data": link}) + '\n{"end":1}\n').encode())
                    lines = reader.read(path)
                    self.assertEqual([x for x in lines if x.startswith("note") and x.endswith(" links")], [f"note {note} links"] if note else [])
                    self.assertEqual(self.second(path), lines)

    def test_where_a_line_leads(self):
        """A line of a part is counted from 1, in what gzip holds when the name of the part ends in .gz. The last one may lack its LF."""
        path = os.path.join(self.work, "line.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "scoreboard.ksdb"), path)
        with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
            manifest = json.load(file)
        for id, name in (("packed", "a.txt.gz"), ("broken", "b.txt.gz"), ("empty", "c.txt"), ("whole", "d.txt")):
            manifest["parts"].append({"id": id, "role": "log", "path": "attachments/" + name, "bytes": 0, "sha256": ""})
        manifest["parts"].append({"id": "design", "role": "design", "external": True, "bytes": 1, "sha256": "0" * 64})
        next(s for s in manifest["streams"] if s["id"] == "links")["records"] = 1
        with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
            json.dump(manifest, file)
        for name, raw in (("a.txt.gz", gzip.compress(b"one\ntwo")), ("b.txt.gz", b"one\ntwo\n"), ("c.txt", b""), ("d.txt", b"one\n\nthree\n")):
            put(path, "attachments/" + name, raw)
        with open(os.path.join(path, "links", "links.jsonl"), encoding="utf-8") as file:
            header = file.readline()
        for part, lines, note in (
                ("stdout", (1, 28), None), ("stdout", (29, 2**53 - 1), "ref-missing"), ("stdout", (0, -1, 1.0, "1", None, [1], 2**53), "ref-unknown"),
                ("packed", (1, 2), None), ("packed", (3,), "ref-missing"), ("broken", (1,), "ref-missing"), ("empty", (1,), "ref-missing"),
                ("whole", (3,), None), ("whole", (4,), "ref-missing"), ("messages", (1, 9), None), ("messages", (10,), "ref-missing"),
                ("gone", (1,), "ref-missing"), ("gone", (0,), "ref-unknown"), ("design", (99,), None), ("design", (0,), "ref-unknown")):
            for number in lines:
                for more in ({}, {"pointer": ""}):  # both at once are no form of the format
                    with self.subTest(part, line=str(number), more=more):
                        link = {"from": {"part": "result"}, "to": {"part": part, "line": number, **more}, "relation": "same_as", "certainty": "observed", "by": "t"}
                        put(path, "links/links.jsonl", (header + json.dumps({"n": 0, "data": link}) + '\n{"end":1}\n').encode())
                        said = reader.read(path)
                        expected = "ref-unknown" if more else note
                        self.assertEqual([x for x in said if x.startswith("note")], [f"note {expected} links"] if expected else [])
                        self.assertEqual(self.second(path), said)

    def test_where_a_message_is_printed(self):
        """Section 7: the lines from `line` on, as many as `lines` says, are in the part. That is not looked for in a part that cannot be read."""
        path = os.path.join(self.work, "lines.ksdb")
        for part, line, lines, good in (("text", 1, 1, True), ("text", 3, 1, True), ("text", 1, 3, True), ("text", 2, 3, False), ("text", 4, 1, False), ("text", 2**53 - 1, 2**53 - 1, False),
                                        ("packed", 2, 1, True), ("packed", 2, 2, False), ("gone", 1, 1, False), ("away", 99, 1, True), ("broken", 99, 1, True), ("log", 1, 3, True), ("log", 1, 4, False)):
            with self.subTest(part, line=line, lines=lines):
                db = make_samples.Db()
                for id, raw in (("text", b"one\n\nthree"), ("packed", gzip.compress(b"one\ntwo\n")), ("broken", b"")):
                    db.part(id, "log", "attachments/" + id + (".gz" if id == "packed" else ".txt"), raw)
                db.stream("log", "message", fields=[("printed", "json", 0)], records=[{"data": {"severity": "info", "text": "t", "by": "uvm", "printed": {"part": part, "line": line, "lines": lines}}}])
                db.m["parts"].append({"id": "away", "role": "log", "external": True, "bytes": 1, "sha256": "0" * 64})
                db.seal()
                db.files["attachments/broken.txt"] = b"changed"
                db.write(path)
                said = reader.read(path)
                self.assertEqual("note ref-missing log" in said, not good)
                self.assertEqual(self.second(path), said)

    def test_sources_in_the_manifest(self):
        """Each file once, seen from the root, with its digest; and the name of the state, if there is one."""
        path, digest = os.path.join(self.work, "sources.ksdb"), "0" * 64
        shutil.copytree(os.path.join(SAMPLES, "good", "summary.ksdb"), path)
        with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
            manifest = json.load(file)
        file = {"file": "rtl/a.sv", "sha256": digest}
        for sources, lines in (
                ({"files": []}, []), ({"files": [file], "revision": "a\nb"}, ['revision "a\\u000ab"', f'source "rtl/a.sv" {digest}']),
                ({"files": [file, {**file, "file": "rtl/A.sv", "more": 1}]}, [f'source "rtl/a.sv" {digest}', f'source "rtl/A.sv" {digest}']),
                ({}, None), ([], None), (None, None), ({"files": [file, file]}, None), ({"files": [{"file": "", "sha256": digest}]}, None),
                ({"files": [{"file": "/a.sv", "sha256": digest}]}, None), ({"files": [{"file": "a/../b.sv", "sha256": digest}]}, None),
                ({"files": [{"file": "a.sv", "sha256": "0"}]}, None), ({"files": [{"file": "a.sv"}]}, None), ({"files": ["a.sv"]}, None),
                ({"files": [], "revision": ""}, None), ({"files": [], "revision": 1}, None)):
            with self.subTest(str(sources)):
                with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as out:
                    json.dump({**manifest, "sources": sources}, out)
                said = reader.read(path)
                if lines is None:
                    self.assertEqual(said, ["open refused manifest-field"])
                else:
                    self.assertEqual([x for x in said if x.split()[0] in ("revision", "source")], lines)
                self.assertEqual(self.second(path), said)

    def test_the_members_that_a_kind_asks_for(self):
        """Section 7: a member that is not there gets field-missing, and one with a value of another sort value-unknown, whatever the header says."""
        path, run, lines = os.path.join(self.work, "members.ksdb"), {"run": "0" * 64}, {"part": "log", "line": 1, "lines": 1, "more": 0}
        word, text, bits, count = ("", "other", 5, None), (5.5, None, []), ("", "2", 1, None), ("-1", "00", 5, None)  # values that do not belong there
        for kind, asked, more in (
                ("assert.attempt", {"result": ("pass", word)}, {"expression": ("", text), "antecedents": ([], ()), "antecedents_left_out": (1, ("1", 1.5, None))}),
                ("assert.count", {"result": ("fail", word), "count": ("0", count)}, {}),
                ("force", {"action": ("force", word), "value": ("01xz", bits), "by": ("vpi", word)}, {"after": ("1", bits)}),
                ("message", {"severity": ("fatal", word), "text": ("", text), "by": ("uvm", word)}, {"id": ("", text), "printed": (lines, (
                    None, "log", [], {}, {"part": "log"}, {**lines, "part": 1}, {**lines, "part": None}, {**lines, "line": 0}, {**lines, "line": "1"}, {**lines, "lines": 0}, {**lines, "lines": 1.0},
                    {**lines, "line": 2**53}, {"part": "log", "line": 1}))}),
                ("message.count", {"severity": ("info", word), "by": ("task", word), "count": ("0", count)}, {"id": ("", text)}),
                ("uvm.transaction", {"name": ("", text), "type": ("t", text)}, {"attributes": ([], ())}),
                ("link", {"from": (run, ()), "to": (run, ()), "relation": ("reads", word), "certainty": ("derived", word), "by": ("t", text)}, {})):
            fields = [(name, "json", 1) for name in (*asked, *more)]
            data = {name: good for name, (good, _) in asked.items()}
            cases = [(data, set()), ({**data, **{name: good for name, (good, _) in more.items()}}, set())]
            cases += [({k: v for k, v in data.items() if k != name}, {"field-missing"}) for name in asked]
            cases += [({**data, name: value}, {"value-unknown"}) for name, (_, wrong) in {**asked, **more}.items() for value in wrong]
            for case, notes in cases:
                with self.subTest(kind, data=str(case)):
                    db = make_samples.Db()
                    db.stream("log", kind, [{"data": case}], fields=fields)
                    db.seal().write(path)
                    said = reader.read(path)
                    self.assertEqual({line.split()[1] for line in said if line.startswith("note")}, notes)
                    self.assertEqual(self.second(path), said)

    def test_a_part_has_one_axis(self):
        """An entry of recorded names the axis of its waveform or of its log, and all entries of a part name one."""
        path = os.path.join(self.work, "axes.ksdb")
        sim, other = ({"axis": axis, "from": "0", "to": "9"} for axis in ("sim", "other"))
        for more, recorded, good in (({"axis": "sim"}, [("waves", sim)], True), ({"axis": "sim"}, [("waves", other)], False), ({}, [("waves", other)], True),
                                     ({}, [("waves", sim), ("waves", sim)], True), ({}, [("waves", sim), ("waves", other)], False),
                                     ({}, [("log", sim)], True), ({}, [("log", other)], False), ({}, [("links", sim)], False)):
            with self.subTest(more=more, recorded=str(recorded)):
                db = make_samples.Db()
                db.axis(id="sim", kind="ticks", precision="1ns")
                db.axis(id="other", kind="ticks", precision="1ns")
                db.part("waves", "waveform", "waves/a.vcd", b"", **more)
                db.stream("log", "uvm.transaction", [], axis="sim")
                db.stream("links", "link", [])
                db.m["recorded"] = [{"part": part, **span} for part, span in recorded]
                db.seal().write(path)
                said = reader.read(path)
                self.assertEqual(said[0], "open complete" if good else "open refused manifest-field")
                self.assertEqual(self.second(path), said)

    def test_a_reference_has_one_form(self):
        path, forms = os.path.join(self.work, "forms.ksdb"), {
            "record": "log#0", "part": "log", "signal": ["tb"], "source": {"file": "a.sv", "line": 1}, "run": "0" * 64}
        for one in forms:
            for two in (None, *forms):
                for value in (forms.get(two), None):
                    db = make_samples.Db()
                    db.stream("log", "uvm.transaction", [{"data": {"name": "n", "type": "t"}}])
                    ref = {one: forms[one], "comment": 5, **({two: value} if two not in (None, one) else {})}
                    db.stream("links", "link", [{"data": {"from": ref, "to": ref, "relation": "same_as", "certainty": "derived", "by": "t"}}])
                    db.seal().write(path)
                    said = reader.read(path)
                    with self.subTest(str(ref)):
                        self.assertEqual([line for line in said if line.startswith("note")], [] if two in (None, one) else ["note ref-unknown links"])
                        self.assertEqual(self.second(path), said)

    def test_a_zero_in_a_name(self):
        """A name in JSON may hold U+0000, and does not end there."""
        path = os.path.join(self.work, "zero.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "assert-force.ksdb"), path)
        for name, answer in (("a\0b", "open complete"), ("a", "open incomplete")):
            log = [{"stream": "attempts", "kind": "assert.attempt", "version": 1, "axis": "sim", "fields": [{"name": "a\0b", "type": "int"}]},
                   *({"n": n, "at": "1", "data": {name: n}} for n in (0, 1)), {"end": 2}]
            put(path, "events/attempts.jsonl", "".join(json.dumps(line) + "\n" for line in log).encode())
            lines = reader.read(path)
            self.assertEqual(lines[0], answer)
            self.assertEqual(self.second(path), lines)

    def test_what_is_gzip(self):
        """RFC 1952 as zlib reads it, for both readers."""
        name = "events/transactions.jsonl.gz"
        with open(os.path.join(SAMPLES, "good", "uvm.ksdb", name), "rb") as file:
            raw = file.read()
        plain = gzip.decompress(raw)
        self.assertEqual(raw[3], 0)
        for what, good, changed in (
                ("a name in the header", True, raw[:3] + b"\x08" + raw[4:10] + b"x\0" + raw[10:]),
                ("two members", True, gzip.compress(plain[:300]) + gzip.compress(plain[300:])),
                ("zeros at the end", True, raw + bytes(9)),
                ("something else at the end", False, raw + b"x"),
                ("only zeros", False, bytes(9)),
                ("a reserved flag", False, raw[:3] + b"\x20" + raw[4:]),
                ("a wrong sum of the header", False, raw[:3] + b"\x02" + raw[4:10] + bytes(2) + raw[10:]),
                ("a wrong sum of the data", False, raw[:-8] + bytes(4) + raw[-4:]),
                ("a cut end", False, raw[:-1])):
            with self.subTest(what):
                path = os.path.join(self.work, "gzip.ksdb")
                shutil.rmtree(path, ignore_errors=True)
                shutil.copytree(os.path.join(SAMPLES, "good", "uvm.ksdb"), path)
                put(path, name, changed)
                lines = reader.read(path)
                self.assertEqual("error log-gzip transactions" not in lines, good)
                self.assertEqual(self.second(path), lines)

    def test_archives(self):
        """Stored and deflate are read. In whatever way an archive is packed and damaged, there is an answer."""
        rng, path = random.Random(SEED), os.path.join(self.work, "damaged.ksdb")
        with zipfile.ZipFile(os.path.join(SAMPLES, "good", "one-file.ksdb")) as archive:
            files = [(entry.filename, archive.read(entry)) for entry in archive.infolist()]
        for way in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
            packed = io.BytesIO()
            with zipfile.ZipFile(packed, "w") as archive:
                for name, raw in files:
                    archive.writestr(zipfile.ZipInfo(name), raw, way)
            with open(path, "wb") as file:
                file.write(packed.getvalue())
            known = way in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            self.assertEqual(reader.read(path)[0], "open complete" if known else "open refused archive")
            for _ in range(200):
                raw = bytearray(packed.getvalue())
                raw[rng.randrange(len(raw))] ^= 1 << rng.randrange(8)
                with open(path, "wb") as file:
                    file.write(raw)
                self.assertRegex(reader.read(path)[0], r"^open (complete|incomplete|refused [a-z-]+)$")

    def test_a_symbolic_link_is_not_followed(self):
        path = os.path.join(self.work, "link.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "summary.ksdb"), path)
        result = os.path.join(path, "attachments", "result.json")
        os.rename(result, os.path.join(self.work, "elsewhere.json"))
        os.symlink(os.path.join(self.work, "elsewhere.json"), result)
        self.assertIn("error part-missing result", reader.read(path))
        self.assertEqual(self.second(path), reader.read(path))

    def test_antecedent_times_follow_from_the_waveform(self):
        """`start ##[1:4] req`, worked out again from the values before each edge of clk."""
        folder = os.path.join(SAMPLES, "good", "antecedent.ksdb")
        with open(os.path.join(folder, "waves", "antecedent.vcd"), encoding="utf-8") as file:
            text = file.read()
        names = {code: name for code, name in re.findall(r"\$var \w+ 1 (\S+) (\w+) ", text)}
        now, before, edges, time = {}, {}, [], 0
        for line in text[text.index("$enddefinitions"):].splitlines():
            if line.startswith("#"):
                time, before = int(line[1:]), dict(now)
            elif line[1:] in names:
                name = names[line[1:]]
                if name == "clk" and line[0] == "1":
                    edges.append((time, before))
                now[name] = line[0]
        self.assertGreater(len(edges), 10)
        expected = {}
        for i, (begin, values) in enumerate(edges):
            ends = [edges[i + n][0] for n in range(1, 5) if i + n < len(edges) and edges[i + n][1]["req"] == "1"]
            expected[str(begin)] = [{"implication": 0, "at": str(t)} for t in ends] if values["start"] == "1" else []
        with open(os.path.join(folder, "events", "attempts.jsonl"), encoding="utf-8") as file:
            records = [r for r in map(json.loads, file) if "n" in r]
        self.assertEqual({r["at"]: r["data"]["antecedents"] for r in records}, {r["at"]: expected[r["at"]] for r in records})
        failed = next(r for r in records if r["data"]["result"] == "fail")
        self.assertEqual([m["at"] for m in failed["data"]["antecedents"]], ["25", "45"])

    def test_each_member_with_a_value_of_each_type(self):
        """In every object of the format, a member that is left out, or null, or of another type, whether it belongs there or not:
        the two readers say the same."""
        found, members = {}, {}
        for path, lines in self.cases("good"):
            if lines[0] != "open complete" or not os.path.isdir(path):
                continue
            for name in ["manifest.json"] + [f for f in files_of(path) if f.endswith(".jsonl")]:
                with open(os.path.join(path, name), encoding="utf-8") as file:
                    texts = [file.read()] if name == "manifest.json" else file.read().split("\n")[:-1]
                kind = json.loads(texts[0]).get("kind", "")
                for number, text in enumerate(texts):
                    line = json.loads(text)
                    sort = next((key for key in ("n", "def", "end") if key in line), "manifest" if name == "manifest.json" else "header")
                    for at, (place, value) in enumerate(objects(line)):
                        place = (sort, kind if sort in ("n", "header") else "", place)
                        members.setdefault(place[::2], set()).update(value)
                        found.setdefault((place, tuple(sorted(value))), (path, name, texts, number, at))
        path, count = os.path.join(self.work, "typed.ksdb"), 0
        for (place, _), (source, name, texts, number, at) in found.items():
            shutil.rmtree(path, ignore_errors=True)
            shutil.copytree(source, path)
            for member in sorted(members[place[::2]]):
                for value in (None, True, "left out"):
                    line = json.loads(texts[number])
                    holder = next(value for i, (_, value) in enumerate(objects(line)) if i == at)
                    holder[member] = value
                    if value == "left out":
                        del holder[member]
                    changed = [*texts[:number], json.dumps(line, ensure_ascii=False), *texts[number + 1:]]
                    put(path, name, ("\n".join(changed) + "\n").encode())
                    count += 1
                    self.assertEqual(self.second(path), reader.read(path), f"{source} {name}:{number + 1} {place} {member}: {value!r}")
            if name != "manifest.json":  # as it was, for the next one
                put(path, name, ("\n".join(texts) + "\n").encode())
        self.assertGreater(count, 1000)

    def test_changed_databases_read_the_same(self):
        """Small changes to the text, with the digests made right again: the two readers say the same."""
        rng, seen = random.Random(SEED), {}
        pieces = [b'"', b"{", b"}", b"[", b"]", b",", b":", b"\n", b"0", b"-1", b"1.5", b"1e3", b"9007199254740992", b"null", b"true", b'""',
                  b'"sim"', b'"at":', b'"to":', b'"n":', b'"def":', b'"end":', b'"told":', b'"point":', b'"range":', b"\\u0000", b"\\ud800", b"\xff", b" ", b"-0", b"/", b"..", b"#"]
        names = ["axes", "newer", "slips", "assert-force", "interrupted", "sampled", "force-bits", "antecedent", "uvm", "paused", "scoreboard", "printed", "printed-fixed"]
        for turn in range(CHANGES):
            source = os.path.join(SAMPLES, "good", rng.choice(names) + ".ksdb")
            path = os.path.join(self.work, "changed.ksdb")
            shutil.rmtree(path, ignore_errors=True)
            shutil.copytree(source, path)
            target = rng.choice([f for f in files_of(path) if f.endswith((".jsonl", ".jsonl.gz"))] + ["manifest.json"])
            with open(os.path.join(path, target), "rb") as file:
                raw = file.read()
            raw = gzip.decompress(raw) if target.endswith(".gz") else raw
            raw = change_text(rng, raw, pieces) if turn % 3 == 0 else change_value(rng, raw, target == "manifest.json")
            put(path, target, gzip.compress(raw, 1) if target.endswith(".gz") else raw)
            lines = reader.read(path)
            code = " ".join(lines[0].split()[1:]) + " " + " ".join(sorted({x.split()[1] for x in lines if x.startswith("error")}))
            seen[code] = seen.get(code, 0) + 1
            if self.second(path) != lines:
                kept = os.path.join(tempfile.gettempdir(), "ksdb-differs.ksdb")
                shutil.rmtree(kept, ignore_errors=True)
                shutil.copytree(path, kept)
                self.fail(f"turn {turn}: the readers differ on {kept}\n{lines[:4]}\n{self.second(path)[:4]}")
        if os.environ.get("KSDB_COUNTS"):
            print(json.dumps(seen, indent=1, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
