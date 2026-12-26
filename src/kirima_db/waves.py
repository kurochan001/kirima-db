# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The values of signals, from the waveforms of a run database.

They are read with pywellen (https://pypi.org/project/pywellen/), which nothing else in this repository needs. Without
it, `READS` is false and no value is known. It was tried with version 0.25.7, on FST and on VCD files.
"""
import os
import re

from kirima_db.reader import TYPES, Number, time_key

try:
    import pywellen
except ImportError:
    pywellen = None

READS = pywellen is not None
UNITS = {"s": 15, "ms": 12, "us": 9, "ns": 6, "ps": 3, "fs": 0}  # as powers of ten of a femtosecond


def length(step):
    """The length of a step of time, such as 10ns, in femtoseconds. None when it is not known."""
    found = re.fullmatch(r"([0-9]+) ?([a-z]+)", str(step))
    return int(found[1]) * 10 ** UNITS[found[2]] if found and found[2] in UNITS else None


def bare(name):
    """A name without the mark of an escaped identifier, as the database writes it."""
    return name[1:].rstrip(" ") if name.startswith("\\") else name


class Wave:
    """A waveform on an axis of ticks."""

    def __init__(self, id, path, axis, spans):
        self.id, self.axis = id, axis["id"]
        self.spans = [tuple(time_key("ticks", span[key]) for key in ("from", "to")) for span in spans]
        self.file = pywellen.Waveform(path)
        self.tick, self.step = length(axis["precision"]), length(self.file.timescale)
        if not self.step or self.step % self.tick:  # a change could then lie between two times of the axis
            raise ValueError(f"its steps of {self.file.timescale} do not fit the axis")

    def look(self, names):
        """The signal that a path of names means, or None, and the scopes that it means."""
        above = [self.file]
        for name in names[:-1]:
            above = [scope for one in above for scope in one.scopes() if bare(scope.name) == name]
        signals = [var for one in above for var in one.vars() if bare(var.name) == names[-1]]
        return signals[0] if len(signals) == 1 else None, [scope for one in above for scope in one.scopes() if bare(scope.name) == names[-1]]

    def known(self, time, point):
        """Whether the waveform says what stands there. `sampled` at a time is the value at the end of the time before."""
        time -= point == "sampled"
        return time >= 0 and (not self.spans or any(first <= time <= last for first, last in self.spans))

    def changes_until(self, signal, time):
        """How many changes there are up to the end of a time."""
        low, high = 0, len(signal)
        while low < high:
            middle = (low + high) // 2
            if signal[middle][0] * self.step <= time * self.tick:
                low = middle + 1
            else:
                high = middle
        return low

    def value(self, var, time, point):
        """Bits, a float, or another text in a list. None when it is not known."""
        if not self.known(time, point):
            return None
        signal = var.signal
        count = self.changes_until(signal, time - (point == "sampled"))
        value = spelled(var, signal[count - 1][1]) if count else None
        return None if not self.spans and isinstance(value, str) and set(value) == {"x"} else value  # it may stand for a pause

    def changes(self, var, begin, end):
        """Each time from `begin` to `end` at which the signal changes."""
        signal, last = var.signal, None
        number = self.changes_until(signal, begin - 1) if begin else 0
        while number < len(signal) and (time := signal[number][0] * self.step // self.tick) <= end:
            if time != last:  # a file may give several values for one time, and the last one holds
                yield time
            last, number = time, number + 1


def spelled(var, value):
    if isinstance(value, float) or var.is_real:
        return float(value)
    if var.is_string:
        return [str(value)]
    width = var.bitwidth or 1
    text = format(value, "b") if isinstance(value, int) else str(value).lower()
    text = text.rjust(width, text[0] if text[:1] in ("x", "z") else "0")
    return text if TYPES["bits"](text) else [text]  # a waveform of VHDL has other letters too


class Waves:
    """The waveforms of a database that can be read here, each opened when it is first asked for."""

    def __init__(self, db):
        self.db, self.opened, self.broken = db, {}, {}

    def all(self):
        db, axes = self.db, {a["id"]: a for a in self.db.m["axes"]}
        for part in db.m["parts"] if READS else ():
            id, spans = part["id"], [r for r in db.m.get("recorded", []) if r["part"] == part["id"]]
            axis = axes.get(part.get("axis") or next((r["axis"] for r in spans), None))
            if part["role"] != "waveform" or id not in db.sound or id in self.broken or not axis or axis["kind"] != "ticks":
                continue
            if id not in self.opened:
                try:
                    self.opened[id] = Wave(id, os.path.join(db.folder, *part["path"].split("/")), axis, spans)
                except (KeyboardInterrupt, SystemExit, MemoryError):
                    raise
                except BaseException as why:  # a panic of pywellen is no Exception
                    self.broken[id] = str(why).split("\n")[0]
                    continue
            yield self.opened[id]

    def value(self, ref):
        """What a reference to a signal at a time leads to. None when that cannot be told from here: which bits a `range` means
        depends on the declaration, which pywellen does not give."""
        values = []
        for wave in self.all():
            if wave.axis == ref["axis"] and "range" not in ref:
                var, _ = wave.look(ref["signal"])
                if var is not None:
                    values.append(wave.value(var, time_key("ticks", ref["at"]), ref["point"]))
        values = [value for value in values if value is not None and not isinstance(value, list)]
        return values[0] if values and values.count(values[0]) == len(values) else None


def agrees(quote, value):
    """Whether a quote, bits or a number, is this value. A number may also mean the bits as a two's complement."""
    if isinstance(value, float):
        return isinstance(quote, Number) and float(quote) == value
    if isinstance(quote, str):
        return quote == value
    whole = re.fullmatch(r"-?[0-9]+", quote.text) and not set(value) & set("xz")
    return bool(whole) and int(quote.text) in (int(value, 2), int(value, 2) - 2 ** len(value))
