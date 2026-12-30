# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Collect a formal run. The checks, their verdicts and any replay command stay as the tool wrote them."""
import os
import re
from pathlib import Path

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


def checks(report):
    require(isinstance(report, dict) and report.get("schema") == COMMON, f"expected {COMMON}")
    return common(report)


def summary(part, report):
    """A short, citable view. Do not show command lines or assume that every formal part is a report we know."""
    key, rows = checks(report)
    lines = []
    for i, row in enumerate(rows):
        pointer = f"/{key}/{i}"
        shown = {k: row[k] for k in ("name", "kind", "mode", "status", "depth", "engine") if row.get(k) is not None}
        text = " ".join(f"{k}={text_of(v)}" for k, v in shown.items())
        if row["status"] in ("unreached", "bounded") and "depth" not in shown:
            text += " (depth unknown)"
        lines.append(Line(cut(plain(f"{part} {pointer} {text}")), "formal", part=part, pointer=pointer, value=shown))
    return lines or [Line(f"{part} has no checks")]


class Formal:
    def __init__(self, given):
        self.options = given
        self.remarks = Section("remarks")

    def fill(self, db):
        path = Path(self.options.report)
        require(not path.is_symlink() and path.is_file(), "expected a regular report")
        raw = path.read_bytes()
        report = parse(raw)
        _, rows = checks(report)
        target = "attachments/formal.json"
        db.part("formal", "formal", target, *db.write(target, raw))
        if any(row.get("trace") for row in rows):
            self.remarks.append(Line("note named traces are not included"))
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
