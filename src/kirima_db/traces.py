# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""From a formal check to its waveform. Time on a witness and time on a replay need different maps."""
import mmap
import re
import struct

from kirima_db import spans
from kirima_db.events import UNITS
from kirima_db.reader import BIG

FIELDS = [{"name": name, "type": "json" if name in ("from", "to") else "text"} for name in ("from", "to", "relation", "certainty", "by")]
PRECISIONS = {count * unit: f"{count}{name}" for name, unit in UNITS.items() for count in (1, 10, 100)}
STAMP = re.compile(rb"^#([0-9]+)\s*$", re.M)


def mapping(scale, offset, point):
    scale, offset = int(scale), int(offset)
    if not (1 <= scale <= BIG and -BIG <= offset <= BIG and point in ("sampled", "end")):
        raise ValueError("expected a positive scale, an offset and sampled or end")
    return {"scale": scale, "offset": offset, "point": point}


def vcd_times(file, replay):
    info = spans.vcd(file)
    if not info:
        raise ValueError("cannot read the times of the VCD")
    with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        head = raw[:raw.find(b"$enddefinitions")]
        informal = re.match(rb"\$comment informal trace of [^\r\n]+: ([0-9]+) cycles \$end", head)
        replay = replay and b"$scope module kirimasim_unr_replay $end" in head
        last, regular = -1, True
        for i, stamp in enumerate(STAMP.finditer(raw, len(head))):
            tick = int(stamp[1])
            if tick < last or tick >= 10**20:
                raise ValueError("invalid VCD time")
            last, regular = tick, regular and tick == 5 * i
        if last < 0:
            raise ValueError("missing VCD times")
        known = None
        if regular and info[2] == UNITS["ns"] and not info[1]:
            if informal and last == 10 * int(informal[1]):
                known = mapping(10, 0, "end")
            elif replay and last > 0 and last % 10 == 0:
                known = mapping(10, 5, "sampled")
        return info, last, known


def waveform(db, part, target, timing, replay=False):
    """Keep only spans the file itself shows. It can end before the run did."""
    path = db.place(target)
    with open(path, "rb") as file:
        if target.lower().endswith(".fst"):
            if file.read(9) != b"\0" + struct.pack(">Q", 329):
                raise ValueError("invalid FST header")
            try:
                info, known = spans.fst(file), None
                file.seek(17)
                last = struct.unpack(">Q", file.read(8))[0]
            except (struct.error, IndexError, OverflowError):
                raise ValueError("invalid FST") from None
        else:
            info, last, known = vcd_times(file, replay)
    precision = PRECISIONS.get(info[2])
    if not precision or info[0] > last:
        raise ValueError("invalid waveform times")
    if known and timing and known != timing:
        raise ValueError("the supplied map disagrees with the trace")
    axis = f"ticks-{part}"
    db.m["axes"].append({"id": axis, "kind": "ticks", "precision": precision})
    for start, end in spans.spans(path, precision, last) or []:
        db.m.setdefault("recorded", []).append({"part": part, "axis": axis, "from": str(start), "to": str(end)})
    if timing or known:
        samples = f"samples-{part}"
        db.m["axes"].append({"id": samples, "kind": "samples"})
        db.m.setdefault("maps", []).append({"from": samples, "to": axis, **(timing or known)})
    return axis


def link(part, key, index, replay, supplied):
    return {"data": {"from": {"part": part}, "to": {"part": "unr" if key == "results" else "formal", "pointer": f"/{key}/{index}"},
                     "relation": "replay_of" if replay else "made_from", "certainty": "candidate" if supplied else "observed", "by": "kirima-db"}}
