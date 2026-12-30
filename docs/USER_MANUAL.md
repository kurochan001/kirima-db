# User manual

[日本語](USER_MANUAL.ja.md) · [README](../README.md) · [Format](spec/FORMAT.md) · [Samples](../samples/README.md) · [Glossary](GLOSSARY.md) · [FAQ](FAQ.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

How to make run databases from a run or from a regression, how to read one, how to write a small one, and what to do when a reader complains. The rules are in the [format](spec/FORMAT.md); where this manual differs from it, the format holds.

[What you need](#what-you-need) · [Install the command](#install-the-command) · [Make a database of a run](#make-a-database-of-a-run) · [Make the databases of a regression](#make-the-databases-of-a-regression) · [Import formal results](#import-formal-results) · [Read a database](#read-a-database) · [Follow a failure](#follow-a-failure) · [Look at the files yourself](#look-at-the-files-yourself) · [Read it from your own program](#read-it-from-your-own-program) · [Write a small database](#write-a-small-database) · [Hand over one file](#hand-over-one-file) · [When something is wrong](#when-something-is-wrong) · [Run the tests](#run-the-tests) · [Limits of the two readers](#limits-of-the-two-readers)

## What you need

| To do this | You need |
| --- | --- |
| Make a database of a run with `kirima-db make` | Python 3.11 or later, and a run of [kirimasim](https://github.com/kurochan001/kirimasim) |
| Make the databases of a regression with `kirima-db regress` | Python 3.11 or later, and a regression of [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) that ran kirimasim |
| Read a database with `kirima-db read` | Python 3.11 or later, nothing else |
| Read one with `tools/reader_cpp/ksdb_dump.cpp` | A C++20 compiler and zlib |
| Triage a failure with the other commands of `kirima-db` | Python 3.11 or later. For the values of signals also [pywellen](https://pypi.org/project/pywellen/) |
| Run the tests | A C++20 compiler and zlib, beside Python |
| Look at a waveform | A viewer of your own, such as Surfer or GTKWave. This repository has none, but `kirima-db signal` prints what a signal did |

`samples/good` has databases to read, without a run of your own.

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

## Make a database of a run

`kirima-db make` takes the files that one run of kirimasim left. It works after the run, starts nothing, and changes none of these files. Call it in the folder in which kirimasim ran, since the names of files are seen from there.

```sh
kirima-db sources rtl tb > sources.json
kirimasim <options and files> --result=result.json --wave=run.fst --wave-digest=sha256 > run.log 2>&1
kirima-db make run.ksdb --result result.json --log run.log --sources sources.json
kirima-db brief run.ksdb
```

| Step | Why |
| --- | --- |
| `sources` before the run | It takes the digests of the source files, so that the database can say which text ran. Name files, or folders for all files in them but those whose names begin with a dot. In a work tree of Git it also names the commit, if none of these files differs from it |
| `--result` | How the run ended, and which waveforms and coverage files belong to it |
| `--wave-digest=sha256` | Puts the digest of the waveform into the result. Without it, `make` cannot tell whether a waveform is the one of this run |
| `> run.log 2>&1` | The printed text. UVM prints to standard output, and kirimasim writes `$error` and its like to standard error, so both are needed |

The run of the sample `printed` as an example:

```sh
cd samples/material
kirima-db sources adder.sv printed_tb.sv > sources.json
kirima-db make run.ksdb --result printed.result.json --log printed.stdout.txt --sources sources.json
```

```text
made run.ksdb, keep failure: a message is an error or a fatal
part result attachments/result.json
part waves waves/printed.fst
part log attachments/log.txt
stream messages 9 records, kept all
sources 2 files…
…
```

### What goes in

![Five rows, from a file of a run by a check to a part of the database. The result: its schema. The waveforms and the coverage: the digest in the result. The printed log: the counts of UVM and of the simulator, and the time of the end. The sources: the same digests before and after the run. What could not be compared, or was left out, is said.](diagrams/from-files.svg)

| File | It goes in |
| --- | --- |
| Result | Always |
| Coverage that the result names | When it has the digest that the result gives |
| Waveform that the result names | Of a run that failed, when it has that digest, up to 1 GiB |
| Printed text | Of a run that failed, as the part `log`. Of a run that passed, only its digest, by which you can tell the file later |
| Messages in the printed text | Of a run that failed, a record for each, with its place in the text. Of a run that passed, how many there were, and the last one of each object and ID |
| Digests of the sources | For the files that still have them after the run |

Where the result gives no digest, a file goes in when it is not newer than the result and begins as a file of its kind does, and `make` says that it could not compare. A log above 1 MiB is compressed with gzip.

A run counts as failed when its exit code is not 0, when its result has a `first_error`, when a message is an error or a fatal, or when there is no result. This decides only what is kept. Whether the run passed is for [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) to say.

| Option | Meaning |
| --- | --- |
| `--result <file>`, `--log <file>` | The two files above. One of them is enough. A run that was killed leaves no result |
| `--sources <file>` | What `kirima-db sources` printed before the run |
| `--design <file>` | What `kirimasim inspect --format=json` printed |
| `--root <folder>` | Where the names of source files begin in the database. The working directory, if left out |
| `--keep auto\|summary\|failure\|all` | What to keep ([section 12](spec/FORMAT.md#12-what-is-kept) of the format). `auto` takes `failure` for a run that failed, and else `summary` |
| `--events <file>` | Output of the [trial recorder](#use-the-trial-recorder). Requires `--result` |
| `--failed` | The run failed, whatever its files say |
| `--one-file` | Write the [one-file form](#hand-over-one-file) |

### What it says

What went in stands on standard output. What is to be said of the rest goes to standard error:

| Line | Says |
| --- | --- |
| `without <what>: <why>` | It had to be left out, such as a waveform with another digest |
| `unproven <what>: <why>` | It went in, or was counted, and could not be compared |
| `note <text>` | Something to know. Nothing is missing |
| `error <why>` | No database was written |

Who gets only the database has these lines too: `make` puts them into the part `make`, and `brief` shows them.

| Exit code | Meaning |
| --- | --- |
| 0 | All of it went in |
| 1 | There is a database, and a line with `without` or `unproven` |
| 2 | No database was written. One that is there already is never written over |
| 3 | The program was called in a wrong way |

### Which messages it finds

It finds the messages of UVM in the form of UVM's own report server, those of `$info` to `$fatal`, and the errors of the simulator. A line of the design may look like a message, and a testbench may print its messages in another form. So `make` compares their number with the summary that UVM prints at its end, and with the result. Only when both agree does the log of messages have `kept` `all`. Otherwise it has `some`, and `make` says what differs.

UVM prints times as `$timeformat` tells it, often without a unit. `make` then takes the unit with which the summary of UVM stands at the end of the run. When none fits, the messages have no time. When the times have fewer digits than the precision, they were rounded, and a message has `at` and `to`: it stands somewhere from the one to the other. With `$timeformat(-9, 3, " ns")` each time has its unit, also in a run that was stopped before UVM printed its summary, and with a precision of 1 ps nothing is rounded.

It does not find:

- a message of UVM that stands behind other text on its line, which the design printed with `$write`. The numbers then differ
- what the simulator prints without a scope and a time, such as its warnings about the sources and its timing violations. They are in the printed text
- attempts of assertions, forces and transactions. A recorder can supply the first two

This was tried with kirimasim 0.7.4 and UVM 2020.3.1 and in [two more configurations](notes/m1-integration-2026-12-30.md). Other versions are not confirmed: compare the messages with the printed text once.

### Use the trial recorder

The [trial](notes/m2a-proposal.md) ran with kirimasim 0.7.5 (`b6266ce0e`). Set `KIRIMASIM_INCLUDE` to the directory with `sv_vpi_user.h` and `vpi_user.h` of that version. Use fresh output names in the repository root. On macOS add `-undefined dynamic_lookup` to the compiler arguments. The simulator loads the library.

```sh
c++ -std=c++20 -O2 -shared -fPIC -I"$KIRIMASIM_INCLUDE" tools/recorder/events.cpp -o events.so
run_id=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
KIRIMA_DB_EVENTS=events.txt kirimasim --vpi=./events.so --result=result.json --wave=run.vcd --wave-digest=sha256 tools/recorder/example.sv "+KSDB_RUN=$run_id" > run.log 2>&1
kirima-db make recorded.ksdb --result result.json --log run.log --events events.txt
kirima-db brief recorded.ksdb
kirima-db records recorded.ksdb --stream attempts
```

The example fails an assertion on purpose. `brief` shows a failure from tick 5 to 15 and a force from 7 to 17. It omits the successful attempt. Use `records` to see that one from 15 to 25 too. The attempt that started at 25 was pending at the end. An overlap alone cannot establish the cause.

Choose a new ID each time. Import checks it against the arguments in the result and compares the time precision and end tick. The ID helps detect mix-ups. The recorder never overwrites a file. A cut recording, unmatched callbacks or overlapping forces on one signal stop the import. A `summary` keeps counts by outcome and omits force intervals.

The trial handles concurrent assertions with simple hierarchical names and statement forces and releases of whole signals. Coverage is `some`. It does not support bit selections, killed attempts, forces through UVM or transactions. The forced value is the one at the callback. Read the waveform for changes during the run. A [UVM trial](notes/recorder-2026-12-30.md) compared all 21,280 attempts with their counts.

### Time and memory

In the [runs that were tried](notes/m1a-2026-12-26.md#what-was-tried), most logs had a few kilobytes, and `make` took a few milliseconds for them after Python had started. Two larger ones, on the machine of the [last section](#limits-of-the-two-readers):

| Printed text | `make` | `brief` |
| --- | --- | --- |
| 9.4 MB with 60,021 messages | 0.8 s, 54 MiB of memory | 1.8 s, 135 MiB |
| 103 MB with 659,981 messages | 7 s, 353 MiB | 22 s, 1.2 GiB |

## Make the databases of a regression

`kirima-db regress` makes a database of each attempt of a regression of [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress). An attempt is one run of a test with one seed. A rerun to get the waveform is another one. Call it in the folder in which the regression was started.

![Four attempts of a regression, and the database that each gets. random/1 and random/3 passed, and become one file each. random/2 failed twice: attempt-1 has all messages and the printed text, and attempt-2, the rerun, has the waveform too. Below: kirimasim-regress triage puts the failures into groups and names an attempt of each, and kirima-db brief begins with the first failure of that run.](diagrams/regression.svg)

```sh
kirima-db sources rtl tb > sources.json
kirimasim-regress run <plan> --out out/nightly --wave-rerun
kirima-db regress out/nightly --out databases --log out/run.log --sources sources.json
kirimasim-regress triage out/nightly
kirima-db brief databases/<test>/<seed>/<attempt>.ksdb
```

The small regression in `samples/material` as an example. Its adder loses the carry, and one seed of three shows it:

```sh
cd samples/material
kirima-db regress regression --out databases
```

```text
note random/2/attempt-1: attempt-2 is another run of this test with this seed, and has a waveform
made databases/random/1/attempt-1.ksdb, keep summary: kirimasim-regress says pass
made databases/random/2/attempt-1.ksdb, keep failure: kirimasim-regress says fail, and the exit code is 1
made databases/random/2/attempt-2.ksdb, keep failure, with waves: kirimasim-regress says fail, and the exit code is 1
made databases/random/3/attempt-1.ksdb, keep summary: kirimasim-regress says pass
regression 4 attempts, 2 failed: 4 databases, 1 with waves
```

On this regression `triage` names `random / 2 / attempt 1`. Begin with the database of that attempt, or with the one of its rerun, which has the waveform. The database of the first attempt says so too: the line with `note` stands in its brief. A group is one symptom, and not always one cause. Look at one of each group first.

### After a correction

Run the failed seeds again, make their databases, and put two with the same name side by side:

```sh
kirima-db sources rtl tb > sources-2.json
kirimasim-regress run --rerun out/nightly --root . --out out/confirm
kirima-db regress out/confirm --out confirmed --log out/run.log --sources sources-2.json
kirima-db compare databases/<test>/<seed>/attempt-1.ksdb confirmed/<test>/<seed>/attempt-1.ksdb
```

`compare` says which failures are gone, and what speaks against the second run as a proof. One such point is a check that says nothing when it passes, since a check that did not run says nothing either. So let the testbench report what it compared, with `$info` or a message of UVM.

### Where it looks for the files

| Who started kirimasim | Result | Printed text |
| --- | --- | --- |
| kirimasim-regress itself | `result.json` in the folder of the attempt | `output.log` |
| A runner script | `out/result.json` | The file that `--log` names, such as `out/run.log`. Without it, `output.log` |
| A runner script, for several simulations | `out/<name>/result.json` for each | The same file in each of these folders, such as `out/<name>/run.log` |

A database holds one run. So several simulations of one attempt get one each, such as `attempt-1.<name>.ksdb`. An attempt in which kirimasim did not run gets none. This is said when it failed.

### What is not as with make

- kirimasim-regress says whether an attempt failed, and `--keep auto` follows it. What it calls `pass` is kept as a `summary`, in one file. All else is kept as `failure`, in a folder. A passed run above the [one-file limits](#hand-over-one-file) also gets a folder.
- Each attempt has a new folder. So a waveform in it belongs to the attempt, also when the result gives no digest of it.
- The regression may lie elsewhere than where it ran, for example when it comes from a server. `regression.json` says where that was, and the files are found where they are now.
- The names of the sources begin at the root of the plan.
- What holds for several attempts is said once, with the first of them and how many more there are.

| Option | Meaning |
| --- | --- |
| `--out <folder>` | A new folder for the databases. It must not be there yet |
| `--log <file>` | The log of the simulator, seen from the folder of an attempt |
| `--sources <file>` | What `kirima-db sources` printed before the regression |
| `--root <folder>`, `--keep <what>` | As for `make` |

| Exit code | Meaning |
| --- | --- |
| 0 | Each run of kirimasim has a database, and all of it went in |
| 1 | The databases are there, and a line with `without` or `unproven` |
| 2 | An attempt has no database that should have one, or there is none at all |
| 3 | The program was called in a wrong way |

This was [tried](notes/m1b-2026-12-26.md) with kirimasim-regress at `33024fa`. A regression of 1,000 attempts took 8 s and 33 MiB of memory, on the machine of the [last section](#limits-of-the-two-readers). The databases need as much room as the files that go in: 2.4 GB there, nearly all of it coverage.

## Import formal results

Run the checker first. The [M1c proposal](notes/m1c-proposal.md) names the versions tried and the results. Give the database a new name. Add `--one-file` to pack it into one file.

```sh
kirima-db formal checks.ksdb --report out/formal.json --root out
kirima-db formal failure.ksdb --report failed/report.json
kirima-db formal proof.ksdb --unr out/unr
kirima-db brief proof.ksdb
kirima-db records proof.ksdb --stream links
```

`--report` keeps `kirimasim-regress.formal/1` or `kirimasim-formal/1` verbatim. `brief` shows the checks and any reported depth or sample. `bounded` and `unreached` hold only within the bound. Exit code 0 means the import succeeded. Look at the report for the outcome of the run.

Traces are relative to the directory of the report or to `--root`. VCD and FST files are waveforms. Files ending in `.json`, `.yw`, `.trace` or `.witness` are attachments. Each trace may be up to 1 GiB. Where the report has no digest, check that the waveform belongs to the run. To link a separate waveform as a candidate, try `--trace cp_pattern replay.vcd --map cp_pattern 10000 5000 sampled`. For a check that already names a file, use just `--map`. Repeat the options for other checks.

`--map` takes the check name, ticks per sample, offset and either `sampled` before the changes or `end` after them. In this example read sample 4 just before the changes at tick 45000. Give `signal` the tick count. InFormal traces and UNR replays get [maps](spec/FORMAT.md#5-axes-and-times) automatically when the VCD header and timing match the known convention. Without a map the time of a sample is unknown.

Give `--unr` the directory of a complete analysis. It keeps the manifest and original report, plus the common export, points and review candidates where available. It checks the SHA-256 of each output it takes, including replay waveforms, check and proof reports and certificates. It leaves out source files and scripts. `unreached` alone cannot tell you whether a point was proved unreachable. Read the verdict and reason on the `unr` line of `brief`. The command never checks the proof anew, runs a replay command or decides an exclusion.

Reports and waveforms may hold design names, absolute paths and commands. Review the attachments before sharing the database.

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
| `stream <id> <kind> <n> records, kept <kept>` | A log. `kept some` says that there may be events of its kind that it does not have |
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

The Python tools pack and unpack up to 4,096 entries including directories, 4 GiB of files in total after extraction and a 16 MiB manifest. A read of the ZIP central directory is limited to 4 MiB. Use a folder for larger runs. These [operating limits](notes/archive-proposal.md) apply to the outer ZIP. Reading gzip logs and parsing the contents can use more memory.

Before you give a database to someone, look at what the tools wrote into their files. The result of kirimasim has the command line in `args`, and a VCD file has the name that it was written to in its header. Both can hold paths of your machine ([section 11](spec/FORMAT.md#11-what-must-not-be-in-it)).

## When something is wrong

| The reader says | Look at this first |
| --- | --- |
| `refused manifest-missing` | Is the path the folder that holds `manifest.json`, and not the one above it? |
| `refused manifest-json` | Was the file edited, or cut while it was copied? `python3 -m json.tool` shows the place, but not a member that stands twice |
| `refused schema`, `refused feature` | A newer program wrote the database. Take a newer reader |
| `refused manifest-field` | A member is missing, has a wrong value, or names an axis or a part that is not there. Or a log is in `parts` and not in `streams`. The writer has an error |
| `refused path`, `refused duplicate-id` | The rules for paths and ids in [section 3](spec/FORMAT.md#3-the-folder). The writer has an error |
| `refused archive` | An archive with hidden files, with a password, with the manifest out of order, over the limits, or compressed in another way than deflate. [Pack it again](#hand-over-one-file) |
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

The tests make the samples anew and compare them with those in the repository, read each with both readers, check the statements of the documents on the samples, and then compare the two readers on databases with small changes. `tests/test_make.py` and `tests/test_regress.py` make databases from the files in `samples/material`, and from such files with small changes, and read them with both readers. `tests/test_triage.py` tests the commands for triage and their reports in the same way, and needs no compiler. Its tests of waveforms run only where pywellen is installed. These variables change them:

| Variable | Meaning |
| --- | --- |
| `KSDB_CHANGES` | How many changed databases, 3,000 without it. All tests together took 97 s with 3,000 and 271 s with 30,000, on the machine of the [last section](#limits-of-the-two-readers). `tests/test_make.py` and `tests/test_triage.py` take a tenth of the number, and `tests/test_regress.py` a twentieth |
| `KSDB_SEED` | Which changes, 1 without it. Another number makes other databases |
| `KSDB_COUNTS` | With any value, prints how often each answer came |
| `CXX` | The C++ compiler, `c++` without it |

When the readers differ, the test keeps the database as `ksdb-differs.ksdb` in the folder for temporary files, and names it. A difference is an error of a reader, or a place in the format that can be read in two ways.

`python3 tools/local_ci.py` runs the tests with g++ and with clang++, and all other checks that stand before a push ([CONTRIBUTING](../CONTRIBUTING.md#before-a-push)). CI runs the same.

To change the samples, change `tools/make_samples.py` and run `python3 tools/make_samples.py samples`. The [list of the samples](../samples/README.md) says what each one shows.

After reviewing a [blind trial](notes/triage-trial-proposal.md), run `python3 tools/score_triage.py reviews.csv` to compare the four conditions. See `--help` for column order and scoring. Each case needs all conditions and the same number of repeats. A rate with no observations is `null`.

## Limits of the two readers

The readers are there to check the format, and are not made for speed. Both keep the lines that they print in memory, and a log while it is read. A waveform is read in pieces. Measured on 2026-12-26 on a virtual machine with two cores (Xeon, 2.3 GHz; Ubuntu 24.04.5, Python 3.13.18, GCC 13.3 with `-O2`):

| What was read | Python | C++ |
| --- | --- | --- |
| A log of 2,000,000 attempts, 199 MB | 31 to 44 s, 1.0 GiB of memory | 5 to 6 s, 0.9 GiB |
| A waveform of 1 GiB, for its digest | 0.8 s, 21 MiB | 4 s, 12 MiB |

A program that works with large logs should take them line by line, as [the program above](#read-it-from-your-own-program) reads them, and keep only what it needs.
