# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Makes a run database from the files that one run of kirimasim left (docs/USER_MANUAL.md, "Make a database of a run").

It starts nothing and changes none of these files. A file goes in when it can be told that it belongs to the run, and the messages
of the log are counted. What could not be told, or was left out, is said, and the database keeps it too.
"""
import json
import os
import re

from kirima_db import archive, printed, recorder, sources, spans
from kirima_db.events import MADE, Line, Section, many, plain
from kirima_db.printed import integer
from kirima_db.reader import DIGEST, parse, text_of
from kirima_db.writer import Writer

RESULT, DESIGN = "kirimasim.result/1", "kirimasim.introspect/1"
KEEP = ("auto", "summary", "failure", "all")
LARGEST = 1 << 30  # bytes of a waveform
BEGINS = {"waveform": re.compile(rb"\0\0\0\0\0\0\0\x01\x49|\s*\$"),  # how the files of kirimasim begin: FST and VCD,
          "coverage": re.compile(rb'\s*\{\s*"schema"\s*:\s*"kirimasim\.coverage/')}
FEW = 10  # source files at most of which it is said that they were left out
AXIS = "sim"
FIELDS = {kind: [{"name": name, "type": type, **({"optional": True} if name in ("id", "printed") else {})} for name, type in fields] for kind, fields in {
    "message": [("severity", "text"), ("text", "text"), ("by", "text"), ("id", "text"), ("printed", "json")],
    "message.count": [("severity", "text"), ("by", "text"), ("count", "uint"), ("id", "text")]}.items()}


class Wrong(Exception):
    """Why no database is written."""


def json_of(path, schema):
    """A JSON file of kirimasim, as its bytes and its value."""
    with open(path, "rb") as file:
        raw = file.read()
    try:
        value = parse(raw)
    except ValueError:
        raise Wrong(f"{path} is not JSON") from None
    if not isinstance(value, dict) or value.get("schema") != schema:
        raise Wrong(f"{path} does not have the schema {schema}")
    return raw, value


class Origin:
    """Where a run took place, and what is known of it besides its files. A regression says more of it than the caller of kirima-db make."""

    def __init__(self, folder=os.curdir, own=None, moved=("", ""), failed=None, why="", without=(), notes=(), doubt=""):
        self.folder = folder  # from which the run names files
        self.own = own and os.path.realpath(own)  # a folder that was made for this run alone: what lies in it belongs to the run
        self.moved = moved  # a folder as it was called then, and as it is called now
        self.failed, self.why = failed, why  # whether the run failed, if somebody says so, and who does
        self.without, self.notes = without, notes  # what is left out before anything is read, with why, and what else is to be said
        self.doubt = doubt  # why the log may not be that of the simulator, when nothing in it tells

    def path(self, name):
        """The path of a file that the run names, as it was then."""
        return os.path.normpath(os.path.join(self.folder, name))

    def here(self, name):
        """Where such a file lies now."""
        path, (then, now) = self.path(name), self.moved
        return now + path[len(then):] if then and (path + os.sep).startswith(then + os.sep) else path

    def owns(self, path):
        return self.own is not None and os.path.realpath(path).startswith(self.own + os.sep)


class Maker:
    def __init__(self, path, result=None, log=None, sources=None, design=None, root=None, keep="auto", one_file=False, origin=None, events=None):
        self.events = events
        self.path, self.result_path, self.log_path, self.sources, self.design = path, result, log, sources, design
        self.root, self.keep, self.one_file, self.origin = root or os.curdir, keep, one_file, origin or Origin()
        self.out, self.remarks, self.whole = [], [], True

    def run(self):
        """The exit code, what went into the database, and what is to be said of the rest."""
        try:
            if os.path.lexists(self.path):
                raise Wrong(f"{self.path} is there already. Nothing is written over")
            raw, self.result = json_of(self.result_path, RESULT) if self.result_path else (b"", {})
            design = json_of(self.design, DESIGN)[0] if self.design else b""
            self.db = Writer(self.path, "all")
            try:
                self.fill(raw, design)
                try:
                    written = self.db.close(self.one_file)
                except archive.TooLarge as why:
                    if not self.origin.own:
                        raise Wrong(str(why)) from None
                    self.remark("note", "the database exceeds the one-file limits and was kept as a folder")
                    written = self.db.close()
                if not written:
                    raise Wrong(f"{self.path} was written by somebody else in the meantime. Nothing is written over")
                self.say("manifest", self.db.digest, digest=self.db.digest)
            finally:
                self.db.drop()
        except Wrong as why:
            self.out, self.remarks = [], []
            self.remark("error", str(why))
        except OSError as why:
            self.out, self.remarks = [], []
            self.remark("error", f"{why.filename or self.path}: {why.strerror}. No database was written")
        return 0 if self.whole else 1 if self.out else 2, Section("made", lines=self.out), Section("remarks", lines=self.remarks)

    # -- what is said ---------------------------------------------------------
    def say(self, word, text, /, **said):
        self.out.append(Line(plain(f"{word} {text}"), word, **said))

    def remark(self, word, text, what=None):
        """`without` for something that is left out, `unproven` for something that goes in and could not be compared, and `note` for the rest."""
        self.whole = self.whole and word == "note"
        self.remarks.append(Line(plain(f"{word} " + (f"{what}: " if what else "") + text), word, **({"what": what} if what else {}), text=text))

    def without(self, what, why):
        self.remark("without", why, what)

    def unproven(self, what, why):
        self.remark("unproven", why, what)

    # -- all of it ------------------------------------------------------------
    def fill(self, raw, design):
        db = self.db
        self.last, precision = printed.end_of(self.result)
        if precision:
            db.m["axes"].append({"id": AXIS, "kind": "ticks", "precision": precision})
        for what, why in self.origin.without:
            self.without(what, why)
        for text in self.origin.notes:
            self.remark("note", text)
        log = self.read_log() if self.log_path else None
        keep, why = self.decide(log)
        db.m["keep"] = keep
        self.say("made", f"{self.path}, keep {keep}: {why}", path=self.path, keep=keep, why=why)
        if raw:
            self.part("result", "result", "attachments/result.json", *db.write("attachments/result.json", raw))
        for id, name, digest in self.files("coverage"):
            self.attach(id, "coverage", "attachments", name, digest)
        if design:
            self.part("design", "design", "design/design.json", *db.write("design/design.json", design))
        for id, name, digest in self.files("waveforms") if keep != "summary" else ():
            if path := self.attach(id, "waveform", "waves", name, digest):
                self.span(id, path, precision)
        if log:
            self.messages(log, keep)
        if self.events:
            try:
                recorder.read(self, self.events, precision, AXIS)
            except ValueError as why:
                raise Wrong(f"invalid recording: {why}") from None
        if self.sources:
            self.ran()
        if self.remarks:  # for who gets the database and nothing else
            said = json.dumps({"schema": MADE, "remarks": [line.said for line in self.remarks]}, ensure_ascii=False, indent=1) + "\n"
            self.part("make", "attachment", "attachments/make.json", *db.write("attachments/make.json", said.encode()))

    def part(self, id, role, path, digest, size, **more):
        self.db.part(id, role, path, digest, size, **more)
        self.say("part", f"{id} {path or 'external'}", id=id, path=path)

    def decide(self, log):
        """What to keep, and why. Whether the run failed is for kirimasim-regress to say: this decides what is worth keeping."""
        if self.keep != "auto":
            return self.keep, "it was asked for"
        code, said = self.result.get("exit_code"), self.origin.why
        if self.origin.failed is False:
            return "summary", said
        for failed, why in ((not self.result, "no result says that the run came to its end"), (integer(code) != 0, f"the exit code is {text_of(code)}"),
                            ("first_error" in self.result, "the result has a first error"),
                            (log and any(m.severity in ("error", "fatal") for m in log.messages), "a message is an error or a fatal")):
            if failed:
                return "failure", f"{said}, and {why}" if said else why
        return ("failure", said) if self.origin.failed else ("summary", "nothing says that the run failed")

    # -- the files that the result names --------------------------------------
    def files(self, kind):
        """The files of a kind: an id, the name, and the digest or None."""
        files, id = self.result.get("files"), {"waveforms": "waves"}.get(kind, kind)
        names, digests = (files.get(key) if isinstance(files, dict) and isinstance(files.get(key), list) else [] for key in (kind, kind + "_sha256"))
        for i, name in enumerate(names):
            if isinstance(name, str) and name and "\0" not in name:
                digest = digests[i] if i < len(digests) and isinstance(digests[i], str) and DIGEST.match(digests[i]) else None
                yield id + (str(i + 1) if i else ""), name, digest

    def attach(self, id, role, folder, name, digest):
        """Puts such a file into the database, and gives its path there. It belongs to the run when it has the digest that the result gives.
        Where there is none, it must not be newer than the result, which kirimasim writes last, and it must begin as such a file does:
        a result can name any file of this machine, and what it names may be handed on with the database."""
        beside, why = os.path.join(os.path.dirname(self.result_path), name), f"{text_of(name)}, which the result names, is not there"
        for place in dict.fromkeys((self.origin.here(name), os.path.normpath(beside))):
            if not os.path.isfile(place):
                continue
            size, sure = os.path.getsize(place), digest is not None or self.origin.owns(place)
            with open(place, "rb") as file:
                begin = file.read(1000)
            if digest is None and not BEGINS[role].match(begin):
                why = f"{text_of(name)} does not begin as a {role} file of kirimasim does"
                continue
            if role == "waveform" and size > LARGEST:
                why = f"{text_of(name)} has {size} bytes, and a waveform is taken up to {LARGEST}"
                continue
            if not sure and os.stat(place).st_mtime_ns > os.stat(self.result_path).st_mtime_ns:
                why = f"{text_of(name)} is newer than the result, which gives no digest of it, so it may come from another run"
                continue
            path = self.db.named(folder, name)
            found, size = self.db.copy(place, path)
            if digest in (None, found):
                self.part(id, role, path, found, size, **({"axis": AXIS} if role == "waveform" and self.db.m["axes"] else {}))
                if not sure:
                    hint = ". kirimasim writes one with --wave-digest=sha256" if role == "waveform" else ""
                    self.unproven(id, f"the result gives no digest of {text_of(name)}. The file is not newer than the result, and nothing more is known{hint}")
                return path
            self.db.remove(path)
            why = f"{text_of(name)} has another digest than the one in the result, so it comes from another run"
        return self.without(id, why)

    def span(self, id, path, precision):
        """From when to when a waveform holds values."""
        found = spans.spans(self.db.place(path), precision, self.last) if self.db.m["axes"] else None
        if found is None:
            return self.unproven(id, "the file does not say from when to when it holds values")
        if found:
            self.db.m.setdefault("recorded", []).extend({"part": id, "axis": AXIS, "from": str(first), "to": str(last)} for first, last in found)

    # -- the printed log ------------------------------------------------------
    def read_log(self):
        """What is in the log, read from a copy, so that the lines of the messages are those of the part."""
        self.log_digest = self.db.copy(self.log_path, "attachments/log.txt")
        with open(self.db.place("attachments/log.txt"), "rb") as file:
            log = printed.scan(file)
        args, end = self.result.get("args"), self.result.get("end")
        other = None
        if log.args is not None and isinstance(args, list) and not any("\n" in str(arg) for arg in args) and \
                (log.seed, log.args) != (integer(self.result.get("seed")), "".join(f" {arg}" for arg in args)):
            other = "it begins with another command line or seed than the result has"
        elif log.ended and isinstance(end, dict) and isinstance(end.get("time"), dict) and log.ended != (end.get("reason"), end["time"].get("text")):
            other = "it ends with another time or reason than the result has"
        if other:
            self.db.remove("attachments/log.txt")
            return self.without("log", f"{other}, so it comes from another run")
        if log.args is None and self.origin.doubt:
            self.unproven("log", self.origin.doubt)
        return log

    def messages(self, log, keep):
        """The log of messages, and in a summary the number of all of them beside the last one of each object and ID."""
        if keep != "summary":
            path, digest, size = self.db.pack("attachments/log.txt")
            self.part("log", "log", path, digest, size)
        else:
            self.db.remove("attachments/log.txt")
            self.part("log", "log", None, *self.log_digest)
        if self.result and self.result.get("stage") != "simulation":
            return self.remark("note", f"the run ended in its stage {text_of(self.result.get('stage'))}. There are no messages of a simulation")
        args, first = (self.result.get(key) for key in ("args", "first_error"))
        named = [*(args if isinstance(args, list) else ()), first.get("file") if isinstance(first, dict) else None]
        named = {self.origin.path(name) for name in named if isinstance(name, str) and name and not name.startswith(("-", "+"))}  # if the sources are not here
        printed.settle(log, lambda name: self.origin.path(name) in named or os.path.isfile(self.origin.here(name)))
        doubts, untimed = printed.doubts(log, self.result), printed.times(log, self.result)
        for why in doubts:
            self.unproven("messages", why)
        if untimed and log.messages:
            self.without("times", f"{untimed}. The messages have no time")
        if log.cut:
            self.remark("note", f"the text of {many(log.cut, 'message')} was cut after {printed.LONGEST} characters. The log has it whole")
        if not untimed and any(m.at != m.to for m in log.messages):
            self.remark("note", "the log gives times with fewer digits than the precision has. Such a message stands somewhere from `at` to `to`")
        axis, objects, places = None if untimed else AXIS, {}, {}
        for one in log.messages:
            if one.path:
                objects.setdefault((one.type, *one.path), len(objects))

        def about(one, alike=None):
            """The object, the time and the place of a message, or the object and the time of all that are alike."""
            if one.path:
                yield "object", objects[(one.type, *one.path)]
            if axis:
                yield "at", str(min(m.at for m in alike or [one]))
                if alike or one.to != one.at:
                    yield "to", str(max(m.to for m in alike or [one]))
            if not alike and one.file and one.row and one.file != "?":
                if one.file not in places:
                    name = sources.name_of(self.origin.path(one.file), self.root)
                    places[one.file] = "" if name.split("/")[0] in ("..", ".") else name
                yield "source", {"file": places[one.file], "line": one.row}

        def data(one, **more):
            return {"severity": one.severity, "by": one.by, **more, **({"id": one.id} if one.id is not None else {})}

        chosen = log.messages
        if keep == "summary":
            chosen = sorted({(one.type if one.path else None, *one.path, one.id): one for one in chosen}.values(), key=lambda one: one.line)
        records = ({**dict(about(one)), "data": data(one, text=one.text, printed={"part": "log", "line": one.line, "lines": one.lines})} for one in chosen)
        groups = {}
        for one in log.messages if keep == "summary" else ():
            groups.setdefault((one.type if one.path else None, *one.path, one.id, one.severity, one.by), []).append(one)
        counts = ({**dict(about(alike[0], alike)), "data": data(alike[0], count=str(len(alike)))} for alike in groups.values())
        named = [{"type": type, "path": path} for type, *path in objects]
        sure = "some" if doubts else "all"
        self.stream("messages", "message", named, records, sure if len(chosen) == len(log.messages) else "some", axis)
        if keep == "summary":
            self.stream("counts", "message.count", named, counts, sure, axis)

    def stream(self, id, kind, objects, records, kept, axis):
        count = self.db.log(id, kind, FIELDS[kind], objects, records, kept, axis)
        self.say("stream", f"{id} {many(count)}, kept {kept}", id=id, records=count, kept=kept)

    # -- the sources ----------------------------------------------------------
    def ran(self):
        """The digests that were taken before the run, of the files that still have them after it: those are the texts that ran."""
        try:
            taken = self.sources if isinstance(self.sources, dict) else sources.after(self.sources)
        except ValueError as why:
            raise Wrong(f"{self.sources}: {why}") from None
        files, gone, away = {}, [], []
        for one in taken["files"]:
            name = sources.name_of(one["file"], self.root)
            if not one["same"]:
                gone.append(one["file"])
            elif name.split("/")[0] == "..":
                away.append(one["file"])
            else:
                files[name] = one["sha256"]
        for names, why in ((gone, "it is not there, or no longer the text that it was before the run"), (away, "it lies outside of the root")):
            for name in names[:FEW]:
                self.without(f"source {text_of(name)}", why)
            if len(names) > FEW:
                self.without("sources", f"the same holds for {len(names) - FEW} more")
        revision = taken.get("revision") if not gone and isinstance(taken.get("revision"), str) else None
        self.db.m["sources"] = {**({"revision": revision} if revision else {}), "files": [{"file": name, "sha256": digest} for name, digest in files.items()]}
        self.say("sources", f"{many(len(files), 'file')}" + (f", revision {revision}" if revision else ""), files=len(files), revision=revision)
