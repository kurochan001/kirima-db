# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Reads a run database (docs/spec/FORMAT.md) and says what it holds.

A reader for checking the format, with the standard library only. The other one,
tools/reader_cpp/ksdb_dump.cpp, was written from the same text and prints the same lines.
"""
import contextlib
import hashlib
import io
import json
import math
import os
import re
import tempfile
import zipfile
import zlib

SCHEMA = "kirima-db.run/1"
BIG = 2**53 - 1
MAX_LINE = 1 << 20
MAX_DEPTH = 64
FEATURES = {"required": set(), "append": set(), "optional": set()}
ROLES = {"stream", "waveform", "design", "result", "coverage", "formal", "log", "attachment"}
KINDS = {"assert.attempt": 1, "assert.count": 1, "force": 1, "message": 1, "message.count": 1, "uvm.transaction": 1, "link": 1}
RESULTS = {"pass", "vacuous", "fail", "disabled", "killed", "pending"}
SEVERITIES = {"info", "warning", "error", "fatal"}
REPORTERS = {"task", "uvm", "tool", "unknown"}
MEMBERS = {  # what sections 7 and 8 say of a member of the data: whether each record has it, and its type or its values
    "assert.attempt": {"result": (True, RESULTS), "expression": (False, "text"), "antecedents": (False, "json"), "antecedents_left_out": (False, "int")},
    "assert.count": {"result": (True, RESULTS), "count": (True, "uint")},
    "force": {"action": (True, {"force", "assign", "deposit"}), "value": (True, "bits"),
              "by": (True, {"statement", "vpi", "uvm", "control", "unknown"}), "after": (False, "bits")},
    "message": {"severity": (True, SEVERITIES), "text": (True, "text"), "by": (True, REPORTERS), "id": (False, "text"), "printed": (False, "lines")},
    "message.count": {"severity": (True, SEVERITIES), "by": (True, REPORTERS), "count": (True, "uint"), "id": (False, "text")},
    "uvm.transaction": {"name": (True, "text"), "type": (True, "text"), "attributes": (False, "json")},
    "link": {"from": (True, "json"), "to": (True, "json"), "by": (True, "text"), "certainty": (True, {"observed", "derived", "candidate"}),
             "relation": (True, {"active_during", "reads", "drives", "same_as", "made_from", "replay_of", "covers", "may_explain"})},
}
FORMS = ("record", "part", "signal", "source", "run")  # of a reference: it has the member of one of them
RESERVED = ("index.sqlite", "extensions")
COMPONENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*\Z")
IDENT = re.compile(r"[a-z][a-z0-9_-]*\Z")
KIND = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*\Z")
TICKS = re.compile(r"(0|[1-9][0-9]{0,19})\Z")
PRECISION = re.compile(r"(1|10|100)(s|ms|us|ns|ps|fs)\Z")
POINTER = re.compile(r"(/([^~/]|~[01])*)*\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


class Number(float):
    """A JSON number that keeps its text."""

    def __new__(cls, text):
        self = super().__new__(cls, text)
        if not math.isfinite(self):
            raise ValueError("a number out of range")
        self.text = text
        return self


class Fault(Exception):
    def __init__(self, code, line=None):
        super().__init__(code)
        self.code, self.line = code, line


def _pairs(pairs):
    made = dict(pairs)
    if len(made) != len(pairs):
        raise ValueError("a member twice")
    return made


def _refuse(text):
    raise ValueError(text)


def _depth_and_text(value, depth=0):
    if isinstance(value, str):
        value.encode("utf-8")  # a lone surrogate is an error
    elif isinstance(value, (dict, list)):
        if depth >= MAX_DEPTH:
            raise ValueError("too deep")
        for key in value if isinstance(value, dict) else ():
            key.encode("utf-8")
        for part in value.values() if isinstance(value, dict) else value:
            _depth_and_text(part, depth + 1)


def parse(raw):
    """One JSON text, by the rules of FORMAT.md section 2. ValueError if it is not one."""
    text = raw.decode("utf-8")
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_constant=_refuse, parse_float=Number, parse_int=Number)
    except RecursionError:
        raise ValueError("too deep") from None
    if "\\u" in text or text.count("{") + text.count("[") > MAX_DEPTH:  # as most lines are, there is nothing to look for
        _depth_and_text(value)
    return value


def is_int(value, low=0, high=BIG):
    return isinstance(value, Number) and re.fullmatch(r"-?[0-9]+", value.text) is not None and low <= int(value.text) <= high


def text_of(value):
    """The one spelling of a value in what this program prints."""
    if isinstance(value, dict):
        return "{" + ",".join(text_of(k) + ":" + text_of(value[k]) for k in sorted(value, key=lambda k: k.encode())) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(text_of, value)) + "]"
    if isinstance(value, Number):
        return value.text
    if isinstance(value, str):
        return '"' + "".join("\\" + c if c in '"\\' else f"\\u{ord(c):04x}" if ord(c) < 32 else c for c in value) + '"'
    return {None: "null", True: "true", False: "false"}[value]


def time_key(kind, value):
    """What a time is compared by, or None when it is not a time of this kind of axis."""
    if kind == "ticks":
        return int(value) if isinstance(value, str) and TICKS.match(value) and int(value) < 2**64 else None
    if kind == "samples":
        return int(value.text) if is_int(value) else None
    if kind in ("seconds", "quantity"):
        return float(value) if isinstance(value, Number) else None
    if kind == "superdense" and isinstance(value, list) and len(value) == 2 and isinstance(value[0], Number) and is_int(value[1]):
        return (float(value[0]), int(value[1].text))
    return None


def good_path(path):
    return isinstance(path, str) and 0 < len(path) <= 240 and all(COMPONENT.match(c) for c in path.split("/"))


def shown(path):
    """The name of a file as this program prints it: on one line, and also when it is not UTF-8."""
    raw = os.fsencode(path)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("ascii", "backslashreplace")
    return "".join(f"\\u{ord(c):04x}" if ord(c) < 32 else c for c in text)


def gunzip(raw):
    """What a gzip file holds, every member of it. zlib judges the headers, which the module gzip does only in part."""
    out = []
    while raw and (not out or raw.strip(b"\0")):  # zeros after the last member are let through
        member = zlib.decompressobj(wbits=31)
        out.append(member.decompress(raw))
        if not member.eof:
            raise EOFError("a member is cut")
        raw = member.unused_data
    return b"".join(out)


def follow(value, pointer):
    """What a pointer of RFC 6901 leads to in a JSON value. A LookupError when it leads to nothing."""
    for name in pointer.split("/")[1:]:
        name = name.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and name in value:
            value = value[name]
        elif isinstance(value, list) and TICKS.match(name) and int(name) < len(value):
            value = value[int(name)]
        else:
            raise LookupError(pointer)
    return value


def good_names(value):
    return isinstance(value, list) and len(value) > 0 and all(isinstance(v, str) and v for v in value)


def good_file(value):
    return isinstance(value, str) and not value.startswith("/") and ".." not in value.split("/")


def good_source(value):
    return (isinstance(value, dict) and good_file(value.get("file")) and is_int(value.get("line"), 1)
            and ("column" not in value or is_int(value["column"], 1)))


def good_range(value):
    return isinstance(value, list) and len(value) == 2 and all(is_int(v, -BIG) for v in value)


def good_lines(value):
    """Where a log prints a message: a part, the first of its lines there, and how many they are."""
    return isinstance(value, dict) and isinstance(value.get("part"), str) and is_int(value.get("line"), 1) and is_int(value.get("lines"), 1)


POINTS = ("sampled", "end")

TYPES = {
    "text": lambda v: isinstance(v, str),
    "int": lambda v: is_int(v, -BIG),
    "uint": lambda v: isinstance(v, str) and TICKS.match(v) is not None and int(v) < 2**64,
    "number": lambda v: isinstance(v, Number),
    "bool": lambda v: isinstance(v, bool),
    "bits": lambda v: isinstance(v, str) and re.fullmatch(r"[01xz]+", v) is not None,
    "json": lambda v: True,
}
SHAPES = {**TYPES, "lines": good_lines}  # what a member of a kind may be. A header declares the types alone


class Reader:
    def __init__(self, folder):
        self.folder, self.lines, self.errors, self.notes = folder, [], [], []
        self.records, self.sound, self.values, self.lengths = {}, set(), {}, {}

    def error(self, code, where):
        self.errors.append((code, where))

    def note(self, code, where):
        if (code, where) not in self.notes:
            self.notes.append((code, where))

    # -- the manifest ---------------------------------------------------------
    def manifest(self):
        path = os.path.join(self.folder, "manifest.json")
        if os.path.islink(path) or not os.path.isfile(path):
            raise Fault("manifest-missing")
        try:
            with open(path, "rb") as file:
                raw = file.read()
        except OSError:
            raise Fault("manifest-missing") from None
        try:
            m = parse(raw)
        except ValueError:
            raise Fault("manifest-json") from None
        if not isinstance(m, dict):
            raise Fault("manifest-json")
        if m.get("schema") != SCHEMA:
            raise Fault("schema")
        features = m.get("features")
        if not isinstance(features, dict) or any(
                not isinstance(features.get(k), list) or not all(isinstance(f, str) and IDENT.match(f) for f in features[k]) for k in FEATURES):
            raise Fault("manifest-field")
        if set(features["required"]) - FEATURES["required"]:
            raise Fault("feature")

        def need(ok):
            if not ok:
                raise Fault("manifest-field")

        need(m.get("state") in ("open", "closed"))
        need(m.get("keep") in ("summary", "failure", "all"))
        writer = m.get("writer")
        need(isinstance(writer, dict) and all(isinstance(writer.get(k), str) and writer[k] for k in ("name", "version")))
        need(all(isinstance(m.get(k), list) and all(isinstance(e, dict) for e in m[k]) for k in ("axes", "parts", "streams")))
        need(all(isinstance(m.get(k, []), list) and all(isinstance(e, dict) for e in m.get(k, [])) for k in ("maps", "recorded")))
        if "sources" in m:
            sources = m["sources"]
            need(isinstance(sources, dict) and isinstance(sources.get("files"), list) and all(isinstance(f, dict) for f in sources["files"]))
            need("revision" not in sources or isinstance(sources["revision"], str) and sources["revision"])
            need(all(good_file(f.get("file")) and f["file"] and isinstance(f.get("sha256"), str) and DIGEST.match(f["sha256"]) for f in sources["files"]))
            need(len({f["file"] for f in sources["files"]}) == len(sources["files"]))
        closed = m["state"] == "closed"
        for part in m["parts"]:
            need(isinstance(part.get("id"), str) and IDENT.match(part["id"]))
            need(isinstance(part.get("role"), str) and IDENT.match(part["role"]))
            need(isinstance(part.get("external", False), bool))
            outside = part.get("external", False)
            need("path" not in part if outside else isinstance(part.get("path"), str))
            if closed or outside:
                need(is_int(part.get("bytes")) and isinstance(part.get("sha256"), str) and DIGEST.match(part["sha256"]))
        axes = {}
        for axis in m["axes"]:
            need(isinstance(axis.get("id"), str) and IDENT.match(axis["id"]))
            kind = axis.get("kind")
            need(kind in ("ticks", "samples", "seconds", "superdense", "quantity"))
            need(kind != "ticks" or isinstance(axis.get("precision"), str) and PRECISION.match(axis["precision"]))
            need(kind != "quantity" or all(isinstance(axis.get(k), str) and axis[k] for k in ("quantity", "unit")))
            clock = axis.get("clock")
            need("clock" not in axis or isinstance(clock, dict) and good_names(clock.get("path")) and clock.get("edge") in ("posedge", "negedge"))
            axes.setdefault(axis["id"], kind)
        parts = {}
        for part in m["parts"]:
            parts.setdefault(part["id"], part)
        for part in m["parts"]:
            need("axis" not in part or isinstance(part["axis"], str) and part["axis"] in axes)
        for s in m["streams"]:
            need(isinstance(s.get("id"), str) and IDENT.match(s["id"]))
            need(isinstance(s.get("kind"), str) and KIND.match(s["kind"]))
            need(is_int(s.get("version"), 1))
            need("axis" not in s or isinstance(s["axis"], str) and s["axis"] in axes)
            need(isinstance(s.get("part"), str) and s["part"] in parts and parts[s["part"]]["role"] == "stream"
                 and not parts[s["part"]].get("external", False))
            need(s.get("kept") in ("all", "some"))
            need(not closed or is_int(s.get("records")))
        need({p["id"] for p in m["parts"] if p["role"] == "stream"} <= {s["part"] for s in m["streams"]})  # no log is passed over
        for r in m.get("recorded", []):
            need(isinstance(r.get("part"), str) and r["part"] in parts and isinstance(r.get("axis"), str) and r["axis"] in axes)
            first, last = (time_key(axes[r["axis"]], r.get(k)) for k in ("from", "to"))
            need(first is not None and last is not None and first <= last)
            need("scopes" not in r or isinstance(r["scopes"], list) and all(good_names(n) for n in r["scopes"]))
        lies = {p["id"]: p["axis"] for p in m["parts"] if "axis" in p} | {s["part"]: s.get("axis") for s in m["streams"]}
        need(all(lies.setdefault(r["part"], r["axis"]) == r["axis"] for r in m.get("recorded", [])))  # a part has one axis
        for t in m.get("maps", []):
            need(all(isinstance(t.get(k), str) and axes.get(t[k]) in ("ticks", "samples") for k in ("from", "to")))
            need(is_int(t.get("scale"), 1) and is_int(t.get("offset"), -BIG))
            need(t.get("point") in POINTS if "point" in t or (axes[t["from"]], axes[t["to"]]) == ("samples", "ticks") else True)
        if any(not good_path(p["path"]) for p in m["parts"] if "path" in p):
            raise Fault("path")
        paths = [p["path"].lower() for p in m["parts"] if "path" in p]
        if any(p.split("/")[0] in RESERVED + ("manifest.json",) for p in paths):
            raise Fault("path")
        used = [s["part"] for s in m["streams"]]
        for ids in ([a["id"] for a in m["axes"]], [p["id"] for p in m["parts"]], [s["id"] for s in m["streams"]], paths, used):
            if len(set(ids)) != len(ids):
                raise Fault("duplicate-id")
        self.m, self.axes, self.parts, self.closed = m, axes, parts, closed

    # -- the files ------------------------------------------------------------
    def part_bytes(self, part, keep):
        """The bytes of a part, when they are to be kept. It is checked in pieces, since a waveform may be large."""
        path = self.folder
        for name in part["path"].split("/"):
            path = os.path.join(path, name)
            if os.path.islink(path):
                raise Fault("part-missing")
        if not os.path.isfile(path):
            raise Fault("part-missing")
        kept, size, digest = [], 0, hashlib.sha256()
        try:
            with open(path, "rb") as file:
                while piece := file.read(1 << 20):
                    size += len(piece)
                    digest.update(piece)
                    if keep:
                        kept.append(piece)
        except OSError:
            raise Fault("part-missing") from None
        if "bytes" in part and is_int(part["bytes"]) and size != int(part["bytes"].text):
            raise Fault("part-size")
        if "sha256" in part and digest.hexdigest() != part["sha256"]:
            raise Fault("part-digest")
        return b"".join(kept)

    def unlisted(self):
        listed = {p["path"] for p in self.m["parts"] if "path" in p}
        for root, folders, files in os.walk(self.folder):
            for name in files + [f for f in folders if os.path.islink(os.path.join(root, f))]:
                path = os.path.relpath(os.path.join(root, name), self.folder).replace(os.sep, "/")
                if path not in listed and path != "manifest.json" and path.split("/")[0] not in RESERVED:
                    self.note("file-unlisted", shown(path))

    # -- a log ----------------------------------------------------------------
    def log(self, stream, raw):
        """Each record of a log, with the objects that are known by then. A Fault may come after some
        of them: the log is then unreadable as a whole, and what was given before counts for nothing."""
        path = self.parts[stream["part"]]["path"]
        if path.endswith(".gz"):
            try:
                raw = gunzip(raw)
            except (EOFError, zlib.error):
                raise Fault("log-gzip") from None
        name = stream["id"]
        kind, members = self.axes.get(stream.get("axis")), MEMBERS.get(stream["kind"], {}).items()
        fields, objects, ended, cut, parents, places = None, {}, False, False, [], []
        number = count = 0
        for line in io.BytesIO(raw):
            if not line.endswith(b"\n"):  # the last one
                cut = True
                break
            number += 1
            if ended:
                raise Fault("log-end", number)
            try:
                if len(line) - 1 > MAX_LINE:
                    raise ValueError("too long")
                v = parse(line[:-1])
                if not isinstance(v, dict):
                    raise ValueError("no object")
            except ValueError:
                raise Fault("log-line", number) from None
            if number == 1:
                fields = self.header(stream, v)
            elif "n" in v:
                self.record(name, v, kind, fields, members, objects, count, number)
                count += 1
                if stream["kind"] == "uvm.transaction" and "parent" in v.get("data", {}):
                    parents.append(v["data"]["parent"])
                if stream["kind"] == "message" and good_lines(place := v.get("data", {}).get("printed")):
                    places.append(place)
                yield v, objects
            elif "def" in v:
                if not (is_int(v["def"]) and int(v["def"].text) == len(objects) and isinstance(v.get("type"), str) and IDENT.match(v["type"])
                        and good_names(v.get("path")) and ("source" not in v or good_source(v["source"]))
                        and ("range" not in v or good_range(v["range"]))):
                    raise Fault("log-object", number)
                objects[len(objects)] = v
            elif "end" in v:
                if not is_int(v["end"]) or int(v["end"].text) != count:
                    raise Fault("log-end", number)
                ended = True
            else:
                self.note("line-unknown", name)
        if cut:
            if self.closed:
                raise Fault("log-end", number + 1)
            self.note("cut-line", name)
        if self.closed and not ended:
            raise Fault("log-header" if number == 0 else "log-end", number + 1)
        if self.closed and int(stream["records"].text) != count:
            raise Fault("log-end", number)
        if not all(is_int(p) and int(p.text) < count for p in parents):  # now that all are there: a parent may end after its children
            self.note("ref-missing", name)
        if not all(p["part"] in self.parts and self.has_line(p["part"], int(p["line"].text) + int(p["lines"].text) - 1) for p in places):
            self.note("ref-missing", name)

    def header(self, stream, v):
        ok = v.get("stream") == stream["id"] and v.get("kind") == stream["kind"]
        ok = ok and v.get("axis") == stream.get("axis") and ("axis" in v) == ("axis" in stream)  # null is not the same as left out
        ok = ok and is_int(v.get("version"), 1) and int(v["version"].text) == int(stream["version"].text) and isinstance(v.get("fields"), list)
        fields = {}
        for f in v["fields"] if ok else ():
            ok = ok and (isinstance(f, dict) and isinstance(f.get("name"), str) and f["name"] and f["name"] not in fields
                         and isinstance(f.get("type"), str) and f["type"] in TYPES and isinstance(f.get("optional", False), bool))
            if ok:
                fields[f["name"]] = f
        if not ok:
            raise Fault("log-header", 1)
        return fields

    def record(self, name, v, kind, fields, members, objects, count, number):
        if not is_int(v["n"]) or int(v["n"].text) != count:
            raise Fault("log-number", number)
        if "object" in v and not (is_int(v["object"]) and int(v["object"].text) in objects):
            raise Fault("log-object", number)
        first = time_key(kind, v["at"]) if "at" in v else None
        if ("at" in v) != (kind is not None) or ("at" in v and first is None) or ("at" not in v and ("to" in v or "told" in v)):
            raise Fault("log-time", number)
        last = first
        if v.get("to") is not None:
            last = time_key(kind, v["to"])
            if last is None or last < first:
                raise Fault("log-time", number)
        if "told" in v:
            told = time_key(kind, v["told"])
            if told is None or told < last:
                raise Fault("log-time", number)
        if ("region" in v and not (isinstance(v["region"], str) and v["region"])) or ("order" in v and not is_int(v["order"])):
            raise Fault("log-time", number)
        if "source" in v and not good_source(v["source"]):
            raise Fault("log-field", number)
        data = v.get("data", {})
        if not isinstance(data, dict):
            raise Fault("log-field", number)
        for key, f in fields.items():
            if key in data:
                if not TYPES[f["type"]](data[key]):
                    raise Fault("log-field", number)
            elif not f.get("optional", False):
                raise Fault("log-field", number)
        if set(data) - set(fields):
            self.note("field-undeclared", name)
        for key, (asked, values) in members:
            if key not in data:
                if asked:
                    self.note("field-missing", name)
            elif not (SHAPES[values](data[key]) if isinstance(values, str) else isinstance(data[key], str) and data[key] in values):
                self.note("value-unknown", name)

    # -- links ----------------------------------------------------------------
    def signal(self, ref):
        if not good_names(ref.get("signal")) or "range" in ref and not good_range(ref["range"]):
            return False
        if "axis" not in ref and "at" not in ref:
            return "point" not in ref
        kind = self.axes.get(ref["axis"]) if isinstance(ref.get("axis"), str) else None
        point = ref.get("point") in POINTS if "point" in ref else kind != "ticks"
        return kind is not None and time_key(kind, ref.get("at")) is not None and point

    def at(self, id, pointer):
        """What a pointer leads to in a part. A LookupError when it leads to nothing, also when the part is no JSON."""
        if id not in self.values:
            try:
                self.values[id] = [parse(self.part_bytes(self.parts[id], True))]
            except (Fault, ValueError):  # no JSON
                self.values[id] = []
        return follow(self.values[id][0], pointer)

    def found(self, id, pointer):
        """Whether a pointer leads to something in a part. Not looked for in a part that is external or could not be read."""
        if id in self.sound:
            try:
                self.at(id, pointer)
            except LookupError:
                return False
        return True

    def text(self, id):
        """The bytes of a part, taken out of gzip when its name ends in .gz. None when that cannot be done."""
        try:
            raw = self.part_bytes(self.parts[id], True)
            return gunzip(raw) if self.parts[id]["path"].endswith(".gz") else raw
        except (Fault, EOFError, zlib.error):
            return None

    def has_line(self, id, number):
        """Whether a part has a line. Not looked for in a part that is external or could not be read."""
        if id not in self.sound:
            return True
        if id not in self.lengths:
            raw = self.text(id) or b""
            self.lengths[id] = raw.count(b"\n") + (raw[-1:] not in (b"", b"\n"))
        return number <= self.lengths[id]

    def problem(self, ref):
        """What is wrong with a reference, as a code of section 10. None when it leads somewhere, or when that cannot be seen from here."""
        if isinstance(ref, dict) and sum(form in ref for form in FORMS) == 1:
            if isinstance(ref.get("record"), str):
                stream, _, n = ref["record"].partition("#")
                return None if stream in self.records and TICKS.match(n) and int(n) < self.records[stream] else "ref-missing"
            if isinstance(ref.get("part"), str):
                pointer = ref.get("pointer", "")
                if not isinstance(pointer, str) or not POINTER.match(pointer) or "line" in ref and ("pointer" in ref or not is_int(ref["line"], 1)):
                    return "ref-unknown"
                if ref["part"] not in self.parts or "pointer" in ref and not self.found(ref["part"], pointer) or \
                        "line" in ref and not self.has_line(ref["part"], int(ref["line"].text)):
                    return "ref-missing"
                return None
            if self.signal(ref) or good_source(ref.get("source")) or \
                    isinstance(ref.get("run"), str) and DIGEST.match(ref["run"]):
                return None
        return "ref-unknown"

    # -- all ------------------------------------------------------------------
    def take(self, stream, record, objects):
        """What read() keeps of a record: the line that is printed for it. None leaves it out."""
        line = f"record {stream['id']}#{record['n'].text}"
        for key in ("at", "to", "told", "region", "order"):
            if key in record:
                line += f" {key}={text_of(record[key])}"
        if "object" in record:
            o = objects[int(record["object"].text)]
            line += f" object={o['type']}{text_of(o['path'])}{text_of(o['range']) if 'range' in o else ''}"
        return line + " data=" + text_of(record.get("data", {}))

    def read(self):
        try:
            self.manifest()
        except Fault as fault:
            return [f"open refused {fault.code}"]
        m, out, links = self.m, [], []
        if not self.closed:
            self.note("not-closed", "manifest")
        for kind in ("append", "optional"):
            for f in m["features"][kind]:
                if f not in FEATURES[kind]:
                    self.note("feature-" + kind, f)
        self.unlisted()
        raw = {}
        for part in m["parts"]:
            if part["role"] not in ROLES:
                self.note("role-unknown", part["id"])
            state = "external"
            if not part.get("external", False):
                try:
                    raw[part["id"]] = self.part_bytes(part, part["role"] == "stream")
                    self.sound.add(part["id"])
                    state = "ok"
                except Fault as fault:
                    self.error(fault.code, part["id"])
                    state = "unreadable"
            out.append(f"part {part['id']} {part['role']} {state}")
        spans = m.get("recorded", [])
        for r in spans:
            out.append(f"span {r['part']} {r['axis']} from={text_of(r['from'])} to={text_of(r['to'])}"
                       + (f" scopes={text_of(r['scopes'])}" if "scopes" in r else ""))
        for part in m["parts"]:
            if part["role"] == "waveform" and part["id"] not in {r["part"] for r in spans}:
                self.note("span-unknown", part["id"])
        sources = m.get("sources", {"files": []})
        if "revision" in sources:
            out.append(f"revision {text_of(sources['revision'])}")
        out += [f"source {text_of(f['file'])} {f['sha256']}" for f in sources["files"]]
        for s in m["streams"]:
            if KINDS.get(s["kind"]) is None:
                self.note("kind-unknown", s["id"])
            elif int(s["version"].text) > KINDS[s["kind"]]:
                self.note("kind-version", s["id"])
            if s["part"] not in raw:
                out.append(f"stream {s['id']} {s['kind']} unreadable")
                continue
            count, kept, ends = 0, [], []
            try:
                for record, objects in self.log(s, raw[s["part"]]):
                    count += 1
                    if (one := self.take(s, record, objects)) is not None:
                        kept.append(one)
                    if s["kind"] == "link":
                        ends.append((s["id"], record))
            except Fault as fault:
                self.error(fault.code, s["id"] + (f":{fault.line}" if fault.line else ""))
                out.append(f"stream {s['id']} {s['kind']} unreadable")
                continue
            self.records[s["id"]] = count
            out.append(f"stream {s['id']} {s['kind']} {count} records, kept {s['kept']}")
            out += kept
            links += ends
        for name, r in links:
            for key in ("from", "to"):
                if key in r.get("data", {}) and (code := self.problem(r["data"][key])):
                    self.note(code, name)
        state = "complete" if self.closed and not self.errors else "incomplete"
        return [f"open {state}"] + [f"error {c} {w}" for c, w in sorted(self.errors)] + \
            [f"note {c} {w}" for c, w in sorted(self.notes, key=lambda n: (n[0], n[1].encode()))] + out


def unpack(path, folder):
    """Whether the one-file form could be unpacked into a folder."""
    try:
        with zipfile.ZipFile(path) as archive:
            files = [i for i in archive.infolist() if not i.filename.endswith("/")]  # a folder needs no entry
            names = [i.filename for i in files]
            if len({n.lower() for n in names}) != len(names) or not all(good_path(n) for n in names) or \
                    any(i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for i in files):
                return False
            archive.extractall(folder, files)
    except Exception:  # each way of compression raises errors of its own for damaged data
        return False
    return True


@contextlib.contextmanager
def folder_of(path):
    """The folder of a database, for as long as it is read. For the one-file form, a temporary one, or None."""
    if not os.path.isfile(path):
        yield path
        return
    with tempfile.TemporaryDirectory() as folder:
        yield folder if unpack(path, folder) else None


def read(path):
    """The lines for a database: a folder, or a file (a ZIP archive of one)."""
    with folder_of(path) as folder:
        return Reader(folder).read() if folder else ["open refused archive"]
