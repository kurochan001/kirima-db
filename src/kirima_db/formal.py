# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Collect a formal run. The checks, their verdicts and any replay command stay as the tool wrote them."""
import os
import re
from pathlib import Path

from kirima_db import traces
from kirima_db.make import LARGEST
from kirima_db.events import Line, Section, cut, many, plain
from kirima_db.reader import Number, is_int, parse, text_of
from kirima_db.writer import Writer

COMMON = "kirimasim-regress.formal/1"
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
REQUIRED = {"name", "kind", "mode", "status"}
OPTIONAL = {"depth", "engine", "seconds", "trace", "replay"}
VALUES = {"kind": ("assert", "cover", "equivalence"), "mode": ("prove", "bmc", "cover", "equivalence"),
          "status": ("proven", "bounded", "violated", "reached", "unreached", "unknown", "timeout", "error")}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def printable(value):
    return isinstance(value, str) and value.isprintable() and len(value) <= 1000


def relative(name):
    require(printable(name) and not set(name.split("/")) & {"", ".", ".."} and "\\" not in name and ":" not in name, "expected a relative file name")
    return name


def common(report):
    """The common export. The plan may impose further rules. It is the runner that checks them."""
    require(report.keys() == {"schema", "checks", "tools"} and isinstance(report["tools"], list) and isinstance(report["checks"], list), "expected tools and checks")
    for tool in report["tools"]:
        require(isinstance(tool, dict) and tool.keys() == {"name", "version"} and tool["name"] and all(map(printable, tool.values())), "invalid formal tool")
    seen = set()
    for i, row in enumerate(report["checks"]):
        why = f"invalid /checks/{i}"
        require(isinstance(row, dict) and REQUIRED <= row.keys() <= REQUIRED | OPTIONAL, why)
        name = row["name"]
        require(isinstance(name, str) and len(name) <= 200 and all(NAME.fullmatch(part) for part in name.split("/")), why + " name")
        require(name not in seen, why + " duplicate name")
        seen.add(name)
        for key, choices in VALUES.items():
            require(row[key] in choices, why + " " + key)
        require(row.get("depth") is None or is_int(row["depth"]), why + " depth")
        require(row.get("engine") is None or printable(row["engine"]), why + " engine")
        seconds = row.get("seconds")
        require(seconds is None or isinstance(seconds, Number) and seconds >= 0, why + " seconds")
        replay = row.get("replay")
        require(replay is None or isinstance(replay, list) and replay and all(word and printable(word) for word in replay), why + " replay")
        if row.get("trace") is not None:
            relative(row["trace"])
    return "checks", report["checks"]


def inside(root, name):
    path = root
    for component in relative(name).split("/"):
        path = path / component
        require(not path.is_symlink(), "symbolic link in a trace or evidence path")
    require(path.is_file(), f"missing file {text_of(name)}")
    return path


def properties(report):
    require(is_int(report.get("depth")) and isinstance(report.get("properties"), list), "expected depth and properties")
    require(report.get("backend") in ("native", "informal") and printable(report.get("status")), "expected a backend and status")
    seen = set()
    for i, row in enumerate(report["properties"]):
        why = f"invalid /properties/{i}"
        require(isinstance(row, dict) and printable(row.get("id")) and row["id"] and row["id"] not in seen, why + " id")
        seen.add(row["id"])
        require(row.get("kind") in ("assert", "cover") and printable(row.get("status")) and row["status"], why)
        if "sample" in row:
            require(is_int(row["sample"]) and row["sample"] < report["depth"], why + " sample")
        if "trace" in row:
            trace = row["trace"]
            require(isinstance(trace, list) and all(isinstance(step, dict) for step in trace), why + " trace")
            require("sample" not in row or row["sample"] < len(trace), why + " short trace")
        if "vcd" in row:
            relative(row["vcd"])
    return "properties", report["properties"]


def checks(report):
    require(isinstance(report, dict), "expected a formal report")
    if report.get("schema") == "kirimasim-formal/1":
        return properties(report)
    require(report.get("schema") == COMMON, f"expected {COMMON} or kirimasim-formal/1")
    return common(report)


def results(report):
    require(isinstance(report, dict) and report.get("schema") == "kirimasim-unr.report/1" and report.get("mode") == "analyze", "expected a UNR analysis")
    rows = report.get("results")
    require(isinstance(rows, list) and is_int(report.get("selected")) and report["selected"] == len(rows), "invalid UNR result count")
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and all(printable(row.get(key)) and row[key] for key in ("id", "verdict", "reason")), "invalid UNR result")
        require(row["id"] not in seen, "duplicate UNR target")
        seen.add(row["id"])
        require("candidate" not in row or isinstance(row["candidate"], bool), "invalid review candidate")
    return rows


