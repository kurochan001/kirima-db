# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The command kirima-db itself: its versions, its help, and how the package is described."""
import os
import re
import subprocess
import sys
import tomllib
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "src"), os.path.join(HERE, "tests")]
from kirima_db import __version__, cli  # noqa: E402
from test_samples import ENVIRONMENT, PROGRAM  # noqa: E402


def run(*arguments):
    done = subprocess.run([*PROGRAM, *arguments], capture_output=True, encoding="utf-8", env=ENVIRONMENT, timeout=60)
    return done.returncode, done.stdout, done.stderr


class Command(unittest.TestCase):
    def test_the_versions(self):
        code, out, wrong = run("--version")
        self.assertEqual((code, wrong), (0, ""))
        self.assertRegex(out, rf"^kirima-db {re.escape(__version__)} \(Python \d+\.\d+\.\d+\S*, pywellen (\d+\.\S+|not installed)\)\n$")

    def test_the_help(self):
        """It names each command, and each command has a help of its own."""
        code, out, _ = run("--help")
        self.assertEqual((code, re.findall(r"^  kirima-db (\w+) ", out, re.M)), (0, list(cli.COMMANDS)))
        for command in cli.COMMANDS:
            with self.subTest(command):
                code, out, _ = run(command, "--help")
                self.assertEqual((code, out.split()[:3]), (0, ["usage:", "kirima-db", command]))

    def test_a_call_without_a_command(self):
        for arguments in ((), ("no-such-command",), ("--no-such-option",), ("read",), ("read", "a", "--json")):
            with self.subTest(arguments):
                code, out, wrong = run(*arguments)
                self.assertEqual((code, out, wrong.startswith("usage: kirima-db")), (3, "", True))

    def test_the_package(self):
        """It has one command, and needs nothing but Python."""
        with open(os.path.join(HERE, "pyproject.toml"), "rb") as file:
            project = tomllib.load(file)["project"]
        self.assertEqual((project["scripts"], project["dependencies"]), ({"kirima-db": "kirima_db.cli:main"}, []))
        self.assertEqual((project["requires-python"], project["license"]), (">=3.11", "Apache-2.0 WITH LLVM-exception"))

    def test_the_commands_in_the_documents(self):
        """The guide has a row for each command of triage, and no document names a command that is not there."""
        for end in (".md", ".ja.md"):
            with open(os.path.join(HERE, "docs", "AI_TRIAGE" + end), encoding="utf-8") as file:
                self.assertEqual(re.findall(r"^\| `(\w+) <name>\.ksdb", file.read(), re.M), list(cli.TRIAGE))
            for name in ("README", "docs/AI_TRIAGE", "docs/USER_MANUAL", "docs/GLOSSARY", "docs/FAQ", "docs/spec/FORMAT", "docs/spec/TRIAGE", "samples/README"):
                with self.subTest(name + end), open(os.path.join(HERE, name + end), encoding="utf-8") as file:
                    text = file.read()
                    blocks = "".join(re.findall(r"^```sh\n.*?^```", text, re.M | re.S))
                    named = re.findall(r"^kirima-db (\S+)", blocks, re.M) + re.findall(r"`kirima-db ([\w-]+)[^`]*`", text)
                    self.assertLessEqual(set(named), {*cli.COMMANDS, "--version", "--help"})


if __name__ == "__main__":
    unittest.main()
