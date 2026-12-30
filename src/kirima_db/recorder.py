# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Import a completed trial recording from tools/recorder/events.cpp. Never load a VPI library here."""
import json
import os
import re
import tempfile

from kirima_db.events import length, many
from kirima_db.reader import time_key
from kirima_db.writer import text_of

PATH = re.compile(r"[a-zA-Z_][a-zA-Z_0-9$]*(?:\.[a-zA-Z_][a-zA-Z_0-9$]*)*")
RESULT = {"name": "result", "type": "text"}
FORCE = [{"name": "action", "type": "text"}, {"name": "by", "type": "text"}, {"name": "value", "type": "bits"},
         {"name": "after", "type": "bits", "optional": True}]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def lines(file):
    while line := file.readline(70000):
        require(line.endswith(b"\n"), "incomplete or overlong line")
        yield line[:-1].decode("ascii").split(" ")


class Events:
    def __init__(self, summary, attempts, forces):
        self.summary, self.attempts, self.forces = summary, attempts, forces
        self.active, self.held, self.assertions, self.signals, self.counts = {}, {}, {}, {}, {}

    def attempt(self, name, start, end, outcome):
        number = self.assertions.setdefault(name, len(self.assertions))
        if self.summary:
            when = end if end is not None else start
            key = number, outcome
            first, last, count = self.counts.get(key, (when, when, 0))
            self.counts[key] = min(first, when), max(last, when), count + 1
        else:
            self.attempts.write(text_of({"object": number, "at": str(start), "to": None if end is None else str(end), "data": {"result": outcome}}) + "\n")

    def release(self, name, end=None, after=None):
        start, value = self.held.pop(name)
        if self.summary:
            return
        number = self.signals.setdefault(name, len(self.signals))
        data = {"action": "force", "value": value, "by": "statement"}
        if after is not None:
            data["after"] = after
        self.forces.write(text_of({"object": number, "at": str(start), "to": None if end is None else str(end), "data": data}) + "\n")

    def event(self, fields, last):
        require(len(fields) == 4, "expected four fields")
        kind, name, begin, value = fields
        start = time_key("ticks", begin)
        require(len(name) <= 1024 and PATH.fullmatch(name) and start is not None and start <= last, "invalid name or tick")
        if kind in ("force", "release"):
            require(len(value) <= 65536 and re.fullmatch("[01xz]+", value), "invalid bits")
            if kind == "force":
                require(name not in self.held, "overlapping forces on one signal")
                self.held[name] = start, value
            else:
                require(name in self.held and self.held[name][0] <= start and len(self.held[name][1]) == len(value), "unmatched release")
                self.release(name, start, value)
            return
        end = time_key("ticks", value)
        require(end is not None and start <= end <= last, "invalid assertion time")
        key = name, start
        if kind == "start":
            require(key not in self.active and start == end, "ambiguous assertion start")
            self.active[key] = None
        else:
            require(kind in ("fail", "pass", "vacuous", "disabled") and key in self.active, "unmatched assertion result")
            del self.active[key]
            self.attempt(name, start, end, kind)

    def collect(self, file, result, last, precision):
        rows = lines(file)
        header = next(rows, [])
        require(len(header) == 3 and header[0] == "ksdb-vpi-1" and re.fullmatch("[0-9a-f]{32}", header[1]), "expected a recorder header")
        args = result.get("args")
        require(isinstance(args, list) and [a for a in args if isinstance(a, str) and a.startswith("+KSDB_RUN=")] == ["+KSDB_RUN=" + header[1]],
                "run ID differs from the result")
        require(last is not None and header[2] in map(str, range(-15, 3)) and length(precision) == 10 ** (15 + int(header[2])), "time precision differs from the result")
        for number, row in enumerate(rows):
            if row[0] == "end":
                require(len(row) == 4 and row[1:3] == [str(last), str(number)] and time_key("ticks", row[3]) is not None and next(rows, None) is None,
                        "wrong end tick, count or trailing data")
                for name, start in self.active:
                    self.attempt(name, start, None, "pending")
                for name in list(self.held):
                    self.release(name)
                return int(row[3])
            self.event(row, last)
        raise ValueError("no end line")

    def save(self, db, axis):
        def objects(kind, names):
            return ({"type": kind, "path": name.split(".")} for name in names)

        def records(file):
            file.seek(0)
            return map(json.loads, file)

        assertions = objects("assertion", self.assertions)
        if self.summary:
            counts = ({"object": number, "at": str(first), "to": str(last), "data": {"result": outcome, "count": str(count)}}
                      for (number, outcome), (first, last, count) in self.counts.items())
            yield "assertions", db.log("assertions", "assert.count", [RESULT, {"name": "count", "type": "uint"}], assertions, counts, "some", axis)
        else:
            yield "attempts", db.log("attempts", "assert.attempt", [RESULT], assertions, records(self.attempts), "some", axis)
            yield "forces", db.log("forces", "force", FORCE, objects("signal", self.signals), records(self.forces), "some", axis)


def read(maker, path, precision, axis):
    require(not os.path.islink(path) and os.path.isfile(path), "expected a regular recorder file")
    with open(path, "rb") as file, tempfile.TemporaryFile("w+t", encoding="ascii") as attempts, tempfile.TemporaryFile("w+t", encoding="ascii") as forces:
        events = Events(maker.db.m["keep"] == "summary", attempts, forces)
        omitted = events.collect(file, maker.result, maker.last, precision)
        for name, count in events.save(maker.db, axis):
            maker.say("stream", f"{name} {many(count)}, kept some", id=name, records=count, kept="some")
        maker.remark("note", f"trial VPI recorder, partial coverage, {many(omitted, 'callback')} omitted. Other events may have gone unobserved")
