# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Operating limits for packing and unpacking one-file databases. They do not apply to folders."""
import io
import os
import zipfile

ENTRIES = 4096
TOTAL = 4 << 30
MANIFEST = 16 << 20
DIRECTORY = 4 << 20
PIECE = 1 << 20


class TooLarge(ValueError):
    """The database can be kept as a folder."""


def check(entries, size, manifest):
    if entries > ENTRIES or size > TOTAL or manifest > MANIFEST:
        raise TooLarge("database exceeds the one-file limits. Use a folder without --one-file")


class BoundedFile(io.BufferedReader):
    """ZipFile reads the central directory before it can tell us how many entries there are."""

    def read(self, size=-1):
        if size > DIRECTORY:
            raise TooLarge("ZIP directory too large")
        data = super().read(DIRECTORY + 1 if size < 0 else size)
        if len(data) > DIRECTORY:
            raise TooLarge("ZIP directory too large")
        return data


def unpack(path, folder, good_path):
    """Extract regular files into a fresh private folder. Check all names and sizes before making the first file."""
    try:
        with BoundedFile(io.FileIO(path, "r")) as raw, zipfile.ZipFile(raw) as archive:
            entries = archive.infolist()
            files = [i for i in entries if not i.is_dir()]
            if not files or files[0].filename != "manifest.json":
                return False
            check(len(entries), sum(i.file_size for i in files), files[0].file_size)
            names = set()
            for entry in files:
                name = entry.filename
                if (name != entry.orig_filename or not good_path(name) or name.lower() in names or entry.flag_bits & 1 or
                        entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    return False
                names.add(name.lower())
            for entry in files:
                target = os.path.join(folder, *entry.filename.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                left = entry.file_size
                with archive.open(entry) as source, open(target, "xb") as out:
                    while piece := source.read(min(PIECE, left + 1)):
                        left -= len(piece)
                        if left < 0:
                            return False
                        out.write(piece)
                if left:
                    return False
    except Exception:  # damaged archives raise different errors in zipfile and the decompressor
        return False
    return True
