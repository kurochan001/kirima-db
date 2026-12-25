# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The samples, read by two readers. Needs a C++20 compiler (CXX, or c++) and zlib."""
import filecmp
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

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import make_samples  # noqa: E402
import read_ksdb  # noqa: E402

SAMPLES = os.path.join(HERE, "samples")
CHANGES = int(os.environ.get("KSDB_CHANGES", "3000"))


def files_of(folder):
    return sorted(os.path.relpath(os.path.join(r, f), folder) for r, _, fs in os.walk(folder) for f in fs)


VALUES = [None, True, False, 0, 1, -1, 2, 3, 7, 1.5, -0.0, 2**53 - 1, 2**53, -(2**53), 10**30, "", "0", "1", "00", "-1", "325", "18446744073709551615",
          "18446744073709551616", "1ns", "2ns", "100fs", "sim", "formal", "steps", "result", "waves", "links", "open", "closed", "all", "ticks",
          "seconds", "link", "force", "sampled", "end", "posedge", "a.b", "a..b", "A", "a/b", "/a", "a/../b", "tb", "01xz", "\u0000", "é", [], {}, [""], ["tb"], [0.5, 1], [1, 0.5], [3, 0], [1, 2, 3],
          {"record": "forces#0"}, {"record": "forces#00"}, {"part": "result"}, {"signal": []}, {"signal": ["tb"], "axis": "sim", "at": "5"}, {"signal": ["tb"], "axis": "sim", "at": "5", "point": "end"},
          {"signal": ["tb"], "axis": "formal", "at": 5}, {"path": ["tb"], "edge": "posedge"}, {"file": "a", "line": 0}]


def places(value, found):
    """Each (holder, key) in a JSON value."""
    for key in list(value) if isinstance(value, dict) else range(len(value)) if isinstance(value, list) else ():
        found.append((value, key))
        places(value[key], found)
    return found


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
        holder[rng.choice(("at", "to", "n", "def", "end", "object", "source", "axis", "path", "told", "range", "point", "clock"))] = rng.choice(VALUES)
    else:
        holder[key] = rng.choice(VALUES)
    lines[at] = json.dumps(value, ensure_ascii=False).encode()
    return b"\n".join(lines)


class Samples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.work = cls.temporary.name
        cls.program = os.path.join(cls.work, "ksdb_dump")
        source = os.path.join(HERE, "tools", "reader_cpp", "ksdb_dump.cpp")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-O2", "-Wall", "-Wextra", source, "-lz", "-o", cls.program], check=True)

    def second(self, path):
        done = subprocess.run([self.program, path], capture_output=True, timeout=20)
        self.assertIn(done.returncode, (0, 1, 2), done.stderr)
        return done.stdout.decode().splitlines()

    def cases(self, folder):
        for name in sorted(os.listdir(os.path.join(SAMPLES, folder))):
            if name.endswith(".expected"):
                path = os.path.join(SAMPLES, folder, name.removesuffix(".expected") + ".ksdb")
                with open(os.path.join(SAMPLES, folder, name), encoding="utf-8") as file:
                    yield path, file.read().splitlines()

    def test_the_samples_are_what_the_program_makes(self):
        made = os.path.join(self.work, "made")
        make_samples.make(made)
        for folder in ("good", "bad"):
            mine, theirs = os.path.join(made, folder), os.path.join(SAMPLES, folder)
            self.assertEqual(files_of(mine), files_of(theirs))
            self.assertEqual(filecmp.cmpfiles(mine, theirs, files_of(mine), shallow=False)[1:], ([], []))

    def test_good(self):
        for path, expected in self.cases("good"):
            with self.subTest(os.path.basename(path)):
                self.assertEqual(read_ksdb.read(path), expected)
                if os.path.isdir(path):
                    self.assertEqual(self.second(path), expected)

    def test_bad(self):
        """Nothing that cannot be read passes for something that is empty."""
        for path, expected in self.cases("bad"):
            with self.subTest(os.path.basename(path)):
                lines = read_ksdb.read(path)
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
                lines = read_ksdb.read(path)
                self.assertEqual((lines[0], len(lines)), ("open complete", 5), lines)
                self.assertEqual(self.second(path), lines)

    def test_a_folder_without_a_manifest(self):
        empty = os.path.join(self.work, "empty.ksdb")
        os.makedirs(empty)
        self.assertEqual(read_ksdb.read(empty), ["open refused manifest-missing"])
        self.assertEqual(self.second(empty), ["open refused manifest-missing"])

    def test_a_symbolic_link_is_not_followed(self):
        path = os.path.join(self.work, "link.ksdb")
        shutil.copytree(os.path.join(SAMPLES, "good", "summary.ksdb"), path)
        result = os.path.join(path, "attachments", "result.json")
        os.rename(result, os.path.join(self.work, "elsewhere.json"))
        os.symlink(os.path.join(self.work, "elsewhere.json"), result)
        self.assertIn("error part-missing result", read_ksdb.read(path))
        self.assertEqual(self.second(path), read_ksdb.read(path))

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

    def test_changed_databases_read_the_same(self):
        """Small changes to the text, with the digests made right again: the two readers say the same."""
        rng, seen = random.Random(1), {}
        pieces = [b'"', b"{", b"}", b"[", b"]", b",", b":", b"\n", b"0", b"-1", b"1.5", b"1e3", b"9007199254740992", b"null", b"true", b'""',
                  b'"sim"', b'"at":', b'"to":', b'"n":', b'"def":', b'"end":', b'"told":', b'"point":', b'"range":', b"\\u0000", b"\\ud800", b"\xff", b" ", b"-0", b"/", b"..", b"#"]
        names = ["axes", "newer", "assert-force", "interrupted", "sampled", "force-bits", "antecedent"]
        for turn in range(CHANGES):
            source = os.path.join(SAMPLES, "good", rng.choice(names) + ".ksdb")
            path = os.path.join(self.work, "changed.ksdb")
            shutil.rmtree(path, ignore_errors=True)
            shutil.copytree(source, path)
            target = rng.choice([f for f in files_of(path) if f.endswith(".jsonl")] + ["manifest.json"])
            with open(os.path.join(path, target), "rb") as file:
                raw = file.read()
            raw = change_text(rng, raw, pieces) if turn % 3 == 0 else change_value(rng, raw, target == "manifest.json")
            with open(os.path.join(path, target), "wb") as file:
                file.write(raw)
            if target != "manifest.json":
                with open(os.path.join(path, "manifest.json"), encoding="utf-8") as file:
                    manifest = json.load(file)
                for part in manifest["parts"]:
                    if part.get("path") == target and "sha256" in part:
                        part.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
                with open(os.path.join(path, "manifest.json"), "w", encoding="utf-8") as file:
                    json.dump(manifest, file)
            lines = read_ksdb.read(path)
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
