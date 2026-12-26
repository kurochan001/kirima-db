# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The command kirima-db.

  kirima-db read    <name>.ksdb                      what a reader says of a database (docs/spec/FORMAT.md)
  kirima-db brief   <name>.ksdb                      where to begin after a failure, in a few lines
  kirima-db records <name>.ksdb [<record> ...]       the events of a time, an object or a stream
  kirima-db signal  <name>.ksdb <path> ...           the values of signals over a time (needs pywellen)
  kirima-db compare <name>.ksdb <other>.ksdb         what a second run shows of the failures of the first
  kirima-db check   <name>.ksdb [<report>.json ...]  whether reports hold (docs/spec/TRIAGE.md)
  kirima-db add     <name>.ksdb <report>.json        check a report, and put it beside the database

Each line begins with a word of this program. A text of the run stands in quotation marks and cannot make
up a line. What is left out is said. Nothing that lies in a database is run. docs/AI_TRIAGE.md tells how
the commands from brief to add go together.
"""
import argparse
import contextlib
import os
import platform
import sys
from importlib import metadata

from kirima_db import __version__, reader, triage
from kirima_db.events import Database, Line, Section, as_json, as_text
from kirima_db.reports import Checker

TRIAGE = {"brief": "where to begin", "records": "the events that fit", "signal": "the values of signals", "compare": "a second run beside the first",
          "check": "whether reports hold", "add": "put a report beside"}
COMMANDS = {"read": "what a reader says", **TRIAGE}
LIMITS = {"brief": 10, "records": 50, "signal": 50, "compare": 10}


def versions():
    """What a report of an error should name."""
    try:
        pywellen = metadata.version("pywellen")
    except metadata.PackageNotFoundError:
        pywellen = "not installed"
    return f"kirima-db {__version__} (Python {platform.python_version()}, pywellen {pywellen})"


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: {message}", file=sys.stderr)
        sys.exit(3)  # as the readers do


def arguments():
    parser = Arguments(prog="kirima-db", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=versions())
    commands = parser.add_subparsers(dest="command", required=True, metavar=" | ".join(COMMANDS))
    for name, about in COMMANDS.items():
        command = commands.add_parser(name, help=about)
        command.add_argument("database", metavar="<name>.ksdb")
        if name in TRIAGE:
            command.add_argument("--json", action="store_true", help="the same lines as objects, with each text whole")
        if name in ("brief", "check", "add"):
            command.add_argument("--sources", metavar="<folder>", help="the root of the sources that you have, to compare them with those that ran")
            command.add_argument("--runs", metavar="<folder>", help="where other databases lie, to look at the runs that answers name")
        if name in LIMITS:
            command.add_argument("--limit", type=int, default=LIMITS[name], metavar="<n>", help="how many lines at most, in each list")
        if name in ("records", "signal"):
            command.add_argument("--from", dest="begin", metavar="<time>", help="the beginning of a time on the axis")
            command.add_argument("--to", dest="end", metavar="<time>", help="its end")
    records, signal, compare, check, add = (commands.choices[name] for name in ("records", "signal", "compare", "check", "add"))
    records.add_argument("names", nargs="*", metavar="<record>", help="such as attempts#0; it is printed whole")
    records.add_argument("--stream", metavar="<id>")
    records.add_argument("--object", metavar="<path>", help='tb.dut, or ["tb","a.b"]; what lies below it counts too')
    records.add_argument("--text", metavar="<text>", help="that stands in the line")
    signal.add_argument("paths", nargs="+", metavar="<path>", help="tb.dut.sum, or a scope to see what is in it")
    compare.add_argument("other", metavar="<other>.ksdb", help="a later run, in which one thing was changed")
    check.add_argument("reports", nargs="*", metavar="<report>.json", help="all that lie beside the database, when none is named")
    add.add_argument("report", metavar="<report>.json")
    add.add_argument("--name", metavar="<name>", help="another name than that of the file")
    return parser


# ---- the commands ------------------------------------------------------------------------------
def read(given):
    lines = reader.read(given.database)
    return 0 if lines[0] == "open complete" else 2 if lines[0].startswith("open refused") else 1, "\n".join(lines)


def looked(db, given, other):
    """The exit code and the sections of a command of triage."""
    if given.command == "brief":
        return triage.Brief(db, given.sources, given.runs, given.limit).lines()
    if given.command == "records":
        return triage.records(db, given.names, given.stream, given.object, given.begin, given.end, given.text, given.limit)
    if given.command == "signal":
        return triage.signals(db, given.paths, given.begin, given.end, given.limit)
    if given.command == "compare":
        return triage.Two(db, other, given.limit).lines()
    checker = Checker(db, given.sources, given.runs)
    return triage.check(checker, given.reports) if given.command == "check" else triage.add(checker, given.report, given.name)


def look(given):
    with reader.folder_of(given.database) as folder, reader.folder_of(given.other) if given.command == "compare" else contextlib.nullcontext("") as other:
        if folder is None or other is None:
            code, out = 2, [Section("answer", lines=[Line("open refused archive", "open", code="refused", where="archive")])]
        else:
            try:
                code, out = looked(Database(folder), given, Database(other) if other else None)
            except reader.Fault:  # between two passes over a log
                code, out = triage.wrong("the database changed while it was read")
    return code, as_json(code, out) if given.json else as_text(out)


def main():
    parser = arguments()
    given = parser.parse_args()
    if getattr(given, "limit", 1) < 1:
        parser.error("--limit is 1 or more")
    if given.command == "add" and os.path.isfile(given.database):
        parser.error("a database in one file does not take a report. Unpack it first")
    code, text = read(given) if given.command == "read" else look(given)
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    try:
        print(text, flush=True)
    except BrokenPipeError:  # head and less may leave before the end
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    sys.exit(code)
