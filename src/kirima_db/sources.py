# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The digests of source files, taken before a run, so that a database can say which text ran."""
import contextlib
import hashlib
import json
import os
import subprocess

from kirima_db.reader import DIGEST, parse

SCHEMA = "kirima-db.sources/1"
PIECE = 1 << 20


def files_of(paths):
    """The files that are meant, each once: those that are named, and those in the folders that are named. There, what begins with
    a dot is passed over, and so are databases."""
    found = {}
    for path in paths:
        if not os.path.isdir(path):
            found[os.path.normpath(path)] = None
        for folder, folders, files in os.walk(path):
            folders[:] = sorted(name for name in folders if not name.startswith(".") and not name.endswith(".ksdb"))
            for name in sorted(files):
                if not name.startswith(".") and os.path.isfile(os.path.join(folder, name)):
                    found[os.path.normpath(os.path.join(folder, name))] = None
    return list(found)


def name_of(path, root):
    """The name of a file, seen from a folder, with / between the folders. A folder may have two paths, as /var and /private/var of macOS,
    so what does not lie below it by its path may still do so by the place that the path leads to. A UnicodeError when it has no name in UTF-8."""
    name = os.path.relpath(os.path.abspath(path), os.path.abspath(root)).replace(os.sep, "/")
    if name.split("/")[0] == "..":
        real = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, "/")
        name = name if real.split("/")[0] == ".." else real
    name.encode("utf-8")
    return name


def tree():
    """The commit that this folder is a work tree of, where the folder lies in it, and the names that Git gives to its texts.
    None without a commit, or without Git."""
    def git(*arguments):
        return subprocess.run(["git", *arguments], capture_output=True, check=True, timeout=60).stdout

    try:
        head, below = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip(), os.fsdecode(git("rev-parse", "--show-prefix").rstrip(b"\n"))
        entries = [entry.split(b"\t", 1) for entry in git("ls-tree", "-r", "-z", "--full-tree", "HEAD").split(b"\0")[:-1]]
        return head, below, {os.fsdecode(name): about.split()[2].decode() for about, name in entries}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def take(paths):
    """What `kirima-db sources` prints: the digest of each file, and the commit, when none of the files differs from it."""
    files, git = [], tree()
    same = git is not None
    for path in files_of(paths):
        name, found = name_of(path, os.curdir), hashlib.sha256()
        with open(path, "rb") as file:
            blob = hashlib.new("sha1" if not git or len(git[0]) == 40 else "sha256", b"blob %d\0" % os.fstat(file.fileno()).st_size, usedforsecurity=False)
            while piece := file.read(PIECE):
                found.update(piece)
                blob.update(piece)
        files.append({"file": name, "sha256": found.hexdigest()})
        same = same and git[2].get(os.path.normpath(git[1] + name).replace(os.sep, "/")) == blob.hexdigest()
    return {"schema": SCHEMA, **({"revision": git[0]} if same and files else {}), "files": files}


def text(taken):
    """One file on a line, so that two of these can be compared."""
    lines = ",\n".join(json.dumps(file, ensure_ascii=False) for file in taken["files"])
    head = json.dumps({key: value for key, value in taken.items() if key != "files"}, ensure_ascii=False)
    return f'{head[:-1]}, "files": [\n{lines}\n]}}'


def after(path):
    """What was taken before the run, and of each file whether it is the same text after it."""
    taken = read(path)
    for one in taken["files"]:
        try:
            with open(one["file"], "rb") as file:
                one["same"] = hashlib.file_digest(file, "sha256").hexdigest() == one["sha256"]
        except (OSError, ValueError):  # the latter for a name that no file can have
            one["same"] = False
    return taken


def read(path):
    """What was taken before the run. A ValueError when the file is none of `kirima-db sources`."""
    taken = None
    with open(path, "rb") as file, contextlib.suppress(ValueError):  # no JSON
        taken = parse(file.read())
    files = taken.get("files") if isinstance(taken, dict) and taken.get("schema") == SCHEMA else None
    if not isinstance(files, list) or not all(isinstance(f, dict) and isinstance(f.get("file"), str) and f["file"] and isinstance(f.get("sha256"), str) and DIGEST.match(f["sha256"]) for f in files):
        raise ValueError("it is no file of kirima-db sources")
    return taken
