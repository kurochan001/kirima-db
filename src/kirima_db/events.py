# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The events of a run database, for the programs that look for the cause of a failure.

A log is read in passes, and each pass keeps only what a question needs, since a log may be large.
"""
import hashlib
import heapq
import io
import json
import math
import os
import re
import unicodedata

from kirima_db.reader import Number, Reader, good_lines, good_names, gunzip, is_int, parse, text_of, time_key

WIDTH = 500  # of a line that is printed for a record, in characters
TIMES = ("at", "to", "told", "region", "order")  # what a record says of its place in time
COUNTS = ("assert.count", "message.count")  # kinds of which a record says how often something took place
MADE = "kirima-db.make/1"  # the schema of what kirima-db make says of the files that it made a database from
UNITS = {"s": 10**15, "ms": 10**12, "us": 10**9, "ns": 10**6, "ps": 10**3, "fs": 1}  # in femtoseconds


# ---- texts -------------------------------------------------------------------------------------
def plain(text):
    """A text with an escape of JSON for each character that a screen or a model may take for something else than itself."""
    def spell(c):
        units = c.encode("utf-16-be", "surrogatepass")
        return "".join(f"\\u{units[i:i + 2].hex()}" for i in range(0, len(units), 2))

    if text.isascii() and text.isprintable():
        return text
    return "".join(spell(c) if unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") else c for c in text)


def cut(text, width=WIDTH):
    return text if len(text) <= width else f"{text[:width]} … {len(text) - width} characters more"


def many(count, what="record"):
    return f"{count} {what}{'s' if count != 1 else ''}"


class Line(str):
    """A line that is printed, with what it says as the members of an object, for --json."""

    def __new__(cls, text, word="text", /, **said):
        self = super().__new__(cls, text)
        self.said = {"line": word, **(said or {"text": str(text)})}
        return self

    def under(self, word, text):
        """The same object under another text, which begins with this word."""
        return Line(text, word, **{key: value for key, value in self.said.items() if key != "line"})


class Section(list):
    """Lines under a title. The name is what --json calls it, and `said` what the title says in numbers."""

    def __init__(self, name, title="", lines=(), **said):
        super().__init__(lines)
        self.name, self.title, self.said = name, title, said


def as_text(sections):
    out = []
    for section in sections:
        out += ["", "== " + section.title] if section.title else []
        out += section
    return "\n".join(out)


def as_json(code, sections):
    """The same as an object, one section on a line. A text is whole here, and a number is as in the database."""
    def native(value):
        if isinstance(value, dict):
            return {key: native(part) for key, part in value.items()}
        if isinstance(value, (list, tuple)):
            return [native(part) for part in value]
        if isinstance(value, Number):
            return int(value.text) if re.fullmatch(r"-?[0-9]+", value.text) else float(value)
        return repr(value) if isinstance(value, float) and not math.isfinite(value) else value  # a real signal may be nan, which JSON has not

    lines = [plain(json.dumps({"section": s.name, **native(s.said), "lines": [native(getattr(line, "said", {"line": "text", "text": line})) for line in s]},
                              ensure_ascii=False)) for s in sections]
    return f'{{"schema": "kirima-db.lines/1", "exit": {code}, "sections": [\n' + ",\n".join(lines) + "\n]}"


def names_of(text):
    """The names of a path from the command line: tb.dut, or ["tb","a.b"] when a name holds a dot itself. None when it is neither."""
    if text.startswith("["):
        try:
            names = parse(text.encode("utf-8"))
        except ValueError:
            return None
        return names if good_names(names) else None
    return text.split(".")


def bare(name):
    """A name without the mark of an escaped identifier, as the database writes it."""
    return name[1:].rstrip(" ") if name.startswith("\\") else name


def length(step):
    """The length of a step of time, such as 10ns, in femtoseconds. None when it is not known."""
    found = re.fullmatch(r"([0-9]+) ?([a-z]+)", str(step))
    return int(found[1]) * UNITS[found[2]] if found and found[2] in UNITS else None


# ---- events ------------------------------------------------------------------------------------
class First:
    """The first few things by a key, and the number of all."""

    def __init__(self, limit):
        self.limit, self.count, self.heap = limit, 0, []

    def add(self, key, thing):
        self.count += 1
        entry = (Last(key), -self.count, thing)
        if len(self.heap) < self.limit:
            heapq.heappush(self.heap, entry)
        elif self.limit:
            heapq.heappushpop(self.heap, entry)

    def all(self):
        return [thing for _, _, thing in sorted(self.heap, reverse=True)]


class Last:
    """Turns the order of a key round, for a heap that gives up its largest."""

    def __init__(self, key):
        self.key = key

    def __eq__(self, other):
        return self.key == other.key

    def __lt__(self, other):
        return other.key < self.key


def failure(kind, data):
    """What a record says of a failure: fail, error or fatal. None when it says of none."""
    if kind in COUNTS and data.get("count") == "0":
        return None
    if kind in ("assert.attempt", "assert.count"):
        return "fail" if data.get("result") == "fail" else None
    return data["severity"] if kind in ("message", "message.count") and data.get("severity") in ("error", "fatal") else None


def without_numbers(value):
    return re.sub(r"[0-9]+", "#", text_of(value))


class Event:
    """A record, with its name, its times as something that can be compared, and the line that is printed for it."""

    def __init__(self, stream, kind, record, objects):
        self.stream, self.kind, self.axis, self.record = stream["id"], stream["kind"], stream.get("axis"), record
        self.name = f"{stream['id']}#{record['n'].text}"
        self.object = objects[int(record["object"].text)] if "object" in record else None
        self.source = record.get("source") or (self.object or {}).get("source")
        self.data = record.get("data", {})
        self.begin = time_key(kind, record["at"]) if "at" in record else None
        self.end = time_key(kind, record["to"]) if record.get("to") is not None else self.begin
        self.held = "to" in record and record["to"] is None  # it had not ended when recording ended
        self.failed = failure(self.kind, self.data)
        self.when = self.begin if self.kind in COUNTS else self.end  # for a failure, when it was there for the first time
        self.order = int(record["order"].text) if "order" in record else None

    def key(self, time):
        """To sort by one of its times. At one time, `order` says what came first; what has none comes after what has one."""
        return (time is not None, time, self.order is None, self.order)

    def path(self):
        """What the object is known by across logs and across runs."""
        return (self.object["type"], tuple(self.object["path"])) if self.object else None

    def place(self):
        return (self.source["file"], self.source["line"].text) if self.source else None

    def like(self):
        """By what a failure is known again in another run, in which times and lines may be others."""
        if self.kind not in ("message", "message.count"):
            return ("assert", self.path())
        who = (self.path(), self.data.get("id") if isinstance(self.data.get("id"), str) else None)
        if who != (None, None):
            return ("message", *who)
        return ("message", without_numbers(self.data.get("text")) if self.kind == "message" else None)  # a count has no text

    def line(self, width=WIDTH, more="", word="record"):
        """The line for it. What is cut off there is whole in --json."""
        text = f"{word} {self.name}" + "".join(f" {key}={text_of(self.record[key])}" for key in TIMES if key in self.record)
        if self.object:
            text += f" object={self.object['type']}{text_of(self.object['path'])}{text_of(self.object['range']) if 'range' in self.object else ''}"
        if self.source:
            text += f" source={text_of(self.source['file'])}:{self.source['line'].text}"
        text = plain(text + " data=" + text_of(self.data))
        return Line((cut(text, width) if width else text) + more, word, name=self.name, kind=self.kind, **{key: self.record[key] for key in TIMES if key in self.record},
                    **({"object": {key: self.object[key] for key in ("type", "path", "range") if key in self.object}} if self.object else {}),
                    **({"source": self.source} if self.source else {}), data=self.data)

    def quotable(self):
        """What a quote of this record is compared with."""
        return {**self.data, **{key: self.record[key] for key in TIMES if key in self.record},
                **({"object": self.object["path"]} if self.object else {}), **({"source": self.source} if self.source else {})}


class Database(Reader):
    """A database that is read in passes."""

    def __init__(self, folder):
        super().__init__(folder)
        self.see = lambda stream, event: None

    def take(self, stream, record, objects):
        self.see(stream, Event(stream, self.axes.get(stream.get("axis")), record, objects))

    def open(self, see=lambda stream, event: None):
        """Reads all of it once: the answer of the reader. What `see` was given of a stream counts only if self.records names it.
        False when the database is refused."""
        self.see, self.answer = see, []
        for line in self.read():
            word, _, rest = line.partition(" ")
            if word in ("open", "error", "note"):
                code, _, where = rest.partition(" ")
                self.answer.append(Line(line, word, code=code, **({"where": where} if where else {})))
        return not self.answer[0].startswith("open refused")

    def again(self, streams, see):
        """Another pass over logs that could be read. In a closed database they are the same bytes as before, by their digest, so nothing is checked anew."""
        for stream in streams:
            if stream["id"] in self.records:
                raw, kind = self.part_bytes(self.parts[stream["part"]], True), self.axes.get(stream.get("axis"))
                for record, objects in self.known(stream, raw) if self.closed else self.log(stream, raw):
                    see(stream, Event(stream, kind, record, objects))

    def known(self, stream, raw):
        """The records of a log that was found right."""
        objects, lines = {}, io.BytesIO(gunzip(raw) if self.parts[stream["part"]]["path"].endswith(".gz") else raw)
        next(lines, None)  # the header
        for line in lines:
            value = json.loads(line, parse_float=Number, parse_int=Number)
            if "n" in value:
                yield value, objects
            elif "def" in value:
                objects[len(objects)] = value

    # -- what did not take place -----------------------------------------------
    def tells_all(self, kind):
        """Whether the logs hold every event of a kind, so that one that is not there did not take place."""
        streams = [s for s in self.m["streams"] if s["kind"] == kind]
        return self.closed and bool(streams) and all(s["id"] in self.records and s["kept"] == "all" for s in streams)

    def would_tell(self, sort):
        """Whether a failure of a sort (Event.like, failed_result) would be seen in this database."""
        if sort[0] == "message" and len(sort) == 2:  # one with neither object nor ID is known by its text alone
            return sort[1] is not None and self.tells_all("message")
        if sort[0] in ("message", "assert"):
            return any(map(self.tells_all, ("message", "message.count") if sort[0] == "message" else ("assert.attempt", "assert.count")))
        return bool(self.results()[0])

    # -- the files of the run --------------------------------------------------
    def remarks(self):
        """What kirima-db make said of the files that this database comes from: `without`, `unproven` or `note`, what it is about, and why."""
        if self.parts.get("make", {}).get("role") != "attachment" or "make" not in self.sound or not self.found("make", "/schema") or self.at("make", "/schema") != MADE:
            return []
        said = self.at("make", "/remarks") if self.found("make", "/remarks") else None
        return [one for one in said if isinstance(one, dict) and isinstance(one.get("line"), str) and isinstance(one.get("text"), str)
                and isinstance(one.get("what", ""), str)] if isinstance(said, list) else []

    # -- the result of the run ------------------------------------------------
    def results(self):
        """The results whose schema this program knows, and the ids of the others."""
        parts = [p["id"] for p in self.m["parts"] if p["role"] == "result" and p["id"] in self.sound]
        known = [id for id in parts if self.found(id, "/schema") and self.at(id, "/schema") == "kirimasim.result/1"]
        return known, [id for id in parts if id not in known]

    def told(self, name):
        """What the result says under a name. None when it says nothing, or when there is no result."""
        id = next(iter(self.results()[0]), None)
        return self.at(id, "/" + name) if id and self.found(id, "/" + name) else None

    def failed_result(self):
        """What the result says of a failure: a sort, by which it is known again in another run -> the pointer and what stands there."""
        error, code, out = self.told("first_error"), self.told("exit_code"), {}
        if isinstance(error, dict):
            out["first_error", text_of(error.get("kind")), text_of(error.get("scope")), without_numbers(error.get("message"))] = ("/first_error", error)
        if code is not None and code != 0:
            out["exit_code",] = ("/exit_code", code)
        return out

    def printed(self, event):
        """What a log prints after the first line of a message: the part, the number of the line after it, and the lines, which may
        belong to the message or not. None when the message does not say where it is printed, or that cannot be read."""
        place = event.data.get("printed")
        if event.kind != "message" or not good_lines(place) or place["part"] not in self.sound:
            return None
        first = int(place["line"].text)
        lines = (self.text(place["part"]) or b"").split(b"\n")
        lines = lines[:-1] if lines[-1] == b"" else lines
        return place["part"], first + 1, [line.decode("utf-8", "backslashreplace") for line in lines[first:first + int(place["lines"].text) - 1]]

    def digest(self):
        with open(os.path.join(self.folder, "manifest.json"), "rb") as file:
            return hashlib.sha256(file.read()).hexdigest()

    def source(self, root, name):
        """How a file of the sources at hand stands to the one that ran: same, differs, or a word for why that is not known."""
        listed = {f["file"]: f["sha256"] for f in self.m.get("sources", {"files": []})["files"]}
        if name not in listed:
            return "without a digest", None
        try:
            with open(os.path.join(root, *name.split("/")), "rb") as file:
                raw = file.read()
        except (OSError, ValueError):  # the latter for a name that no file can have
            return "not there", None
        return ("same", raw) if hashlib.sha256(raw).hexdigest() == listed[name] else ("differs", None)


def whole(value):
    """An integer that a record holds, such as a count. 0 when it is none."""
    return int(value) if isinstance(value, str) and value.isdecimal() else int(value.text) if is_int(value) else 0
