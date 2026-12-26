# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""From when to when a waveform of kirimasim holds values, for `recorded` in the manifest (docs/spec/FORMAT.md, section 4).

The file tells when it begins, and when it pauses. It ends with the last change, so the end of the run comes from the result.
"""
import mmap
import re
import struct

from kirima_db.events import length


def spans(path, precision, last):
    """The first and the last step of each stretch, for a run that ended at the step `last`. None when the file does not tell."""
    try:
        with open(path, "rb") as file:
            begin = file.read(9)
            found = fst(file) if begin == b"\0" + struct.pack(">Q", 329) else vcd(file) if begin.lstrip()[:1] == b"$" else None
    except (OSError, ValueError, struct.error, IndexError):
        return None
    if found is None:
        return None
    first, turns, step = found
    tick = length(precision)
    if not tick or not step or step % tick:
        return None
    out, first = [], first * step // tick
    for on, time in [*((on, time * step // tick) for on, time in turns), (False, last + 1)]:
        if on and first is None:
            first = time  # $dumpon writes the values at the end of its time
        elif not on and first is not None:
            if first <= min(time - 1, last):  # and $dumpoff those of x
                out.append((first, min(time - 1, last)))
            first = None
    return out


def fst(file):
    """The beginning of an FST file, each turn of $dumpon and $dumpoff, and the length of its step."""
    head = file.read(321)
    first, step, turns, at = struct.unpack(">Q", head[:8])[0], struct.unpack("b", head[64:65])[0], [], 330
    size = file.seek(0, 2)
    if len(head) != 321:
        raise ValueError("a header that is cut")
    while at < size:
        file.seek(at)
        kind, more = struct.unpack(">BQ", file.read(9))
        if not 8 <= more < size - at:
            raise ValueError("a block that does not end in the file")
        if kind == 2:  # a list of turns, each with the time since the one before
            turns = blackouts(file.read(more - 8))
        at += 1 + more
    return first, turns, 10 ** (step + 15) if step >= -15 else None


def blackouts(raw):
    def number(at):
        value = shift = 0
        while True:
            value |= (raw[at] & 127) << shift
            at, shift = at + 1, shift + 7
            if raw[at - 1] < 128:
                return value, at

    (count, at), time, out = number(0), 0, []
    for _ in range(count):
        on = raw[at] != 0
        more, at = number(at + 1)
        time += more
        out.append((on, time))
    return out


def vcd(file):
    """The same of a VCD file."""
    with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        head = raw.find(b"$enddefinitions")
        scale = re.search(rb"\$timescale\s+(1|10|100)\s*([munpf]?s)\s+\$end", raw[:max(head, 0)])
        first = re.compile(rb"^#([0-9]+)", re.M).search(raw, max(head, 0))
        if head < 0 or not scale or not first or raw.find(b"$comment the dump limit of", head) >= 0:
            return None
        turns = []
        for turn in re.compile(rb"^\$dump(off|on)\b", re.M).finditer(raw, head):
            time = re.compile(rb"\n#([0-9]+)").match(raw, max(0, raw.rfind(b"\n#", 0, turn.start())))
            if not time:
                return None  # the file is damaged
            turns.append((turn[1] == b"on", int(time[1])))
        return int(first[1]), turns, length((scale[1] + scale[2]).decode())