def summary(part, report):
    """A short, citable view. Do not show command lines or assume that every formal part is a report we know."""
    if isinstance(report, dict) and report.get("schema") == "kirimasim-unr.report/1":
        key, rows = "results", results(report)
    else:
        key, rows = checks(report)
    fields = {"checks": ("name", "kind", "mode", "status", "depth", "engine"),
              "properties": ("id", "kind", "status", "sample"), "results": ("id", "verdict", "reason", "candidate")}
    failures, lines = [], []
    for i, row in enumerate(rows):
        pointer = f"/{key}/{i}"
        shown = {k: row[k] for k in fields[key] if row.get(k) is not None}
        if key == "properties":
            shown.update(depth=report["depth"], backend=report["backend"])
        text = " ".join(f"{k}={text_of(v)}" for k, v in shown.items())
        if row.get("status") in ("unreached", "bounded") and "depth" not in shown:
            text += " (depth unknown)"
        if key == "checks" and row["status"] in ("reached", "violated") and not row.get("trace"):
            text += " (report names no trace)"
        # A long list of successful checks must not put a violation beyond the display limit.
        failed = shown.get("status") in ("violated", "error", "FAILED", "ERROR") or shown.get("verdict") in ("DISAGREEMENT", "INCONSISTENT", "ERROR", "MAPPING_ERROR")
        group = failures if failed else lines
        group.append(Line(cut(plain(f"{part} {pointer} {text}")), "formal", part=part, pointer=pointer, value=shown))
    return failures + lines or [Line(f"{part} has no checks")]


class Formal:
    def __init__(self, given):
        self.options = given
        self.remarks = Section("remarks")

    def take_traces(self, db, root, key, rows):
        supplied = dict(self.options.trace)
        maps = {name: traces.mapping(*fields) for name, *fields in self.options.map}
        require(len(supplied) == len(self.options.trace) and len(maps) == len(self.options.map), "duplicate trace or map")
        links, taken = [], {}
        for i, row in enumerate(rows):
            name = row["name" if key == "checks" else "id"]
            named = row.get("trace" if key == "checks" else "vcd")
            extra = supplied.pop(name, None)
            require(extra is None or not named, "a trace is already named")
            if not named and extra is None:
                continue
            path = inside(root, named or extra)
            timing = maps.pop(name, None)
            if path not in taken:
                part = f"trace{len(taken)}"
                wave = path.suffix.lower() in (".vcd", ".fst")
                require(wave or not timing, "a map needs a VCD or FST file")
                require(wave or path.suffix.lower() in (".json", ".yw", ".trace", ".witness"), "unknown trace type")
                require(path.stat().st_size <= LARGEST, "a trace is larger than 1 GiB")
                target = db.named("waves" if wave else "attachments", path.name)
                digest, size = db.copy(path, target)
                details = {"axis": traces.waveform(db, part, target, timing)} if wave else {}
                db.part(part, "waveform" if wave else "attachment", target, digest, size, **details)
                taken[path] = part, timing
            part, prior = taken[path]
            require(timing == prior, "checks sharing a trace need the same map")
            links.append(traces.link(part, key, i, False, extra is not None))
        require(not supplied and not maps, "a trace or map has no matching check and waveform")
        if links:
            db.log("links", "link", traces.FIELDS, [], links, "all")
            self.remarks.append(Line("note the report gives no digest for traces. Check that they belong to the run"))

    def fill(self, db):
        path = Path(self.options.report)
        require(not path.is_symlink() and path.is_file(), "expected a regular report")
        raw = path.read_bytes()
        report = parse(raw)
        key, rows = checks(report)
        target = "attachments/formal.json"
        db.part("formal", "formal", target, *db.write(target, raw))
        root = Path(self.options.root) if self.options.root else path.parent
        require(root.is_dir() and not root.is_symlink(), "expected a trace directory")
        self.take_traces(db, root, key, rows)
        return len(rows)

    def run(self):
        try:
            require(not os.path.lexists(self.options.database), "the database already exists")
            db = Writer(self.options.database, "all")
            try:
                count = self.fill(db)
                require(db.close(self.options.one_file), "the database already exists")
            finally:
                db.drop()
        except (ValueError, OSError) as why:
            return 2, Section("made"), Section("remarks", lines=[Line(plain(f"error {why}"))])
        return 0, Section("made", lines=[Line(f"formal {many(count, 'check')}"), Line(f"manifest {db.digest}")]), self.remarks
