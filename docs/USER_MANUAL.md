# User manual

[日本語](USER_MANUAL.ja.md) · [README](../README.md) · [Format](spec/FORMAT.md) · [Samples](../samples/README.md) · [Glossary](GLOSSARY.md) · [FAQ](FAQ.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

How to read a run database, how to write a small one, and what to do when a reader complains. The rules are in the [format](spec/FORMAT.md); where this manual differs from it, the format holds.

[What you need](#what-you-need) · [Install the command](#install-the-command) · [Read a database](#read-a-database) · [Follow a failure](#follow-a-failure) · [Look at the files yourself](#look-at-the-files-yourself) · [Read it from your own program](#read-it-from-your-own-program) · [Write a small database](#write-a-small-database) · [Hand over one file](#hand-over-one-file) · [When something is wrong](#when-something-is-wrong) · [Run the tests](#run-the-tests) · [Limits of the two readers](#limits-of-the-two-readers)

## What you need

| To do this | You need |
| --- | --- |
| Read a database with `kirima-db read` | Python 3.11 or later, nothing else |
| Read one with `tools/reader_cpp/ksdb_dump.cpp` | A C++20 compiler and zlib |
| Triage a failure with the other commands of `kirima-db` | Python 3.11 or later. For the values of signals also [pywellen](https://pypi.org/project/pywellen/) |
| Run the tests | A C++20 compiler and zlib, beside Python |
| Look at a waveform | A viewer of your own, such as Surfer or GTKWave. This repository has none, but `kirima-db signal` prints what a signal did |

No program writes a run database yet. [M1](notes/m1-proposal.md) will make them from files that exist today. Until then, `samples/good` has databases to read, and [a script below](#write-a-small-database) writes a small one.

## Install the command

In the root of a clone of this repository:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
kirima-db --version
```

The command is there in each shell in which `.venv/bin/activate` ran. pip fetches setuptools to build the package; the command itself needs nothing but Python. `kirima-db --help` lists what it can do.

Without installing anything, `PYTHONPATH=src python3 -m kirima_db` stands for `kirima-db` in the root of this repository.

## Read a database

```sh
kirima-db read samples/good/assert-force.ksdb
```

```text
open complete
part waves waveform ok
part design design ok
…
span waves sim from="0" to="1060" scopes=[["tb"]]
stream attempts assert.attempt 2 records, kept some
record attempts#0 at="285" to="325" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
record attempts#1 at="335" to="375" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
…
stream forces force 1 records, kept all
record forces#0 at="300" to="380" object=signal["tb","dut","gnt"] data={"action":"force","after":"0","by":"statement","value":"0"}
…
```

The first line is the answer. The others say what stands behind it:

| Line | Says |
| --- | --- |
| `open complete` | The database is closed, and all of it could be read. `incomplete` and `refused` are the other answers |
| `error <code> <where>` | A part or a log that could not be read. `attempts:4` is line 4 of the log `attempts` |
| `note <code> <where>` | Something that does not stop the reading |
| `part <id> <role> <state>` | A file. The state is `ok`, `unreadable`, or `external` for a file that lies elsewhere |
| `span <part> <axis> from=… to=…` | From when to when a waveform was recorded, both ends included |
| `revision …`, `source "<file>" <digest>` | Which text of the sources ran, when the database says it |
| `stream <id> <kind> <n> records, kept <kept>` | A log. `kept some` says that the writer left events out |
| `record <id>#<n> …` | One event: its times, its object, its data |

The [format](spec/FORMAT.md#10-what-a-reader-says) lists the codes. The exit code gives the answer to a script:

| Exit code | Answer |
| --- | --- |
| 0 | `complete` |
| 1 | `incomplete` |
| 2 | `refused` |
| 3 | None: the program was called in a wrong way |

The reader in C++ prints the same lines and ends with the same codes. It reads folders, not the one-file form:

```sh
c++ -std=c++20 -O2 tools/reader_cpp/ksdb_dump.cpp -lz -o ksdb_dump
./ksdb_dump samples/good/assert-force.ksdb
```

## Follow a failure

The sample `assert-force` is a run in which an assertion failed twice. The first message of the simulator is `no grant` at 325 ns. It says when the failure was reported, and neither when the attempt began nor why it failed. The database leads from there to the cause.

![The signals clk, req and gnt from 270 to 400 ns, the force that holds gnt at 0 from 300 to 380, and the two attempts that failed at 325 and 375 while it was held.](diagrams/force-and-failure.svg)

1. `attempts#0` failed at 325, and `at` says that it began at 285. The time to look at begins there, not at the message.
2. The first link of `attempts#0` leads to `forces#0`, with the relation `active_during`: a force held `tb.dut.gnt` at 0 from 300 to 380, while the attempt ran.
3. In the log `events/forces.jsonl`, `forces#0` has a `source`: line 26 of `demo.sv`. That is the statement to look at. The two readers check `source` and do not print it.
4. The link `reads` names the signal `tb.gnt` at 325 with the point `sampled`. In a waveform viewer, look just before the edge at 325, not after it.
5. The stream `counts` says how the assertion did in the whole run: 18 attempts passed, 84 were vacuous, 2 were disabled. Only the two that ran during the force failed.

The waveform alone shows that `gnt` is 0. It does not show that a force holds it there.

`kirima-db brief samples/good/assert-force.ksdb` gathers these five things in one page, with the `source` of each record. How an AI goes on from there is in [Triage with an AI](AI_TRIAGE.md).

## Look at the files yourself

The manifest, the logs and the results are text. From the root of this repository:

```sh
python3 -m json.tool samples/good/assert-force.ksdb/manifest.json
grep '"n":' samples/good/assert-force.ksdb/events/attempts.jsonl
grep '"result":"fail"' samples/good/antecedent.ksdb/events/attempts.jsonl
gzip -dc samples/good/uvm.ksdb/events/transactions.jsonl.gz | head -3
```

Do not save a file from an editor. A closed database does not change, and the reader answers `part-size` or `part-digest` after a change of a single byte.

## Read it from your own program

This program prints the failed attempts and what is linked to them. It needs only the standard library, and calls `kirima-db`. Save it as `failures.py` in the root of this repository.

```python
"""Prints the failed attempts of a database, and what is linked to them."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

database = Path(sys.argv[1])
answer = subprocess.run(["kirima-db", "read", database], capture_output=True, encoding="utf-8").stdout
if not answer.startswith("open complete\n"):
    sys.exit(answer.partition("\npart ")[0])  # say what is wrong, not half of an answer

manifest = json.loads((database / "manifest.json").read_text(encoding="utf-8"))
paths = {part["id"]: part.get("path") for part in manifest["parts"]}
records = {}
for stream in manifest["streams"]:
    path = database / paths[stream["part"]]
    unpack = gzip.open if path.suffix == ".gz" else open
    names = []
    with unpack(path, "rt", encoding="utf-8", newline="\n") as log:
        for line in map(json.loads, log):
            if "n" in line:
                line["name"] = names[line["object"]] if "object" in line else ""
                records[f"{stream['id']}#{line['n']}"] = line
            elif "def" in line:
                names.append(".".join(line["path"]))

for name, record in records.items():
    if record["data"].get("result") == "fail":
        print(f"{name}: {record['name']} from {record['at']} to {record['to']}")
        for link in (r["data"] for r in records.values()):
            if link.get("from") == {"record": name}:
                print(f"  {link['relation']} {json.dumps(link['to'])} ({link['certainty']})")
```

```sh
python3 failures.py samples/good/assert-force.ksdb
```

```text
attempts#0: tb.a_gnt from 285 to 325
  active_during {"record": "forces#0"} (derived)
  reads {"signal": ["tb", "gnt"], "axis": "sim", "at": "325", "point": "sampled"} (observed)
  same_as {"part": "result", "pointer": "/first_error"} (derived)
attempts#1: tb.a_gnt from 335 to 375
  active_during {"record": "forces#0"} (derived)
```

What a program of your own has to mind:

| Mind this | Because |
| --- | --- |
| Look at the answer before the records | A log that cannot be read must not look like one without events |
| Look at `kept` before you count | With `some`, the writer left events out |
| Split a log at LF only | `str.splitlines` of Python splits at U+0085 and others too, and these may stand in a name |
| Read times as whole numbers of any size | They go up to 2^64 − 1. A `Number` of JavaScript is exact only up to 2^53 |
| Keep the path of an object as a list | A name may hold a dot. The program above joins the names only to print them |
| Do not show a link with `candidate`, or with a certainty that you do not know, as a cause | It may be wrong |
| Look at `recorded` before you trust an x | `$dumpoff` writes x for every signal, and the x of the design looks the same |
| Pass over members, kinds and lines that you do not know | A later writer may add them ([compatibility](spec/FORMAT.md#9-compatibility)) |

## Write a small database

A writer goes through five steps, so that a database is never half closed:

![Five steps: the manifest with the state open, the logs line by line, their last lines, the new manifest with sizes and digests in another file, and the rename that closes the database. Until the rename, a reader says incomplete.](diagrams/writer-steps.svg)

This program puts a waveform into a database, and one force that the waveform shows. Save it as `small.py`.

```python
"""Writes a small database: a waveform, and the log of one force that it shows."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

waveform, database = Path(sys.argv[1]), Path(sys.argv[2])
manifest = {
    "schema": "kirima-db.run/1",
    "state": "open",
    "keep": "all",
    "writer": {"name": "small", "version": "1"},
    "features": {"required": [], "append": [], "optional": []},
    "axes": [{"id": "sim", "kind": "ticks", "precision": "1ns"}],
    "parts": [
        {"id": "waves", "role": "waveform", "path": "waves/run.vcd", "axis": "sim"},
        {"id": "forces", "role": "stream", "path": "events/forces.jsonl"},
    ],
    "streams": [{"id": "forces", "kind": "force", "version": 1, "axis": "sim", "part": "forces", "kept": "all"}],
    "recorded": [{"part": "waves", "axis": "sim", "from": "0", "to": "78"}],  # the run ended at 78
}
log = [
    {"stream": "forces", "kind": "force", "version": 1, "axis": "sim", "fields": [
        {"name": "action", "type": "text"}, {"name": "value", "type": "bits"}, {"name": "by", "type": "text"}]},
    {"def": 0, "type": "signal", "path": ["tb", "d", "n"], "range": [3, 0]},
    {"n": 0, "at": "22", "to": "42", "object": 0, "data": {"action": "force", "value": "1010", "by": "statement"}},
    {"end": 1},
]


def write_manifest():
    new = database / "manifest.json.new"
    new.write_text(json.dumps(manifest, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(new, database / "manifest.json")


database.mkdir()
write_manifest()                                       # 1. open
for part in manifest["parts"]:
    (database / part["path"]).parent.mkdir()
shutil.copyfile(waveform, database / "waves/run.vcd")
with open(database / "events/forces.jsonl", "w", encoding="utf-8", newline="\n") as file:
    for line in log:                                   # 2. record, and 3. end the log
        file.write(json.dumps(line, allow_nan=False) + "\n")
for part in manifest["parts"]:                         # 4. sizes and digests
    raw = (database / part["path"]).read_bytes()
    part.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
manifest["streams"][0]["records"] = 1
manifest["state"] = "closed"
write_manifest()                                       # 5. one rename closes it
```

```sh
python3 small.py samples/material/force_bits.vcd small.ksdb
kirima-db read small.ksdb
```

```text
open complete
part waves waveform ok
part forces stream ok
span waves sim from="0" to="78"
stream forces force 1 records, kept all
record forces#0 at="22" to="42" object=signal["tb","d","n"][3,0] data={"action":"force","by":"statement","value":"1010"}
```

`allow_nan=False` makes Python stop at a value that is not JSON. Without it, `json.dumps` writes `NaN`, and a reader answers `log-line`.

## Hand over one file

A folder can be packed as one file, a ZIP archive with the same name ending:

```sh
cp -r samples/good/assert-force.ksdb run.ksdb
(cd run.ksdb && zip -X -r ../one.ksdb manifest.json . -x '.*' '*/.*')
kirima-db read one.ksdb
unzip one.ksdb -d back.ksdb
```

| Option | Why |
| --- | --- |
| `manifest.json` before `.` | The manifest comes first in the archive |
| `-x '.*' '*/.*'` | No hidden files. The Finder of macOS leaves `.DS_Store`, whose name breaks the rule for paths |
| `-X` | No user and group numbers of your machine |

Before you give a database to someone, look at what the tools wrote into their files. The result of kirimasim has the command line in `args`, and a VCD file has the name that it was written to in its header. Both can hold paths of your machine ([section 11](spec/FORMAT.md#11-what-must-not-be-in-it)).

## When something is wrong

| The reader says | Look at this first |
| --- | --- |
| `refused manifest-missing` | Is the path the folder that holds `manifest.json`, and not the one above it? |
| `refused manifest-json` | Was the file edited, or cut while it was copied? `python3 -m json.tool` shows the place, but not a member that stands twice |
| `refused schema`, `refused feature` | A newer program wrote the database. Take a newer reader |
| `refused manifest-field` | A member is missing, has a wrong value, or names an axis or a part that is not there. Or a log is in `parts` and not in `streams`. The writer has an error |
| `refused path`, `refused duplicate-id` | The rules for paths and ids in [section 3](spec/FORMAT.md#3-the-folder). The writer has an error |
| `refused archive` | An archive with hidden files, with a password, or compressed in another way than deflate. [Pack it again](#hand-over-one-file) |
| `error part-missing`, `part-size`, `part-digest` | The file was moved, edited, or not copied to its end. Take the original |
| `error log-…` | The number after the colon is the line. The writer has an error, or the file was changed and its digest made right again |
| `note not-closed` | The writer is still running, or it was stopped. The records up to the last whole line are good |
| `note span-unknown` | The writer did not say what the waveform covers. An x in it may be a pause |
| `note value-unknown` | A slip of the writer, or a newer program. A program that counts failures may miss events |
| `note ref-missing`, `ref-unknown` | A link, a parent or a printed line that leads to nothing: a slip of the writer, or a log that was cut or could not be read |
| `note file-unlisted` | A file that the writer does not know of, such as `.DS_Store` |
| `note kind-unknown`, `role-unknown`, … | A newer program, or a kind of your own. The rest is read |

An `incomplete` database is still of use: whatever has no error could be read, and is what the writer wrote.

## Run the tests

```sh
python3 -m unittest discover -s tests
```

The tests make the samples anew and compare them with those in the repository, read each with both readers, check the statements of the documents on the samples, and then compare the two readers on databases with small changes. `tests/test_triage.py` does the same for the commands for triage and their reports, and needs no compiler. Its tests of waveforms run only where pywellen is installed. These variables change them:

| Variable | Meaning |
| --- | --- |
| `KSDB_CHANGES` | How many changed databases, 3,000 without it. All tests together took 48 s with 3,000 and 169 s with 30,000, on the machine of the [last section](#limits-of-the-two-readers). `tests/test_triage.py` takes a tenth of the number |
| `KSDB_SEED` | Which changes, 1 without it. Another number makes other databases |
| `KSDB_COUNTS` | With any value, prints how often each answer came |
| `CXX` | The C++ compiler, `c++` without it |

When the readers differ, the test keeps the database as `ksdb-differs.ksdb` in the folder for temporary files, and names it. A difference is an error of a reader, or a place in the format that can be read in two ways.

`python3 tools/local_ci.py` runs the tests with g++ and with clang++, and all other checks that stand before a push ([CONTRIBUTING](../CONTRIBUTING.md#before-a-push)). CI runs the same.

To change the samples, change `tools/make_samples.py` and run `python3 tools/make_samples.py samples`. The [list of the samples](../samples/README.md) says what each one shows.

## Limits of the two readers

The readers are there to check the format, and are not made for speed. Both keep the lines that they print in memory, and a log while it is read. A waveform is read in pieces. Measured on 2026-12-26 on a virtual machine with two cores (Xeon, 2.3 GHz; Ubuntu 24.04.5, Python 3.13.18, GCC 13.3 with `-O2`):

| What was read | Python | C++ |
| --- | --- | --- |
| A log of 2,000,000 attempts, 199 MB | 31 to 44 s, 1.0 GiB of memory | 5 to 6 s, 0.9 GiB |
| A waveform of 1 GiB, for its digest | 0.8 s, 21 MiB | 4 s, 12 MiB |

A program that works with large logs should take them line by line, as [the program above](#read-it-from-your-own-program) reads them, and keep only what it needs.
