# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The messages in what a run of kirimasim printed.

Three write them: UVM, in the form of its default report server (UVM 2020.3.1), $error and its like, and the simulator itself
(kirimasim 0.7.4, docs/spec/SYSTEM_TASKS.md, 10.1 and 10.4). A line that the design prints may look like a message, and a
testbench may give its messages another form. So what is found is compared with the counts that UVM prints and that the
result holds, and all that differs is said.
"""
import collections
import re

from kirima_db.events import UNITS, bare, length, many
from kirima_db.reader import PRECISION, is_int, text_of, time_key

UNIT = "fs|ps|ns|us|ms|s"
UVM = re.compile(rf"UVM_(INFO|WARNING|ERROR|FATAL)(?:\([^)]*\))? (?:(\S.*?)\((\d+)\) )?@ *(\d+)(?:\.(\d+))? *({UNIT})?: (\S+?)(?:@@(\S+))? \[(.*?)\] ?(.*)")
TASK = re.compile(rf"(\S.*?):(\d+)(?::\d+)?: (info|warning|error|fatal): (?:(.*) )?\[(\S.*) @ (\d+)({UNIT})\]")
BEGIN = re.compile(r"(\S.*?):(\d+): (info|warning|error|fatal): (.*)")  # of a message of $error whose text has several lines:
END = re.compile(rf"(?:.* )?\[(\S.*) @ (\d+)({UNIT})\]")  # its scope and its time stand in the last one
WORDS = tuple(f": {word}: ".encode() for word in ("info", "warning", "error", "fatal"))
UNCOUNTED = re.compile(r"(?:unique|unique0|priority) (?:case|if) violation: ")  # a report of the simulator that its result does not count
CODED = re.compile(r".* \[kirima-[a-z0-9-]+\]")  # an error of the simulator with a name
START = re.compile(rb"kirimasim: info: .*? seed=(\d+) args:(.*)")  # what kirimasim prints before a run,
ENDED = re.compile(rb"kirimasim: info: ([a-z_]+) at (\d+ [munpf]?s)")  # and after it
BY_SEVERITY = re.compile(r"UVM_(INFO|WARNING|ERROR|FATAL) :\s*(\d+)\s*")
BY_ID = re.compile(r"\[(.*)\]\s+(\d+)\s*")
SERVER = "UVM/REPORT/SERVER"  # the ID of the message that holds the counts, which it leaves itself out of
FEW = 5  # names at most of which it is said that the counts differ
LONGEST = 100_000  # characters of a text, and a tenth of it for a name, so that a record stays below the limit of a line


class Message:
    """A message and its place in the log. Its time is a number with a unit, or without one, and `at` and `to` are steps of an axis."""
    __slots__ = ("line", "lines", "by", "severity", "id", "text", "type", "path", "file", "row", "number", "places", "unit", "at", "to")


class Summary:
    """The counts that UVM prints at its end."""

    def __init__(self, line):
        self.line, self.severity, self.id = line, {}, {}


class Printed:
    """What was found in a log."""

    def __init__(self):
        self.messages, self.cut = [], 0  # and how many texts were cut
        self.summary, self.uvm = None, False  # and whether anything names UVM
        self.lines, self.seed, self.args, self.ended = 0, None, None, None


def path_of(name):
    """The names of a path. A dot within brackets, or in an escaped name, is no border."""
    names, start, depth, at = [], 0, 0, 0
    while at < len(name):
        letter = name[at]
        if letter == "\\" and at == start:  # an escaped name ends at a space
            end = name.find(" ", at)
            at = len(name) - 1 if end < 0 else end
        elif letter == "[":
            depth += 1
        elif letter == "]":
            depth -= 1
        elif letter == "." and depth <= 0:
            names.append(name[start:at])
            start = at + 1
        at += 1
    names = [bare(one) for one in [*names, name[start:]]]
    return names if all(names) else [name]


def scan(file):
    """Reads a log, whose lines come as bytes."""
    log, paths, same, begun, table = Printed(), {}, {}, None, None

    def add(line, by, severity, id, text, kind, name, context, file, row, whole, part, unit):
        if max(len(value or "") for value in (id, name, context, file, whole, part)) > LONGEST // 10:
            return  # the counts will tell that it is missing
        one, key = Message(), (kind, name, context)
        if key not in paths:
            above = [] if name == "reporter" and by == "uvm" else path_of(name)  # the root of UVM, which is no component
            paths[key] = ("sequence", above + path_of(context)) if context else (kind, above)
        one.line, one.by, one.severity, one.text = line, by, severity.lower(), text[:LONGEST]
        log.cut += len(text) > LONGEST
        one.id, one.file = (same.setdefault(value, value) for value in (id, file))  # one string for all that are alike
        one.type, one.path = paths[key]
        one.row = int(row) if row and len(row) < 10 else None  # a longer one is no line of a file
        one.number, one.places, one.unit = int(whole + (part or "")), len(part or ""), unit
        log.messages.append(one)

    for number, raw in enumerate(file, 1):
        log.lines, line = number, raw.rstrip(b"\r\n")
        log.uvm = log.uvm or b"uvm" in line.lower()
        if line.startswith(b"UVM_"):
            text = line.decode("utf-8", "backslashreplace")
            if found := UVM.fullmatch(text):
                severity, name, row, whole, part, unit, thing, context, id, said = found.groups()
                add(number, "uvm", severity, id, said, "component", thing, context, name, row, whole, part, unit)
                begun = table = None
                continue
        elif line.endswith(b"]") and b" @ " in line:
            text = line.decode("utf-8", "backslashreplace")
            if found := TASK.fullmatch(text):
                name, row, severity, said, scope, whole, unit = found.groups()
                add(number, "tool" if UNCOUNTED.match(said or "") or CODED.fullmatch(said or "") else "task", severity, None, said or "", "scope", scope, None, name, row, whole, None, unit)
                begun = table = None
                continue
            if begun and (found := END.fullmatch(text)):
                (at, (name, row, severity, said)), (scope, whole, unit) = begun, found.groups()
                add(at, "task", severity, None, said, "scope", scope, None, name, row, whole, None, unit)
                begun = None
                continue
        if any(word in line for word in WORDS) and (found := BEGIN.fullmatch(line.decode("utf-8", "backslashreplace"))):
            begun = number, found.groups()
        elif line.startswith(b"--- UVM Report Summary ---"):
            log.summary, table = Summary(number), "severity"
        elif table:
            text = line.decode("utf-8", "backslashreplace")
            if found := BY_SEVERITY.fullmatch(text):
                log.summary.severity[found[1].lower()] = int(found[2])
            elif found := BY_ID.fullmatch(text):
                log.summary.id[found[1]], table = int(found[2]), "id"
            elif table == "id":  # the counts by ID are the last ones, and end here
                table = None
        elif line.startswith(b"kirimasim: info: "):
            if log.args is None and (found := START.fullmatch(line)):
                log.seed, log.args = int(found[1]), found[2].decode("utf-8", "backslashreplace")
            elif found := ENDED.fullmatch(line):
                log.ended = found[1].decode(), found[2].decode()
    for one, after in zip(log.messages, [*(m.line for m in log.messages[1:]), log.lines + 1]):
        one.lines = after - one.line
    return log


def by_kirimasim(file):
    """Whether kirimasim printed a log: it begins with its version and its command line."""
    return any(START.match(line) for line in file if line.startswith(b"kirimasim: info: "))


# ---- what is known of all of them --------------------------------------------------------------
def settle(log, there):
    """Takes away from the name of a file what the design printed on the line before the message, such as the dots of $write("."). The name
    is the longest end that is a file: `there` tells. One with a space in it, of which no end is a file, is not known."""
    names = dict.fromkeys(one.file for one in log.messages if one.by != "uvm" and one.file)
    known, tries = {"?", *filter(there, names)}, 100  # to find an end that no message names alone
    for name in names:
        ends = [end for end in known if name.endswith(end) and (end == name or name[-len(end) - 1] not in "/\\")]
        if not ends and tries:
            tries -= 1
            ends = [name[at:] for at in range(max(1, len(name) - 1000), len(name)) if name[at - 1] not in "/\\" and there(name[at:])]
            known.update(ends[:1])
        names[name] = max(ends, key=len, default=None if " " in name else name)
    for one in log.messages:
        if one.by != "uvm":
            one.file = names.get(one.file)


def integer(value):
    """An integer of a result, or None."""
    return int(value.text) if is_int(value) else None


def end_of(result):
    """The step at which a run ended, and the length of a step. None for both, unless the result gives both as a database has them."""
    end = result.get("end")
    time = end.get("time") if isinstance(end, dict) and isinstance(end.get("time"), dict) else {}
    last, precision = time_key("ticks", time.get("steps")), time.get("precision")
    return (last, precision) if last is not None and isinstance(precision, str) and PRECISION.match(precision) else (None, None)


def ending(log, result):
    """The error of the simulator that ended the run. The result does not count it, and it may look like one of $error."""
    first, end = result.get("first_error"), result.get("end")
    if not isinstance(end, dict) or end.get("reason") != "error":
        return None
    errors = [m for m in log.messages if m.by != "uvm" and m.severity == "error"]
    if isinstance(first, dict) and first.get("kind") == "runtime":
        errors = [m for m in errors if (m.file, m.row, m.text) == (first.get("file"), integer(first.get("line")), str(first.get("message")).split("\n")[0])] or errors
    for one in errors[-1:]:
        one.by = "tool"
        return one


def doubts(log, result):
    """Why the messages that were found may not be all of the run, or not all come from it. Empty when they are as many as UVM and the simulator count."""
    out, reports, ended = [], result.get("reports"), ending(log, result)
    uvm = [m for m in log.messages if m.by == "uvm"]
    if log.summary is not None:
        before = [m for m in uvm if m.line < log.summary.line]
        if before and before[-1].id == SERVER:
            before.pop()  # it holds the summary, and does not count itself
        if after := sum(m.line > log.summary.line for m in uvm):
            out.append(f"{many(after, 'message')} of UVM came after its summary, which does not count {'it' if after == 1 else 'them'}")
        for key, what, counts in (("severity", "of the severity", log.summary.severity), ("id", "with the ID", log.summary.id)):
            found = collections.Counter(getattr(m, key) for m in before)
            other = [name for name in sorted(counts.keys() | found.keys()) if counts.get(name, 0) != found[name]]
            out += [f"UVM counts {many(counts.get(name, 0), 'message')} {what} {text_of(name)}, and the log has {found[name]}" for name in other[:FEW]]
            out += [f"The same holds for {len(other) - FEW} more"] if len(other) > FEW else []
    elif uvm or log.uvm:
        out.append("Something in the log names UVM, and its summary, which counts the messages, is not there")
    if not isinstance(reports, dict):
        return [*out, "No result says how many messages of $error and its like there were"]
    found = collections.Counter(m.severity for m in log.messages if m.by != "uvm" and m is not ended and not UNCOUNTED.match(m.text))
    for name in ("info", "warning", "error", "fatal"):
        if integer(reports.get(name)) != found[name]:
            out.append(f"The result counts {text_of(reports.get(name))} of ${name}, and the log has {found[name]}")
    if violations := integer(reports.get("timing_violations")):
        out.append(f"The simulator reported {many(violations, 'timing violation')}, which are not taken as messages: the log does not say when it did")
    return out


def times(log, result):
    """Gives each message its time, in steps of the precision of the run. Says why, when that cannot be done.

    UVM may print a number without a unit. The unit is then the one with which the last message stands at the end of the run, since
    UVM ends the run right after its summary. A time that is printed with fewer digits than the precision has was rounded, so the
    message stands somewhere from `at` to `to`."""
    last, precision = end_of(result)
    if last is None:
        return "No result says when the run ended"
    end, step = result["end"], length(precision)
    unknown = [m for m in log.messages if m.unit is None]
    size, form = step, 0  # before the design calls $timeformat, a time is a number of steps
    if any(m.number for m in unknown):
        uvm = [m for m in log.messages if m.by == "uvm"]
        if log.summary is None or uvm[-1].unit is not None or uvm[-1].line > log.summary.line or end.get("reason") != "finish":
            return "The times of UVM have no unit, and the run did not end with its summary, whose time would tell it"
        form = uvm[-1].places
        if any(m.number and m.places != form for m in unknown):
            return "The times of UVM have no unit, and the log prints them in more than one form"
        off = {size: abs(uvm[-1].number * size - last * step * 10 ** uvm[-1].places) for size in {step, *UNITS.values()}}
        fits = [size for size in off if off[size] == 0] or [size for size in off if size > step * 10 ** uvm[-1].places and 2 * off[size] <= size]
        if len(fits) != 1:
            return "The times of UVM have no unit, and none fits the time at which the run ended"
        size, = fits
    for one in log.messages:
        whole, whit = UNITS[one.unit] if one.unit else size if one.places == form else step, step * 10 ** one.places  # the time is one.number * whole / whit steps
        if whole <= whit:
            one.at, rest = divmod(one.number * whole, whit)
            one.to = one.at
        else:
            one.at, one.to, rest = max(0, -((whole - 2 * one.number * whole) // (2 * whit))), min(last, (2 * one.number * whole + whole) // (2 * whit)), 0
        if rest or not one.at <= one.to <= last:
            return f"The message in line {one.line} of the log has a time that is none of the run"
    return None
