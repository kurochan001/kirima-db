# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Writes a run database, in the steps that section 4 of docs/spec/FORMAT.md gives."""
import contextlib
import gzip
import hashlib
import json
import os
import re
import secrets
import shutil
import zipfile

from kirima_db import __version__, archive as packing
from kirima_db.reader import COMPONENT

PACKED = 1 << 20  # a log that is larger is compressed
PIECE = 1 << 20


def text_of(value):
    """JSON on one line. A value that is not JSON stops the writer."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest_of(path):
    """The digest of a file, and its size. An OSError when it cannot be read."""
    found, size = hashlib.sha256(), 0
    with open(path, "rb") as file:
        while piece := file.read(PIECE):
            found.update(piece)
            size += len(piece)
    return found.hexdigest(), size


class Writer:
    """A database that is being written. It lies beside its place, under another name, and gets its own name whole.
    A writer that is stopped leaves nothing that could pass for the database, and `drop` takes away what is there."""

    def __init__(self, path, keep):
        self.path, self.names = os.path.abspath(path), set()
        above, name = os.path.split(self.path)
        os.makedirs(above, exist_ok=True)
        self.folder = os.path.join(above, f"{name}.{secrets.token_hex(4)}")
        os.mkdir(self.folder)
        self.m = {"schema": "kirima-db.run/1", "state": "open", "keep": keep, "writer": {"name": "kirima-db", "version": __version__},
                  "features": {"required": [], "append": [], "optional": []}, "axes": [], "parts": [], "streams": []}
        self.manifest()

    def manifest(self):
        new = os.path.join(self.folder, "manifest.json.new")
        with open(new, "w", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(self.m, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
        os.replace(new, os.path.join(self.folder, "manifest.json"))

    def place(self, path):
        """The full path of a file of the database, in a folder that is there."""
        full = os.path.join(self.folder, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        return full

    def named(self, folder, name):
        """A path for a file of another tool, near the name that it had: only letters that a path may have, and no path twice."""
        stem, end = os.path.splitext(re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(name)))
        stem, end, more = stem.lstrip(".")[:100] or "file", end[:20], 1
        while f"{folder}/{stem}{end}".lower() in self.names:
            more += 1
            stem = f"{stem.removesuffix(f'-{more - 1}')}-{more}"
        assert COMPONENT.match(stem + end)
        self.names.add(f"{folder}/{stem}{end}".lower())
        return f"{folder}/{stem}{end}"

    def write(self, path, raw):
        """Writes a file of the database, and gives its digest and its size."""
        with open(self.place(path), "xb") as file:
            file.write(raw)
        return hashlib.sha256(raw).hexdigest(), len(raw)

    def copy(self, source, path):
        """Copies a file into the database and gives its digest, taken from what was copied, and its size."""
        found, size = hashlib.sha256(), 0
        with open(source, "rb") as old, open(self.place(path), "xb") as new:
            while piece := old.read(PIECE):
                new.write(piece)
                found.update(piece)
                size += len(piece)
        return found.hexdigest(), size

    def remove(self, path):
        os.remove(self.place(path))
        self.names.discard(path.lower())

    def part(self, id, role, path, digest, size, **more):
        self.m["parts"].append({"id": id, "role": role, **({"path": path} if path else {"external": True}), **more, "bytes": size, "sha256": digest})

    def pack(self, path):
        """Compresses a file of the database when it is large. Its path, its digest and its size then."""
        full = self.place(path)
        if os.path.getsize(full) > PACKED:
            with open(full, "rb") as plain, open(full + ".gz", "xb") as file, gzip.GzipFile(fileobj=file, mode="wb", compresslevel=6, mtime=0, filename="") as packed:
                shutil.copyfileobj(plain, packed, PIECE)
            os.remove(full)
            path, full = path + ".gz", full + ".gz"
        return path, *digest_of(full)

    def log(self, id, kind, fields, objects, records, kept, axis=None):
        """Writes a log. The records are dictionaries without their `n`."""
        path = f"events/{id}.jsonl"
        head = {"stream": id, "kind": kind, "version": 1, **({"axis": axis} if axis else {}), "fields": fields}
        with open(self.place(path), "x", encoding="utf-8", newline="\n") as file:
            count = 0
            file.write(text_of(head) + "\n")
            for number, thing in enumerate(objects):
                file.write(text_of({"def": number, **thing}) + "\n")
            for record in records:
                file.write(text_of({"n": count, **record}) + "\n")
                count += 1
            file.write(text_of({"end": count}) + "\n")
        self.part(id, "stream", *self.pack(path))
        self.m["streams"].append({"id": id, "kind": kind, "version": 1, **({"axis": axis} if axis else {}), "part": id, "records": count, "kept": kept})
        return count

    def close(self, one_file=False):
        """The last step. False when somebody else has taken the name: nothing is written over."""
        self.m["state"] = "closed"
        self.manifest()
        self.digest = digest_of(self.place("manifest.json"))[0]
        if one_file:
            return self.put(self.archive())
        if os.path.lexists(self.path):
            return False
        try:
            os.rename(self.folder, self.path)
        except OSError:
            if os.path.lexists(self.path):
                return False
            raise
        return True

    def archive(self):
        """The one-file form: the manifest first, and no date, user or mode of this machine."""
        files = ["manifest.json", *(part["path"] for part in self.m["parts"] if "path" in part)]
        sizes = [os.path.getsize(self.place(name)) for name in files]
        packing.check(len(files), sum(sizes), sizes[0])
        packed = self.folder + ".zip"
        with zipfile.ZipFile(packed, "x") as archive:
            for path, size in zip(files, sizes):
                entry = zipfile.ZipInfo(path)
                entry.external_attr = 0o644 << 16
                entry.compress_type = zipfile.ZIP_STORED if path.endswith((".gz", ".fst")) else zipfile.ZIP_DEFLATED  # those are packed already
                entry.file_size = size
                with open(self.place(path), "rb") as plain, archive.open(entry, "w") as file:
                    shutil.copyfileobj(plain, file, PIECE)
        return packed

    def put(self, packed):
        try:
            os.link(packed, self.path)  # one step, which fails when the name is taken
        except FileExistsError:
            return False
        except OSError:  # a file system without hard links: an empty file takes the name, and only who made it puts the archive there
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666))
            except FileExistsError:
                return False
            os.replace(packed, self.path)
        return True

    def drop(self):
        """Takes away what is left beside the place of the database."""
        shutil.rmtree(self.folder, ignore_errors=True)
        with contextlib.suppress(OSError):
            os.remove(self.folder + ".zip")
