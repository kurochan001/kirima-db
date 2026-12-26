#!/usr/bin/env python3
# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Runs the checks of CI on the local machine, before a push.

main takes direct pushes, so these checks run first on the machine that pushes, and CI on GitHub runs this
same script. It runs, in order:

1. git diff --check on the whole committed tree and on what is not committed;
2. the two lines of the licence at the top of every Python and C++ file;
3. ruff check on every Python file, at the version that requirements-dev.txt pins;
4. all tests, and those that compare the two readers once more with each further C++ compiler: g++ and
   clang++ on Linux, clang++ on macOS;
5. tools/check_docs.py.

It prints the versions it used and one line for each step, and ends with 1 if a step failed or did not run.
A skipped test counts as one that did not run, and so does a compiler that is not there: --allow-skips lets
both pass. The tests skip one case when root runs them, and some without pywellen.

    python3 tools/local_ci.py [--allow-skips]
"""
import argparse
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENCE = (re.compile(r"(#|//) Copyright \(c\) 2026 The (kirima-db|kirimasim-regress) Authors"),
           re.compile(r"(#|//) SPDX-License-Identifier: Apache-2\.0 WITH LLVM-exception"))
COMPILERS = ["clang++"] if platform.system() == "Darwin" else ["g++", "clang++"]


def run(*command, **more):
    return subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", **more)


def files(*patterns):
    """The files that git tracks, or would track."""
    names = run("git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *patterns).stdout.split("\0")
    return sorted({name for name in names if name and (ROOT / name).is_file()})


def version(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "not installed"


def white_space():
    empty = run("git", "hash-object", "-t", "tree", os.devnull)
    if empty.returncode:
        return "not run", "no git repository"
    for tree in ([empty.stdout.strip(), "HEAD"], ["HEAD"]):
        done = run("git", "diff", "--check", *tree)
        if done.returncode:
            return "fail", "git diff --check\n" + done.stdout + done.stderr
    return "pass", "git diff --check"


def licence():
    wrong = []
    names = files("*.py", "*.cpp")
    for name in names:
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        lines = lines[1:] if lines and lines[0].startswith("#!") else lines
        if len(lines) < 2 or not all(rule.fullmatch(line) for rule, line in zip(LICENCE, lines)):
            wrong.append(f"{name}: the first lines are not the two lines of the licence")
    return ("fail", "licence lines\n" + "\n".join(wrong)) if wrong else ("pass", f"licence lines: {len(names)} files")


def lint():
    pinned = re.search(r"^ruff==(\S+)", (ROOT / "requirements-dev.txt").read_text(encoding="utf-8"), re.M)[1]
    if importlib.util.find_spec("ruff") is None:
        return "not run", "ruff check: ruff is not installed (requirements-dev.txt)"
    if version("ruff") != pinned:
        return "fail", f"ruff check: ruff {version('ruff')} is installed, and requirements-dev.txt pins {pinned}"
    done = run(sys.executable, "-m", "ruff", "check", *files("*.py"))
    return ("fail", "ruff check\n" + done.stdout + done.stderr) if done.returncode else ("pass", "ruff check")


def tests(compiler, what, allowed):
    name = f"tests with {compiler}"
    if shutil.which(compiler) is None:
        return "pass" if allowed else "not run", f"{name}: it is not installed"
    done = run(sys.executable, "-m", "unittest", *what, env={**os.environ, "CXX": compiler})
    ran, skipped = (re.search(pattern, done.stderr, re.M) for pattern in (r"^Ran (\d+) tests?", r"skipped=(\d+)"))
    name += f": {ran[1] if ran else 0} tests, {skipped[1] if skipped else 0} skipped"
    if done.returncode or not ran or ran[1] == "0":
        return "fail", name + "\n" + done.stdout + done.stderr
    return "pass" if allowed or not skipped else "not run", name


def documents():
    done = run(sys.executable, "tools/check_docs.py")
    return ("fail", "check_docs.py\n" + done.stdout + done.stderr) if done.returncode else ("pass", done.stdout.strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-skips", action="store_true", help="pass when a test is skipped or a compiler is missing")
    allowed = parser.parse_args().allow_skips
    print("kirima-db local CI")
    print(f"python {platform.python_version()}, ruff {version('ruff')}, pywellen {version('pywellen')}, {platform.platform()}")
    for compiler in filter(shutil.which, COMPILERS):
        print(f"{compiler}: {run(compiler, '--version').stdout.splitlines()[0]}")
    steps = [white_space, licence, lint, lambda: tests(COMPILERS[0], ["discover", "-s", "tests"], allowed),
             *(lambda other=other: tests(other, ["tests/test_samples.py"], allowed) for other in COMPILERS[1:]), documents]
    good = True
    for step in steps:
        state, said = step()
        first, _, rest = said.strip().partition("\n")
        print(f"{state:7} {first}" + (f"\n        {rest}".replace("\n", "\n        ") if rest else ""), flush=True)
        good &= state == "pass"
    print(f"result: {'pass' if good else 'fail'}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
