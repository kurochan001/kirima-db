# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Makes samples/good, samples/bad and samples/triage, with what a reader or a checker must say of each.

The expected lines come from the values that are written here, not from a reader.
The same input gives the same bytes. usage: make_samples.py <folder>
"""
import gzip
import hashlib
import io
import json
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATERIAL = os.path.join(HERE, "samples", "material")


def material(name):
    with open(os.path.join(MATERIAL, name), "rb") as file:
        return file.read()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def spelled(value):
    """The spelling of the readers: sorted names, and \\u00XX for a control character."""
    if isinstance(value, dict):
        return "{" + ",".join(spelled(k) + ":" + spelled(value[k]) for k in sorted(value, key=lambda k: k.encode())) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(spelled, value)) + "]"
    if isinstance(value, str):
        inside = "".join(f"\\u{ord(c):04x}" if c in "\n\t" else compact(c)[1:-1] for c in value)
        return f'"{inside}"'
    return compact(value)


FIELDS = {
    "assert.attempt": [("result", "text", 0), ("expression", "text", 1), ("antecedents", "json", 1), ("antecedents_left_out", "int", 1)],
    "assert.count": [("result", "text", 0), ("count", "uint", 0)],
    "force": [("action", "text", 0), ("value", "bits", 0), ("by", "text", 0), ("after", "bits", 1)],
    "message": [("severity", "text", 0), ("text", "text", 0), ("by", "text", 0), ("id", "text", 1)],
    "message.count": [("severity", "text", 0), ("by", "text", 0), ("count", "uint", 0), ("id", "text", 1)],
    "uvm.transaction": [("name", "text", 0), ("type", "text", 0), ("parent", "int", 1), ("attributes", "json", 1)],
    "link": [("from", "json", 0), ("to", "json", 0), ("relation", "text", 0), ("certainty", "text", 0), ("by", "text", 0)],
}


class Db:
    def __init__(self, keep="all", state="closed"):
        self.files, self.logs, self.expect_streams = {}, {}, []
        self.m = {"schema": "kirima-db.run/1", "state": state, "keep": keep,
                  "writer": {"name": "make_samples", "version": "1"},
                  "features": {"required": [], "append": [], "optional": []},
                  "axes": [], "parts": [], "streams": []}

    def axis(self, **axis):
        self.m["axes"].append(axis)

    def part(self, id, role, path, raw, **more):
        self.files[path] = raw
        self.m["parts"].append({"id": id, "role": role, "path": path, **more})

    def stream(self, id, kind, records, axis=None, objects=(), kept="all", path=None, version=1, fields=None,
               before_end=(), end=True, cut=b""):
        path = path or f"{'links' if kind == 'link' else 'events'}/{id}.jsonl"
        header = {"stream": id, "kind": kind, "version": version, **({"axis": axis} if axis else {}),
                  "fields": [{"name": n, "type": t, **({"optional": True} if o else {})} for n, t, o in fields or FIELDS[kind]]}
        lines = [header, *({"def": i, **o} for i, o in enumerate(objects)), *({"n": i, **r} for i, r in enumerate(records)), *before_end]
        lines += [{"end": len(records)}] if end else []
        raw = "".join(compact(line) + "\n" for line in lines).encode() + cut
        if path.endswith(".gz"):
            packed = io.BytesIO()
            with gzip.GzipFile(fileobj=packed, mode="wb", mtime=0, filename="") as out:
                out.write(raw)
            raw = packed.getvalue()
        self.part(id, "stream", path, raw)
        self.m["streams"].append({"id": id, "kind": kind, "version": version, **({"axis": axis} if axis else {}), "part": id,
                                  "records": len(records), "kept": kept})
        said = [f"stream {id} {kind} {len(records)} records, kept {kept}"]
        for i, r in enumerate(records):
            line = f"record {id}#{i}" + "".join(f" {k}={spelled(r[k])}" for k in ("at", "to", "told", "region", "order") if k in r)
            if "object" in r:
                o = objects[r["object"]]
                line += f" object={o['type']}{spelled(o['path'])}{spelled(o['range']) if 'range' in o else ''}"
            said.append(line + " data=" + spelled(r["data"]))
        self.expect_streams += said

    def seal(self):
        for part in self.m["parts"]:
            if "path" in part and part["path"] in self.files and self.m["state"] == "closed":
                raw = self.files[part["path"]]
                part.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if self.m["state"] == "open":
            for s in self.m["streams"]:
                s.pop("records", None)
        return self

    def manifest(self):
        return (json.dumps(self.m, ensure_ascii=False, indent=1) + "\n").encode()

    def digest(self):
        return hashlib.sha256(self.manifest()).hexdigest()

    def report(self, name, **report):
        """A report of triage beside the database, which has to be sealed before."""
        report = {"schema": "kirima-db.triage/1", "of": self.digest(), **report}
        self.files[f"extensions/triage/{name}.json"] = (json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode()
        return report

    def write(self, folder, manifest=None):
        shutil.rmtree(folder, ignore_errors=True)
        for path, raw in {"manifest.json": manifest or self.manifest(), **self.files}.items():
            if raw is None:  # a file that is meant to be missing
                continue
            os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
            with open(os.path.join(folder, path), "wb") as file:
                file.write(raw)

    def expected(self, state="complete", notes=()):
        parts = [f"part {p['id']} {p['role']} {'external' if p.get('external') else 'ok'}" for p in self.m["parts"]]
        spans = [f"span {r['part']} {r['axis']} from={spelled(r['from'])} to={spelled(r['to'])}" + (f" scopes={spelled(r['scopes'])}" if "scopes" in r else "")
                 for r in self.m.get("recorded", [])]
        sources = self.m.get("sources", {"files": []})
        texts = [f"revision {spelled(sources['revision'])}"] if "revision" in sources else []
        texts += [f"source {spelled(f['file'])} {f['sha256']}" for f in sources["files"]]
        return [f"open {state}", *(f"note {n}" for n in sorted(notes)), *parts, *spans, *texts, *self.expect_streams]


def rows(name):
    return [json.loads(line) for line in material(name).decode().splitlines()]


def assert_force():
    """A run of kirimasim 0.7.3 in which a force makes an assertion fail."""
    db, log = Db(keep="failure"), rows("demo.jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/demo.fst", material("demo.fst"), axis="sim")
    db.part("design", "design", "design/demo.json", material("design.json"))
    db.part("result", "result", "attachments/result.json", material("result.json"))
    db.part("coverage", "coverage", "attachments/coverage.json", material("demo.coverage.json"))
    gnt = [{"type": "assertion", "path": ["tb", "a_gnt"], "source": {"file": "demo.sv", "line": 13}}]
    attempts = [r for r in log if r["k"] == "attempt"]
    db.stream("attempts", "assert.attempt", axis="sim", objects=gnt, kept="some", records=[
        {"at": str(r["t0"]), "to": str(r["t1"]), "region": "Observed", "object": 0, "data": {"result": "fail", "expression": r["e"]}}
        for r in attempts if r["r"] == "fail"])
    counts = []
    for result in ("pass", "vacuous", "disabled"):
        of = [r for r in attempts if r["r"] == result]
        counts.append({"at": str(min(r["t1"] for r in of)), "to": str(max(r["t1"] for r in of)), "object": 0,
                       "data": {"result": result, "count": str(len(of))}})
    db.stream("counts", "assert.count", axis="sim", objects=gnt, records=counts)
    on, off = (next(r for r in log if r["k"] == k) for k in ("force", "release"))
    db.stream("forces", "force", axis="sim", objects=[{"type": "signal", "path": on["x"].split(".")}], records=[
        {"at": str(on["t"]), "to": str(off["t"]), "object": 0, "source": {"file": on["f"], "line": on["l"]},
         "data": {"action": "force", "value": on["v"], "by": "statement", "after": off["v"]}}])
    links = [{"data": {"from": {"record": f"attempts#{i}"}, "to": {"record": "forces#0"}, "relation": "active_during",
                       "certainty": "derived", "by": "make_samples"}} for i in range(2)]
    links.append({"data": {"from": {"record": "attempts#0"}, "to": {"signal": ["tb", "gnt"], "axis": "sim", "at": "325", "point": "sampled"},
                           "relation": "reads", "certainty": "observed", "by": "make_samples"}})
    links.append({"data": {"from": {"record": "attempts#0"}, "to": {"part": "result", "pointer": "/first_error"},
                           "relation": "same_as", "certainty": "derived", "by": "make_samples"}})
    db.stream("links", "link", links)
    db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "1060", "scopes": [["tb"]]}]
    return db.seal()


def sampled():
    """At a clock edge a signal has two values. A property reads the one before the edge.

    Every attempt of a_q rests on q as sampled, and the value at the end of the same time is the other one.
    The attempts of a_future are told one clock after the time that they are judged for."""
    db, log = Db(), rows("sampled.jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/sampled.vcd", material("sampled.vcd"), axis="sim")
    names = ["a_q", "a_future"]
    lines = {"a_q": 8, "a_future": 9}
    attempts = [r for r in log if r["k"] == "attempt"]
    records = []
    for r in attempts:
        record = {"at": str(r["t0"]), "to": str(r["t1"])}
        if "told" in r:
            record["told"] = str(r["told"])
        data = {"result": r["r"], **({"expression": r["e"]} if "e" in r else {})}
        records.append({**record, "region": "Observed", "object": names.index(r["a"].split(".")[1]), "data": data})
    db.stream("attempts", "assert.attempt", records, axis="sim", kept="some", objects=[  # one had not ended
        {"type": "assertion", "path": ["tb", n], "source": {"file": "sampled.sv", "line": lines[n]}} for n in names])
    db.stream("links", "link", [
        {"data": {"from": {"record": f"attempts#{i}"}, "to": {"signal": ["tb", "q"], "axis": "sim", "at": str(r["t1"]), "point": "sampled"},
                  "relation": "reads", "certainty": "derived", "by": "make_samples"}} for i, r in enumerate(attempts) if r["a"] == "tb.a_q"])
    db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "62", "scopes": [["tb"]]}]
    return db.seal()


def antecedent():
    """One attempt in which the antecedent matched twice. The second match is the one without an answer.

    The log comes from kirimasim 0.7.3 with its extension of VPI, cbKirimasimAssertionAntecedent, before a release had it."""
    db, log = Db(), rows("antecedent.jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/antecedent.vcd", material("antecedent.vcd"), axis="sim")
    records = [{"at": str(r["t0"]), "to": str(r["t1"]), "region": "Observed", "object": 0,
                "data": {"result": r["r"], **({"expression": r["e"]} if "e" in r else {}),
                         "antecedents": [{"implication": i, "at": str(t)} for i, t in r["ante"]]}}
               for r in log if r["k"] == "attempt"]
    db.stream("attempts", "assert.attempt", records, axis="sim", objects=[
        {"type": "assertion", "path": ["tb", "a_ack"], "source": {"file": "antecedent.sv", "line": 6}}])
    db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "150", "scopes": [["tb"]]}]
    return db.seal()


def force_bits():
    """Forces of some bits, and of a concatenation, which is one record for each signal in it."""
    db, log = Db(), rows("force_bits.jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/force_bits.vcd", material("force_bits.vcd"), axis="sim")
    objects, records, held = [], [], {}
    for r in log[:-1]:
        thing = {"type": "signal", "path": r["x"].split("."), **({"range": r["range"]} if "range" in r else {})}
        if thing not in objects:
            objects.append(thing)
        key = objects.index(thing)
        if r["k"] == "force":
            held[key] = len(records)
            records.append({"at": str(r["t"]), "to": None, "object": key, "source": {"file": r["f"], "line": r["l"]},
                            "data": {"action": "force", "value": r["v"], "by": "statement"}})
        else:
            record = records[held.pop(key)]
            record["to"], record["data"]["after"] = str(r["t"]), r["v"]
    db.stream("forces", "force", records, axis="sim", objects=objects)
    db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "78", "scopes": [["tb"]]}]
    return db.seal()


def deposit():
    """A deposit gives a signal a value and does not hold it, so its record has no `to`. The values are made up."""
    db = Db()
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.stream("forces", "force", axis="sim", objects=[{"type": "signal", "path": ["tb", "dut", "count"], "range": [3, 0]}],
              records=[{"at": "20", "object": 0, "data": {"action": "deposit", "value": "1001", "by": "vpi"}}])
    return db.seal()


def paused():
    """A waveform with $dumpoff at 40 and $dumpon at 70, in the form in which kirimasim writes them. The values are made up."""
    db = Db()
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/paused.vcd", b"""$date
$end
$version
\tmade up
$end
$timescale
\t1 ns
$end
$scope module tb $end
$var reg 1 ! q $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
0!
$end
#20
1!
#40
0!
$dumpoff
x!
$end
#70
$dumpon
1!
$end
#90
0!
""", axis="sim")
    db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": a, "to": b, "scopes": [["tb"]]} for a, b in (("0", "39"), ("70", "100"))]
    return db.seal()


def uvm():
    """Transactions that UVM 2020.3.1 recorded through its own interface, in a compressed log."""
    db, log = Db(), rows("uvm.jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    opened = [r for r in log if r["k"] == "tr_open"]
    number = {r["id"]: i for i, r in enumerate(opened)}
    closed = {r["id"]: str(r["t"]) for r in log if r["k"] == "tr_close"}
    parent = {r["to"]: number[r["from"]] for r in log if r["k"] == "tr_link"}
    records = []
    for r in opened:
        data = {"name": r["name"], "type": r["type"]}
        if r["id"] in parent:
            data["parent"] = parent[r["id"]]
        attributes = [{"name": a["n"], "value": a["v"], "format": "text" if a["n"] == "label" else "hex"}
                      for a in log if a["k"] == "attr" and a["id"] == r["id"]]
        records.append({"at": str(r["t"]), "to": closed.get(r["id"]), "object": 0, "data": {**data, "attributes": attributes}})
    db.stream("transactions", "uvm.transaction", records, axis="sim", path="events/transactions.jsonl.gz",
              objects=[{"type": "component", "path": ["uvm_test_top", "sqr"]}])
    return db.seal()


def scoreboard(name="adder"):
    """A run of kirimasim 0.7.3 with UVM 2020.3.1 in which a scoreboard finds two wrong sums, or the same with the design corrected.

    The results of both runs hold exit code 0 and no error, since UVM prints its reports with $display. Only the messages tell them apart."""
    db, log = Db(keep="failure" if name == "adder" else "all"), rows(name + ".jsonl")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("result", "result", "attachments/result.json", material(name + ".result.json"))
    items = [r for r in log if r["k"] == "item"]
    reports = [r for r in log if r["k"] == "message"]
    messages = []
    for r in reports:
        data = {"severity": r["s"].removeprefix("UVM_").lower(), "text": r["m"], "by": "uvm", "id": r["id"]}
        messages.append({"at": str(r["t"]), **({"object": 0} if r["x"] else {}), **({"source": {"file": r["f"], "line": r["l"]}} if r["f"] else {}), "data": data})
    db.stream("messages", "message", messages, axis="sim", objects=[{"type": "component", "path": ["uvm_test_top", "scb"]}])
    db.stream("items", "uvm.transaction", axis="sim", objects=[{"type": "component", "path": ["uvm_test_top", "drv"]}], records=[
        {"at": str(r["t0"]), "to": str(r["t1"]), "object": 0, "data": {"name": "req", "type": "item", "attributes": [
            {"name": n, "value": r[n], "format": "hex"} for n in ("a", "b", "sum")]}} for r in items])
    if name == "adder":
        db.part("waves", "waveform", "waves/adder.vcd", material("adder.vcd"), axis="sim")
        db.part("stdout", "log", "attachments/stdout.txt", material("adder.stdout.txt"))
        printed = material("adder.stdout.txt").decode().split("\n")
        db.stream("links", "link", [
            {"data": {"from": {"record": f"messages#{i}"}, "to": {"part": "stdout", "line": next(n for n, line in enumerate(printed, 1) if r["m"] in line)},
                      "relation": "same_as", "certainty": "derived", "by": "make_samples"}} for i, r in enumerate(reports) if r["s"] == "UVM_ERROR"])
        db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "80", "scopes": [["tb"]]}]
    db.m["sources"] = {"files": [{"file": n, "sha256": hashlib.sha256(material(n)).hexdigest()} for n in (name + ".sv", "adder_tb.sv")]}
    return db.seal()


def triaged():
    """The run of scoreboard(), with a report of an AI on its failure, and a second one that answers it after another run."""
    db, corrected = scoreboard(), scoreboard("adder_fixed")
    wrong = [{"record": "messages#1"}, {"record": "messages#2"}]
    sums = [{"value": "7f"}, {"value": "01"}, {"value": "080"}]
    db.report("first", by={"kind": "ai", "model": "claude-opus-5-6"}, findings=[
        {"about": wrong, "cause": "design",
         "claim": "The adder loses the carry. Its register low has 8 bits, so bit 8 of sum is always 0.",
         "evidence": [
             {"ref": {"record": "messages#1"}, "quote": {"text": "f0 + 20: expected 110, got 010"}},
             {"ref": {"part": "stdout", "line": 3}, "quote": "ff + ff: expected 1fe, got 0fe"},
             {"ref": {"source": {"file": "adder.sv", "line": 2}}, "quote": "with the carry in bit 8"},
             {"ref": {"source": {"file": "adder.sv", "line": 5}}, "quote": "low <= a + b"}],
         "first_wrong": {"ref": {"signal": ["tb", "dut", "sum"], "axis": "sim", "at": "55", "point": "end"}, "quote": "000010000", "expected": "100010000"},
         "against": [], "open": [],
         "next": "Run again with a register of 9 bits. Both errors should be gone."},
        {"about": wrong, "cause": "testbench",
         "claim": "The driver reads sum before the design has worked it out.",
         "evidence": [{"ref": {"source": {"file": "adder_tb.sv", "line": 73}}, "quote": "req.sum = v.sum"}],
         "against": [{"ref": {"record": "items#1"}, "quote": {"attributes": sums}}], "open": [],
         "next": "Read sum one clock later. If this is the cause, both errors go away without a change of the design."}])
    db.report("second", by={"kind": "ai", "model": "claude-opus-5-6"}, answers=[
        {"finding": "first#0", "answer": "confirmed", "why": "With adder_fixed.sv, whose register has 9 bits, the scoreboard compares the same 4 sums and finds none wrong.",
         "evidence": [{"ref": {"run": corrected.digest()}}]},
        {"finding": "first#1", "answer": "refuted", "why": "The driver reads each sum after the same time, and those without a carry are right.",
         "evidence": [{"ref": {"record": "items#1"}, "quote": {"attributes": sums}}]}])
    return db


def printed(name="printed"):
    """A run of kirimasim 0.7.4 with UVM 2020.3.1 whose messages stand in the printed log, and the same test with the design corrected.

    An error of the scoreboard has the table of the item after its first line. Of the run that passed, `summary` keeps how many messages
    there were, and the last one of each object and ID. Its log lies elsewhere, and the digest says which one it is. What the messages say
    comes from within UVM; the log gives their lines alone."""
    passed = name != "printed"
    db, truth = Db(keep="summary" if passed else "failure"), rows(name + ".jsonl")
    log = material(name + ".stdout.txt").decode().split("\n")[:-1]
    warning = {"t": 1, "s": "UVM_WARNING", "x": "tb", "m": "the adder has no reset, so its first sum is not known", "f": "printed_tb.sv", "l": 140}
    truth.insert(1, warning)  # of the module tb, which UVM does not know of
    objects, records, line = [], [], 0
    for r in truth:
        first = r["m"].split("\n")[0]
        line = next(n for n, text in enumerate(log, 1) if n > line and (f"warning: {first} [tb @ " if r is warning else f"[{r['id']}] {first}") in text)
        r["line"] = line
    for r, after in zip(truth, [*(r["line"] for r in truth[1:]), len(log) + 1]):
        lines = after - r["line"]
        assert lines == 1 + r["m"].count("\n") or r is truth[-1], r  # after the last one, the simulator says that it ends
        thing = {"type": "scope", "path": ["tb"]} if r is warning else \
            {"type": "sequence", "path": [*r["x"].split("."), r["c"]]} if r["c"] == "s" else {"type": "component", "path": r["x"].split(".")}
        if r["x"] and thing not in objects:
            objects.append(thing)
        records.append({"at": str(1000 * r["t"]), **({"object": objects.index(thing)} if r["x"] else {}), **({"source": {"file": r["f"], "line": r["l"]}} if r["f"] else {}),
                        "data": {"severity": r["s"].removeprefix("UVM_").lower(), "text": r["m"].split("\n")[0], "by": "task" if r is warning else "uvm",
                                 **({"id": r["id"]} if "id" in r else {}), "printed": {"part": "log", "line": r["line"], "lines": lines}}})
    db.axis(id="sim", kind="ticks", precision="1ps")
    db.part("result", "result", "attachments/result.json", material(name + ".result.json"))
    fields, raw = [*FIELDS["message"], ("printed", "json", 1)], material(name + ".stdout.txt")
    if not passed:
        db.part("waves", "waveform", "waves/printed.fst", material("printed.fst"), axis="sim")
        db.part("log", "log", "attachments/log.txt", raw)
        db.stream("messages", "message", records, axis="sim", objects=objects, fields=fields)
        db.m["recorded"] = [{"part": "waves", "axis": "sim", "from": "0", "to": "60000"}]
    else:
        db.m["parts"].append({"id": "log", "role": "log", "external": True, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})

        def of(record):
            return record.get("object"), record["data"].get("id")

        last = {of(record): record for record in records}
        db.stream("messages", "message", [r for r in records if last[of(r)] is r], axis="sim", objects=objects, fields=fields, kept="some")
        alike = {}
        for r in records:
            alike.setdefault((*of(r), r["data"]["severity"]), []).append(r)
        db.stream("counts", "message.count", axis="sim", objects=objects, records=[
            {"at": few[0]["at"], "to": few[-1]["at"], **({"object": few[0]["object"]} if "object" in few[0] else {}),
             "data": {"severity": few[0]["data"]["severity"], "by": few[0]["data"]["by"], "count": str(len(few)), **({"id": few[0]["data"]["id"]} if "id" in few[0]["data"] else {})}}
            for few in alike.values()])
    files = ("adder_fixed.sv" if passed else "adder.sv", "printed_tb.sv")
    db.m["sources"] = {"files": [{"file": n, "sha256": hashlib.sha256(material(n)).hexdigest()} for n in files]}
    return db.seal()


def interrupted():
    """The writer stopped in the middle of a line."""
    db = Db(state="open")
    db.axis(id="sim", kind="ticks", precision="10ps")
    db.stream("attempts", "assert.attempt", axis="sim", kept="some", end=False, cut=b'{"n":2,"at":"30","obj',
              objects=[{"type": "assertion", "path": ["tb", "a"]}],
              records=[{"at": str(10 * i), "to": str(10 * i + 5), "object": 0, "data": {"result": "fail"}} for i in range(2)])
    return db.seal()


def opened():
    """The writer has just begun: one log holds its header, and the other nothing yet."""
    db = Db(keep="failure", state="open")
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.stream("attempts", "assert.attempt", [], axis="sim", kept="some", end=False)
    db.stream("forces", "force", [], axis="sim", end=False)
    db.files["events/forces.jsonl"] = b""
    return db.seal()


def axes():
    """Each kind of axis, a map between two of them, and names that need care."""
    db = Db()
    db.axis(id="sim", kind="ticks", precision="1ps")
    db.axis(id="formal", kind="samples", clock={"path": ["tb", "clk"], "edge": "posedge"})
    db.axis(id="spice", kind="seconds")
    db.axis(id="fmi", kind="superdense")
    db.axis(id="temperature", kind="quantity", quantity="temperature", unit="degC")
    db.m["maps"] = [{"from": "formal", "to": "sim", "scale": 10, "offset": 5, "point": "sampled"}]
    fields = [("note", "text", 0), ("x", "number", 1), ("flag", "bool", 1), ("bits", "bits", 1), ("whole", "int", 1)]
    odd = [{"type": "signal", "path": ["tb", "g[3]", "a.b", "名前", 'q"\\']}, {"type": "signal", "path": ["tb", "s"], "source": {"file": "", "line": 1}}]
    db.stream("steps", "example.step", fields=fields, axis="sim", objects=odd, records=[
        {"at": "18446744073709551615", "to": None, "region": "Re-NBA", "order": 7, "object": 0, "data": {"note": "last tick\nof 64 bits", "bits": "01xz"}},
        {"at": "0", "to": "0", "object": 1, "data": {"note": "", "flag": False, "whole": -9007199254740991}}])
    db.stream("samples", "example.step", fields=fields, axis="formal", records=[{"at": 0, "to": 3, "data": {"note": "k"}}])
    db.stream("points", "example.step", fields=fields, axis="spice", records=[
        {"at": 1.03e-09, "to": 1.5e-09, "data": {"note": "V(out)", "x": 0.1}}, {"at": 2.5, "data": {"note": "s", "x": -1e-300}}])
    db.stream("events", "example.step", fields=fields, axis="fmi", records=[
        {"at": [0.5, 0], "to": [0.5, 2], "data": {"note": "event iterations"}}])
    db.stream("sweep", "example.step", fields=fields, axis="temperature", records=[{"at": -40, "to": 125.0, "data": {"note": "range"}}])
    db.stream("untimed", "example.step", fields=fields, records=[{"data": {"note": "no time"}}])
    return db.seal()


def newer():
    """What a later writer may add without a new schema."""
    db = Db()
    db.m["features"].update(append=["signed-manifest"], optional=["thumbnails"])
    db.m["note"] = "a member that this version does not know"
    db.axis(id="sim", kind="ticks", precision="1ns", color="blue")
    db.part("preview", "thumbnail", "other/preview.bin", b"\0\1")
    deepest = []
    for _ in range(62):  # with the record, 64 levels: the most there may be
        deepest = [deepest]
    db.stream("races", "race.pair", axis="sim", fields=[("first", "text", 0)], records=[{"at": "5", "data": {"first": "w"}, "extra": deepest}])
    db.stream("forces", "force", version=2, axis="sim", before_end=[{"checkpoint": 1}],
              records=[{"at": "1", "to": None, "data": {"action": "force", "value": "1", "by": "statement", "reason": "a new field"}}])
    db.stream("links", "link", [{"data": {"from": {"record": "forces#0"}, "to": {"cell": "A1"}, "relation": "x", "certainty": "candidate", "by": "t"}},
                                {"data": {"from": {"record": "forces#1"}, "to": {"part": "gone"}, "relation": "x", "certainty": "candidate", "by": "t"}}])
    db.files["other/readme.txt"] = b"not in the manifest\n"
    db.files["extensions/latency/extension.json"] = b"{}\n"
    return db.seal()


def slips():
    """What a writer can get wrong and a reader still reads: it notes a value, a parent, lines and pointers, and a waveform without a span."""
    db = Db()
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("waves", "waveform", "waves/run.vcd", material("force_bits.vcd"), axis="sim")
    db.part("result", "result", "attachments/result.json", material("result.json"))
    db.stream("attempts", "assert.attempt", axis="sim", records=[{"at": "10", "to": "20", "data": {"result": "failed"}}])
    db.stream("messages", "message", axis="sim", fields=[("severity", "text", 1), *FIELDS["message"][1:], ("printed", "json", 1)], records=[
        {"at": "20", "data": {"severity": "UVM_ERROR", "text": "t", "by": "uvm"}}, {"at": "20", "data": {"text": "UVM_ERROR: t", "by": "uvm"}},
        {"at": "20", "data": {"severity": "error", "text": "t", "by": "uvm", "printed": {"part": "result", "line": 1, "lines": 2}}}])
    db.stream("transactions", "uvm.transaction", axis="sim", records=[{"at": "10", "to": "20", "data": {"name": "t", "type": "item", "parent": 7}}])
    db.stream("links", "link", [
        {"data": {"from": {"record": "attempts#0"}, "to": {"part": "result", **place}, "relation": "same_as", "certainty": certainty, "by": "t"}}
        for place, certainty in (({"pointer": "/no/such"}, "guess"), ({"pointer": "first_error"}, "derived"), ({"line": 2}, "derived"), ({"line": 0}, "derived"),
                                 ({"record": "attempts#0"}, "derived"))])
    return db.seal()


def summary():
    """What `summary` keeps, with the design in a shared store. The result is the one of assert-force."""
    db = Db(keep="summary")
    db.part("result", "result", "attachments/result.json", material("result.json"))
    raw = material("design.json")
    db.m["parts"].append({"id": "design", "role": "design", "external": True, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return db.seal()


def base():
    db = Db()
    db.axis(id="sim", kind="ticks", precision="1ns")
    db.part("result", "result", "attachments/result.json", b"{}\n")
    db.stream("attempts", "assert.attempt", axis="sim", objects=[{"type": "assertion", "path": ["tb", "a"]}],
              records=[{"at": "10", "to": "20", "object": 0, "data": {"result": "fail"}}, {"at": "30", "to": "40", "object": 0, "data": {"result": "pass"}}])
    return db.seal()


def bad():
    """name -> (database, manifest bytes or None, the lines before the parts). One fault in each."""
    made = {}
    log = "events/attempts.jsonl"

    def manifest(name, change, code):
        db = base()
        change(db.m)
        made[name] = db, None, [f"open refused {code}"]

    def text(name, old, new, code):
        db = base()
        raw = json.dumps(db.m, indent=1) + "\n"
        assert old in raw, name
        made[name] = db, raw.replace(old, new, 1).encode(), [f"open refused {code}"]

    def file(name, path, raw, code):
        db = base()
        db.files[path] = raw
        made[name] = db, None, ["open incomplete", f"error {code}"]

    def line(name, old, new, code):
        db = base()
        assert db.files[log].count(old) == 1, name
        db.files[log] = db.files[log].replace(old, new)
        made[name] = db.seal(), None, ["open incomplete", f"error {code}"]

    text("manifest-twice", '"state": "closed",', '"state": "closed",\n "state": "open",', "manifest-json")
    text("manifest-cut", "\n}\n", "\n", "manifest-json")
    text("schema-newer", "kirima-db.run/1", "kirima-db.run/2", "schema")
    manifest("feature-required", lambda m: m["features"]["required"].append("encrypted"), "feature")
    manifest("field-missing", lambda m: m.pop("keep"), "manifest-field")
    manifest("field-wrong", lambda m: m["parts"][0].update(bytes="3"), "manifest-field")
    manifest("axis-unknown", lambda m: m["streams"][0].update(axis="simulation"), "manifest-field")
    manifest("part-without-stream", lambda m: m["streams"].clear(), "manifest-field")
    manifest("source-twice", lambda m: m.update(sources={"files": [{"file": "tb.sv", "sha256": d * 64} for d in "01"]}), "manifest-field")
    manifest("span-on-another-axis", lambda m: (m["axes"].append({"id": "formal", "kind": "samples"}), m.update(
        recorded=[{"part": "attempts", "axis": "formal", "from": 0, "to": 9}])), "manifest-field")
    manifest("map-without-point", lambda m: (m["axes"].append({"id": "formal", "kind": "samples"}), m.update(
        maps=[{"from": "formal", "to": "sim", "scale": 10, "offset": 5}])), "manifest-field")
    manifest("path-outside", lambda m: m["parts"][0].update(path="../result.json"), "path")
    manifest("path-absolute", lambda m: m["parts"][0].update(path="/tmp/result.json"), "path")
    manifest("part-twice", lambda m: m["parts"].append({**m["parts"][0], "path": "attachments/second.json"}), "duplicate-id")
    manifest("path-case", lambda m: m["parts"].append({**m["parts"][0], "id": "second", "path": "attachments/RESULT.json"}), "duplicate-id")
    file("part-missing", "attachments/result.json", None, "part-missing result")
    file("part-longer", "attachments/result.json", b"{ }\n", "part-size result")
    file("part-changed", "attachments/result.json", b"[]\n", "part-digest result")
    line("log-not-json", b'"at":"30"', b'"at":30"', "log-line attempts:4")
    line("log-nan", b'"at":"30"', b'"at":NaN', "log-line attempts:4")
    line("log-other-stream", b'"stream":"attempts"', b'"stream":"attempt"', "log-header attempts:1")
    line("log-gap", b'"n":1', b'"n":2', "log-number attempts:4")
    line("log-object-unknown", b'"to":"40","object":0', b'"to":"40","object":1', "log-object attempts:4")
    line("log-time-number", b'"at":"30"', b'"at":30', "log-time attempts:4")
    line("log-time-backwards", b'"to":"40"', b'"to":"29"', "log-time attempts:4")
    line("log-told-early", b'"to":"40"', b'"to":"40","told":"39"', "log-time attempts:4")
    line("log-time-65-bits", b'"at":"30"', b'"at":"18446744073709551616"', "log-time attempts:4")
    line("log-order-54-bits", b'"at":"30"', b'"order":9007199254740992,"at":"30"', "log-time attempts:4")
    line("log-too-deep", b'"at":"30"', b'"x":' + b"[" * 64 + b"]" * 64 + b',"at":"30"', "log-line attempts:4")
    line("log-field-missing", b'{"result":"pass"}', b"{}", "log-field attempts:4")
    line("log-no-end", b'{"end":2}\n', b"", "log-end attempts:5")
    line("log-end-count", b'{"end":2}\n', b'{"end":3}\n', "log-end attempts:5")
    line("log-after-end", b'{"end":2}\n', b'{"end":2}\n{"note":1}\n', "log-end attempts:6")
    line("log-cut", b'{"end":2}\n', b'{"end":2}', "log-end attempts:5")
    db = base()
    db.files["manifest.json"] = None
    made["manifest-missing"] = db, None, ["open refused manifest-missing"]
    db = base()
    db.m["streams"][0]["records"] = 3
    made["log-records-differ"] = db, None, ["open incomplete", "error log-end attempts:5"]
    db = base()
    db.m["parts"][1]["path"] = log + ".gz"
    db.files[log + ".gz"] = db.files.pop(log)
    made["log-not-gzip"] = db.seal(), None, ["open incomplete", "error log-gzip attempts"]
    return made


def reports():
    """name -> (the bytes of a report on good/scoreboard.ksdb, the lines of `check` with the sources at hand and without pywellen).
    One fault in all but the first."""
    db = triaged()
    first, second = (json.loads(db.files[f"extensions/triage/{name}.json"]) for name in ("first", "second"))
    made = {"holds": (first, ["report holds ok", "note not-checked /findings/0/first_wrong"])}

    def fault(name, change, code, report=first, shown=None, notes=("not-checked /findings/0/first_wrong",)):
        changed = json.loads(json.dumps(report))
        change(changed)
        made[name] = changed, [f"report {shown or name} wrong", *(f"error {c}" for c in ([code] if isinstance(code, str) else code)), *(f"note {n}" for n in notes)]

    def evidence(report, n=0):
        return report["findings"][0]["evidence"][n]

    fault("Capital", lambda r: None, "report-name", shown='"Capital"', notes=())
    fault("schema-other", lambda r: r.update(schema="kirima-db.triage/2"), "report-schema /schema", notes=())
    fault("database-other", lambda r: r.update(of="0" * 64), "report-other /of", notes=())
    fault("cause-other", lambda r: r["findings"][0].update(cause="rtl"), "report-field /findings/0/cause")
    fault("evidence-empty", lambda r: r["findings"][0].update(evidence=[]), "report-field /findings/0/evidence")
    fault("unknown-without-open", lambda r: r["findings"][0].update(cause="unknown"), "report-field /findings/0/open")
    fault("against-left-out", lambda r: r["findings"][0].pop("against"), "report-field /findings/0/against")
    fault("first-wrong-too-late", lambda r: (r["findings"][0]["first_wrong"]["ref"].update(at="75"), r["findings"][0]["first_wrong"].update(quote="011111110")),
          "report-field /findings/0/first_wrong")
    fault("person-with-name", lambda r: r.update(by={"kind": "person", "name": "A. Person"}), "report-field /by/name")
    fault("ref-in-words", lambda r: evidence(r).update(ref="messages#1"), "ref-unknown /findings/0/evidence/0")
    fault("record-made-up", lambda r: evidence(r).update(ref={"record": "messages#9"}), "ref-missing /findings/0/evidence/0")
    fault("quote-left-out", lambda r: evidence(r).pop("quote"), "quote-missing /findings/0/evidence/0")
    fault("quote-made-up", lambda r: evidence(r)["quote"].update(text="f0 + 20: expected 110, got 000"), "quote-wrong /findings/0/evidence/0")
    fault("line-next", lambda r: evidence(r, 3)["ref"]["source"].update(line=4), "quote-wrong /findings/0/evidence/3")
    fault("confirmed-by-word", lambda r: r["answers"][0].update(evidence=[evidence(first)]), "answer-unproven /answers/0", second, notes=())
    fault("confirmed-by-itself", lambda r: r["answers"][0].update(evidence=[{"ref": {"run": db.digest()}}]), "answer-unproven /answers/0", second, notes=())
    fault("confirmed-in-name", lambda r: r["answers"][0].update(evidence=[{**evidence(first), "ref": {"record": "messages#1", "run": None}}]),
          ("answer-unproven /answers/0", "ref-unknown /answers/0/evidence/0"), second, notes=())
    fault("finding-made-up", lambda r: r["answers"][0].update(finding="first#2"), "ref-missing /answers/0/finding", second, notes=("not-checked /answers/0/evidence/0",))
    raw = {name: ((json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode(), lines) for name, (report, lines) in made.items()}
    raw["not-json"] = raw["holds"][0].replace(b'"by": {', b'"by": ', 1), ["report not-json wrong", "error report-json"]
    return raw


def archive(folder, path, extra=(), folders=False, way=zipfile.ZIP_STORED):
    files = {}
    for root, _, names in os.walk(folder):
        at = "" if root == folder else os.path.relpath(root, folder).replace(os.sep, "/") + "/"
        if at and folders:
            files[at] = b""
        for name in names:
            with open(os.path.join(root, name), "rb") as file:
                files[at + name] = file.read()
    with zipfile.ZipFile(path, "w") as out:
        for name in sorted(files, key=lambda n: (n != "manifest.json", n)):
            out.writestr(zipfile.ZipInfo(name), files[name], way)
        for name, raw in extra:
            out.writestr(zipfile.ZipInfo(name), raw)


def make(root):
    def say(folder, name, lines):
        with open(os.path.join(root, folder, name + ".expected"), "w", encoding="utf-8", newline="\n") as file:
            file.write("\n".join(lines) + "\n")

    for folder in ("good", "bad", "triage"):
        shutil.rmtree(os.path.join(root, folder), ignore_errors=True)
        os.makedirs(os.path.join(root, folder))
    good = {
        "assert-force": (assert_force(), "complete", ()),
        "sampled": (sampled(), "complete", ()),
        "antecedent": (antecedent(), "complete", ()),
        "force-bits": (force_bits(), "complete", ()),
        "deposit": (deposit(), "complete", ()),
        "paused": (paused(), "complete", ()),
        "uvm": (uvm(), "complete", ()),
        "scoreboard": (triaged(), "complete", ()),
        "scoreboard-fixed": (scoreboard("adder_fixed"), "complete", ()),
        "printed": (printed(), "complete", ()),
        "printed-fixed": (printed("printed_fixed"), "complete", ()),
        "summary": (summary(), "complete", ()),
        "axes": (axes(), "complete", [f"kind-unknown {s}" for s in ("steps", "samples", "points", "events", "sweep", "untimed")]),
        "newer": (newer(), "complete", ("feature-append signed-manifest", "feature-optional thumbnails", "role-unknown preview",
                                        "kind-unknown races", "kind-version forces", "line-unknown forces", "field-undeclared forces",
                                        "ref-unknown links", "ref-missing links", "value-unknown links", "file-unlisted other/readme.txt")),
        "slips": (slips(), "complete", ("span-unknown waves", "value-unknown attempts", "value-unknown messages", "field-missing messages",
                                        "ref-missing messages", "ref-missing transactions", "value-unknown links", "ref-missing links", "ref-unknown links")),
        "interrupted": (interrupted(), "incomplete", ("not-closed manifest", "cut-line attempts")),
        "opened": (opened(), "incomplete", ("not-closed manifest",)),
    }
    for name, (db, state, notes) in good.items():
        db.write(os.path.join(root, "good", name + ".ksdb"))
        say("good", name, db.expected(state, notes))
    archive(os.path.join(root, "good", "assert-force.ksdb"), os.path.join(root, "good", "one-file.ksdb"))
    say("good", "one-file", good["assert-force"][0].expected())
    archive(os.path.join(root, "good", "summary.ksdb"), os.path.join(root, "good", "one-file-folders.ksdb"), folders=True)
    say("good", "one-file-folders", good["summary"][0].expected())
    for name, (db, manifest, lines) in bad().items():
        db.write(os.path.join(root, "bad", name + ".ksdb"), manifest)
        say("bad", name, lines)
    archive(os.path.join(root, "good", "summary.ksdb"), os.path.join(root, "bad", "archive-outside.ksdb"), [("../outside.txt", b"x")])
    say("bad", "archive-outside", ["open refused archive"])
    archive(os.path.join(root, "good", "summary.ksdb"), os.path.join(root, "bad", "archive-bzip2.ksdb"), way=zipfile.ZIP_BZIP2)
    say("bad", "archive-bzip2", ["open refused archive"])
    for name, (raw, lines) in reports().items():
        with open(os.path.join(root, "triage", name + ".json"), "wb") as file:
            file.write(raw)
        say("triage", name, lines)


if __name__ == "__main__":
    make(sys.argv[1] if len(sys.argv) == 2 else sys.exit("usage: make_samples.py <folder>"))
