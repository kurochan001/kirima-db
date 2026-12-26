# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Makes the run databases of a regression of kirimasim-regress (docs/USER_MANUAL.md, "Make the databases of a regression").

kirimasim-regress gives each attempt a folder of its own and a line in results.jsonl (its docs/PLAN.md, "Outputs of a regression").
From that line come the folder and whether the attempt passed. All else comes from what kirimasim left in the folder.
"""
import os
import re
import secrets
import shutil

from kirima_db import printed, sources
from kirima_db.events import Line, Section, many, plain
from kirima_db.make import RESULT, Maker, Origin, Wrong, json_of
from kirima_db.reader import parse, text_of

ROWS, HEAD = "kirimasim-regress.results/1", "kirimasim-regress.regression/1"
OUT = "out"  # the folder in that of an attempt into which a runner script writes
NAME_IT = "--log names the log of the simulator in the folder of an attempt, such as out/run.log"


def by_number(names):
    """To sort names with numbers in them: attempt-2 comes before attempt-10."""
    return [[int(part) if i % 2 else part for i, part in enumerate(re.split(r"([0-9]+)", name))] for name in names]


class Regression:
    def __init__(self, folder, out, log=None, sources=None, root=None, keep="auto"):
        self.folder, self.out, self.log, self.sources, self.root, self.keep = folder, out, log.split("/") if log else [], sources, root, keep
        self.no_log = f"{log} is not there" if log else f"the attempt has several runs, and nothing says where their logs are. {NAME_IT}"
        self.doubt = (f"{log} is not there. output.log is what a runner script printed, and nothing in it tells of kirimasim" if log else
                      f"it is output.log, which a runner script printed, and nothing in it tells of kirimasim. {NAME_IT}")
        self.then, self.said, self.made, self.count = "", {}, [], dict.fromkeys(("attempts", "failed", "databases", "waves", "lost"), 0)
        self.reruns = {}  # of a test and a seed, the attempt whose database has a waveform

    def run(self):
        """The exit code, a line for each database, and what is to be said of the rest."""
        new = os.path.join(os.path.dirname(os.path.abspath(self.out)), f"{os.path.basename(os.path.normpath(self.out))}.{secrets.token_hex(4)}")
        try:
            if os.path.lexists(self.out):
                raise Wrong(f"{self.out} is there already. Nothing is written over")
            attempts = sorted(self.attempts(), key=lambda attempt: (attempt[1].get("wave") is not True, *by_number(attempt[0])))  # the reruns first
            self.head()
            try:
                taken = sources.after(self.sources) if self.sources else None
            except ValueError as why:
                raise Wrong(f"{self.sources}: {why}") from None
            os.makedirs(new)
            for names, row in attempts:
                self.attempt(names, row, new, taken)
            if not self.made and not self.count["lost"]:
                raise Wrong(f"no run of kirimasim is in the {many(len(attempts), 'attempt')} of {self.folder}. No database was written")
            if os.path.lexists(self.out):
                raise Wrong(f"{self.out} was written by somebody else in the meantime. Nothing is written over")
            if self.made:
                os.rename(new, self.out)
        except Wrong as why:
            return self.wrong(str(why))
        except OSError as why:
            return self.wrong(f"{why.filename or self.out}: {why.strerror}. No database was written")
        finally:
            shutil.rmtree(new, ignore_errors=True)
        c = self.count
        self.made.sort(key=lambda line: by_number(line.said["path"].split(os.sep)))
        self.made.append(Line(f"regression {many(c['attempts'], 'attempt')}, {c['failed']} failed: {many(c['databases'], 'database')}, {c['waves']} with waves", "regression", **c))
        remarks = [self.line(*said, names) for said, names in self.said.items()]
        whole = all(line.said["line"] == "note" for line in remarks)
        return 2 if c["lost"] else 0 if whole else 1, Section("made", lines=self.made), Section("remarks", lines=remarks)

    # -- what is said ---------------------------------------------------------
    @staticmethod
    def wrong(why):
        return 2, Section("made"), Section("remarks", lines=[Line(plain(f"error {why}"), "error", text=why)])

    def remark(self, word, what, text, name=None):
        self.said.setdefault((word, what, text), []).append(name)

    @staticmethod
    def line(word, what, text, names):
        """What holds for several attempts is said once, with the first of them and how many more there are."""
        of = f"{names[0]}{f' and {len(names) - 1} more' if len(names) > 1 else ''}" if names[0] else ""
        about = " of ".join(filter(None, (what, of)))
        return Line(plain(f"{word} " + (f"{about}: " if about else "") + text), word, **({"what": what} if what else {}), text=text, attempts=[name for name in names if name])

    # -- the regression -------------------------------------------------------
    def attempts(self):
        """The folder of each attempt that was started, as its names from the regression on, and its line in results.jsonl."""
        path = os.path.join(self.folder, "results.jsonl")
        if not os.path.isfile(path):
            raise Wrong(f"{self.folder} has no results.jsonl. The folder is the one that kirimasim-regress wrote with --out")
        with open(path, "rb") as file:
            *lines, rest = file.read().split(b"\n")
        if rest:
            self.remark("without", "the last line of results.jsonl", "it was not written to its end")
        for number, line in enumerate(lines, 1):
            try:
                row = parse(line)
            except ValueError:
                raise Wrong(f"line {number} of {path} is not JSON") from None
            if not isinstance(row, dict) or row.get("schema") != ROWS:
                raise Wrong(f"line {number} of {path} does not have the schema {ROWS}")
            if row.get("kind") != "test" or row.get("directory") is None:  # a build, or a test that was not started
                continue
            names = row["directory"].split("/") if isinstance(row["directory"], str) else []
            if len(names) < 2 or any(name in ("", ".", "..") or "\0" in name for name in names):
                raise Wrong(f"line {number} of {path} names no folder of an attempt")
            yield names, row

    def head(self):
        """Where the regression took place: its own folder, which may lie elsewhere now, and the root of the plan."""
        path = os.path.join(self.folder, "regression.json")
        head = json_of(path, HEAD)[1] if os.path.isfile(path) else {}
        places = head.get("places") if isinstance(head.get("places"), dict) else {}
        then, root = (places.get(key) if isinstance(places.get(key), str) else None for key in (OUT, "root"))
        self.then, self.root = os.path.normpath(then) if then else "", self.root or root
        if head.get("finished") is not True:
            self.remark("note", None, "the regression did not come to its end. An attempt that was cut short may not be in results.jsonl")

    # -- an attempt -----------------------------------------------------------
    def attempt(self, names, row, new, taken):
        """The databases of an attempt. One that kirimasim-regress calls anything but `pass` failed: an error, a time limit, or an interrupt."""
        here, was = os.path.join(self.folder, *names), os.path.join(self.then or self.folder, *names)
        shown, result = names[1:] if names[0] == "runs" else names, row.get("class")
        failed, says = result != "pass", f"kirimasim-regress says {result if isinstance(result, str) else text_of(result)}"
        self.count["attempts"] += 1
        self.count["failed"] += failed
        if not os.path.isdir(here):
            self.count["lost"] += 1
            return self.remark("without", None, "its folder is not there", "/".join(shown))
        runs = self.runs(here, was, row.get("command"))
        if not runs:
            self.remark("without" if failed else "note", None, "no run of kirimasim is in its folder", "/".join(shown))
        if len(runs) > 1:
            says += f" of the attempt, which has {len(runs)} runs"
        for name, found, log, folder in runs:
            without = []
            try:
                found = found and json_of(found, RESULT) and found
            except Wrong as why:  # kirimasim may have been stopped while it wrote
                found, without = None, [("result", str(why))]
            if not found and not log:
                self.count["lost"] += 1
                self.remark("without", None, "neither a result that can be read nor a log is in its folder", "/".join(shown))
                continue
            if failed and not log:
                without.append(("log", self.no_log if name or self.log else "output.log is not there"))
            notes = [f"{again} is another run of this test with this seed, and has a waveform" for again in [self.reruns.get(tuple(shown[:-1]))] if failed and again not in (None, shown[-1])]
            origin = Origin(folder, here, (self.then, self.folder), failed, says, without, notes, "" if folder == was else self.doubt)
            path = os.path.join(new, *shown[:-1], f"{shown[-1]}{f'.{name}' if name else ''}.ksdb")
            code, made, remarks = Maker(path, found, log, taken, None, self.root, self.keep, not failed, origin).run()
            label = "/".join(shown) + (f".{name}" if name else "")
            for line in remarks:
                self.remark(line.said["line"], line.said.get("what"), line.said["text"].replace(new, self.out), label)
            if code == 2:
                self.count["lost"] += 1
                continue
            keep, why = made[0].said["keep"], made[0].said["why"]
            waves = any(line.said["line"] == "part" and line.said["id"].startswith("waves") for line in made)
            path = os.path.join(self.out, os.path.relpath(path, new))
            self.count["databases"] += 1
            self.count["waves"] += waves
            if waves:
                self.reruns.setdefault(tuple(shown[:-1]), shown[-1])
            self.made.append(Line(plain(f"made {path}, keep {keep}{', with waves' if waves else ''}: {why}"), "made", path=path, keep=keep, waves=waves, why=why))

    def runs(self, here, was, command):
        """The runs of kirimasim in the folder of an attempt. Of each: a name if there may be several, its result, its log, and the folder from which it names files."""
        inside = os.path.realpath(here) + os.sep

        def there(*names):
            """A file in this folder. A link that leads out of it is none: the regression may come from somebody else."""
            path = os.path.join(here, *names)
            return path if os.path.isfile(path) and os.path.realpath(path).startswith(inside) else None

        printed_, root = there("output.log"), self.root or os.curdir
        if there("result.json") or isinstance(command, list) and f"--result={os.path.join(was, 'result.json')}" in command:
            return [(None, there("result.json"), printed_, was)]  # kirimasim-regress started it there itself
        log = there(*self.log) if self.log else None
        if there(OUT, "result.json") or log:
            return [(None, there(OUT, "result.json"), log or printed_, root)]
        found, inner = [], self.log[1:] or self.log if self.log[:1] == [OUT] else self.log  # a runner may start several, each in a folder of its own
        for name in sorted(os.listdir(os.path.join(here, OUT))) if os.path.isdir(os.path.join(here, OUT)) else ():
            result, log = there(OUT, name, "result.json"), there(OUT, name, *inner) if inner else None
            if result or log:
                found.append((name, result, log, root))
        if not found and printed_:
            with open(printed_, "rb") as file:
                found = [(None, None, printed_, root)] if printed.by_kirimasim(file) else []  # it was stopped before it wrote its result
        return found
