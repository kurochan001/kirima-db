# kirima-db

We use AI to assist development. People decide specifications and acceptance. [AI policy](AI_POLICY.md)

[日本語](README.ja.md)

[User manual](docs/USER_MANUAL.md) · [Triage with an AI](docs/AI_TRIAGE.md) · [Format](docs/spec/FORMAT.md) · [Samples](samples/README.md) · [Guide to the documents](docs/README.md) · [Glossary](docs/GLOSSARY.md) · [FAQ](docs/FAQ.md) · [Security](SECURITY.md)

[![CI](https://github.com/kurochan001/kirima-db/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirima-db/actions/workflows/ci.yml?query=branch%3Amain)
[![Format 1, approved and not frozen](https://img.shields.io/badge/format-1%2C%20not%20frozen-875400)](docs/spec/FORMAT.md)
[![Import for M1a, M1b and M1c](https://img.shields.io/badge/M1a%20to%20M1c-available-40556B)](docs/USER_MANUAL.md#import-formal-results)
[![Python 3.12 or later](https://img.shields.io/badge/Python-3.12%2B-326487?logo=python&logoColor=white)](#try-it)
[![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)](docs/USER_MANUAL.md#read-a-database)
[![Tested on Linux and macOS](https://img.shields.io/badge/tested%20on-Linux%20and%20macOS-40556B)](#status)
[![Licence: Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

### Use of commercial simulators and other commercial EDA tools

Commercial software licenses may restrict reverse engineering, use of a product to develop competing products, and publication of comparisons and evaluation results.

To avoid license violations, keep development independent and make verification reproducible, this project prohibits the following activities regardless of the license terms of any individual product.

- Running commercial simulators or other commercial electronic design automation (EDA) tools for the purpose of development, investigation, comparison, or verification within this project
- Comparing behavior, performance or results with those of these products
- Reverse engineering these products or investigating how they work internally
- Asking a third party to perform any of the above activities
- Using or posting output or diagnostics from these products

This prohibition also covers third-party results, anonymized excerpts and summaries. Sharing this material through file attachments or external links is also prohibited.

Base implementation and verification on published standards and specifications, minimal examples you create to reproduce the behavior, analytical solutions, independent reference models and [open-source tools approved by the project](docs/OPEN_SOURCE_TOOLS.md).

## Project overview

kirima-db defines a run database: a folder that holds what one run of [kirimasim](https://github.com/kurochan001/kirimasim) or of a tool around it gave. The waveform, the result and the coverage go in as the tools write them. Attempts of assertions, transactions and forces, which do not fit in those files, go in as logs, with links between them.

After a run fails, what is known about it is spread over several files. The waveform has the values, and the result file has the first error. When the failed attempt began, which force was held, and which value the assertion read are in none of them. A run database keeps all of this together, so that a person or a program can go from a failure to its cause.

![Left: what a run leaves, as files that tools write today and as events that a recorder takes. Middle: the run database, a folder with a manifest, the files, logs and links. Right: questions that it can answer, such as which force was held when an assertion failed. The command make puts the files in. A trial recorder handles attempts and statement forces.](docs/diagrams/overview.svg)

## Status

| What | On 2026-12-26 |
| --- | --- |
| The [format](docs/spec/FORMAT.md), version 1 | Approved, not frozen. It may still change, each time with the approval of the maintainer. On 2026-12-26 these were approved, in the format and in the rules for a report: [six points for triage by an AI](docs/notes/ai-triage-2026-12-26.md), [ten after a review](docs/notes/review-2026-12-26.md#what-changed-in-the-texts), [four for M1](docs/notes/m1-proposal.md#what-changes-in-the-format), and [one after M1a](docs/notes/m1a-2026-12-26.md#still-open) |
| [Samples](samples/README.md) and two readers, in Python and C++ | Here. Tested on Linux and macOS |
| [Triage with an AI](docs/AI_TRIAGE.md): a brief of a failed run, and [reports](docs/spec/TRIAGE.md) that a program checks | Here. The rules for a report are approved, not frozen. The commands may still change |
| [`kirima-db make`](docs/USER_MANUAL.md#make-a-database-of-a-run): a database from the files that one run of kirimasim left | Here. Tried with kirimasim 0.7.4 and UVM 2020.3.1, then [0.7.5 and two UVM libraries](docs/notes/m1-integration-2026-12-30.md). The commands may still change |
| [`kirima-db regress`](docs/USER_MANUAL.md#make-the-databases-of-a-regression): a database of each attempt of a regression of kirimasim-regress | Here. Tried with kirimasim-regress at `33024fa`. The commands may still change |
| [`kirima-db formal`](docs/USER_MANUAL.md#import-formal-results) for checks, counterexamples and UNR decisions | Here. Follows the [M1c proposal](docs/notes/m1c-proposal.md). The command may still change |
| [A recorder of events during a run](docs/USER_MANUAL.md#use-the-trial-recorder) | Trial version for assertion attempts and statement forces. UVM transactions are still to come |
| Release | None |

The [review of 2026-12-25](docs/notes/review-2026-12-25.md) lists what was found and corrected, and six questions about the format with their answers. The [review of 2026-12-26](docs/notes/review-2026-12-26.md) is about triage: another AI found twelve faults, which are corrected.

## Try it

With Python 3.12 or later, in the root of a clone of this repository:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

This gives you the command `kirima-db`. Let it read a sample:

```sh
kirima-db read samples/good/assert-force.ksdb
```

It lists the parts and records of a run in which a `force` makes an assertion fail:

```text
open complete
part waves waveform ok
…
record attempts#0 at="285" to="325" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
…
record forces#0 at="300" to="380" object=signal["tb","dut","gnt"] data={"action":"force","after":"0","by":"statement","value":"0"}
…
record links#0 data={"by":"make_samples","certainty":"derived","from":{"record":"attempts#0"},"relation":"active_during","to":{"record":"forces#0"}}
…
```

The links at the end tie the two failures to that force. In the waveform, the same run looks like this:

![clk, req and gnt from 270 to 400 ns. gnt rises at 295, and a force holds it at 0 from 300 to 380. The two attempts that begin at 285 and 335 read 0 at each of their four clock edges, and fail at 325 and 375.](docs/diagrams/force-and-failure.svg)

The [user manual](docs/USER_MANUAL.md) follows this failure step by step, and has a program that writes a small database.

The tests also need a C++20 compiler and zlib:

```sh
python3 -m unittest discover -s tests
```

They read every sample with both readers, and then compare the two on 3,000 databases with small changes. `KSDB_CHANGES` sets that number.

## Make one from your own run

After a run of kirimasim, `kirima-db make` puts its files into a database. The first line comes before the run:

```sh
kirima-db sources rtl tb > sources.json
kirimasim <options and files> --result=result.json --wave=run.fst --wave-digest=sha256 > run.log 2>&1
kirima-db make run.ksdb --result result.json --log run.log --sources sources.json
```

It also finds the messages of UVM and of `$error` in the printed text, counts them, and compares the number with the one that UVM and the simulator give. What it could not compare, or had to leave out, it says. The [user manual](docs/USER_MANUAL.md#make-a-database-of-a-run) explains the options and what goes in.

After a regression of kirimasim-regress, one command does this for each attempt:

```sh
kirima-db regress out/nightly --out databases --log out/run.log --sources sources.json
```

`kirimasim-regress triage` puts the failures into groups and names an attempt of each. The database of that attempt is [the one to begin with](docs/USER_MANUAL.md#make-the-databases-of-a-regression).

## Let an AI find the cause

An AI can follow a failure back to its cause, and it can also make up what it did not see. So a program stands before it and after it. `brief` says in a few lines what failed, what was going on at that time, and what the database does not say:

```sh
kirima-db brief samples/good/scoreboard.ksdb --sources samples/material
```

From there the AI goes back to the place where the run first went wrong, with `records` for the events and `signal` for the values. It writes what it finds as a report beside the database, and quotes what it rests on. `check` compares each quote with what stands there. A finding stays a candidate until a person or a further run confirms it, and `compare` shows whether that run proves anything.

![From a failed run to a confirmed cause, in five steps: a brief by a program, a look and a report by the AI, a check of every quote by a program, and an answer by a person or a further run.](docs/diagrams/ai-triage.svg)

The [guide](docs/AI_TRIAGE.md) follows a failed UVM test through these steps, and has the rules for the AI. To put one to work, name the database and that file.

## What goes in

| What | Written by | Role in the database |
| --- | --- | --- |
| Waveform, FST or VCD | `kirimasim --wave=<file>` | `waveform` |
| Result of the run | `kirimasim --result=<file>` | `result` |
| Coverage | `kirimasim --coverage=<file>` | `coverage` |
| Design | `kirimasim inspect --format=json` | `design` |
| Reports of formal verification and of kirimasim-unr | These tools | `formal` |
| Printed text, such as the output of a run | The simulator | `log` |
| Messages, and how many there were | `kirima-db make`, from the printed text | `stream` |
| Attempts of assertions, forces, transactions | A recorder, through VPI and UVM | `stream` |
| Links | Programs that find what belongs together | `stream` |
| Reports of triage | An AI, a program or a person, after the run | None: they stand beside it, in `extensions/triage/` |

## Contents of the repository

| Path | Content |
| --- | --- |
| [docs/spec/FORMAT.md](docs/spec/FORMAT.md) | The format |
| [docs/USER_MANUAL.md](docs/USER_MANUAL.md) | How to make a database, read one, write a small one, and find what is wrong |
| [docs/AI_TRIAGE.md](docs/AI_TRIAGE.md), [docs/spec/TRIAGE.md](docs/spec/TRIAGE.md) | How an AI triages a failure, and what a report of it holds |
| [docs/FAQ.md](docs/FAQ.md), [docs/GLOSSARY.md](docs/GLOSSARY.md) | Questions with answers, and the words |
| [docs/notes/m0-proposal.md](docs/notes/m0-proposal.md) | What was chosen, tried and not confirmed |
| [docs/diagrams](docs/diagrams/README.md) | The figures |
| [samples/good, samples/bad](samples/README.md) | Databases, each with the lines that a reader must say of it |
| [samples/triage](samples/README.md#triage) | Reports of triage, each with the lines that the check must say of it |
| [samples/material](samples/README.md#material) | The outputs of kirimasim that samples are made from |
| `src/kirima_db` | The command `kirima-db`: the maker of databases, a reader, the brief, the records that fit, the values of signals, two runs side by side, and the check of reports |
| `tools/reader_cpp/ksdb_dump.cpp` | A second reader, written separately from the same text |
| `tools/make_samples.py` | Makes the samples |
| `tools/local_ci.py` | The checks before a push. CI runs the same |
| [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md) | The rules for who works on this repository, and what an AI assistant adds to them |

## The kirimasim series

This repository is one of the kirimasim series. How the repositories relate is in the [README of kirimasim](https://github.com/kurochan001/kirimasim#related-repositories).

| Repository | What it has to do with a run database |
| --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | The SystemVerilog simulator. It writes the waveform, the result, the coverage and the design |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | Runs a verification plan and judges the runs. Verdicts, goals and exclusions stay there |
| [kirimasim-formal](https://github.com/kurochan001/kirimasim-formal), [kirimasim-formal-native](https://github.com/kurochan001/kirimasim-formal-native) | Two formal checkers. Their reports and traces can go in, on an axis of samples |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | Looks into coverage points that were not reached. Its reports and replays can go in |
| [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) | Shows the results of the series in VS Code. It does not read run databases yet |
| [kirima-uvm](https://github.com/kurochan001/kirima-uvm), [kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) | A UVM library and a UVM environment to copy. Their transactions are events for a log |
| [kirimaspice](https://github.com/kurochan001/kirimaspice), [kirimasim-ams](https://github.com/kurochan001/kirimasim-ams), [kirimasim-fmi](https://github.com/kurochan001/kirimasim-fmi) | SPICE, mixed-signal simulation and FMI 3. The axes `seconds` and `superdense` are meant for them, and were not tried with them |

## Licence

Apache-2.0 WITH LLVM-exception ([LICENSE](LICENSE)).

The [sample logs](samples/README.md#uvm-in-the-sample-logs) include one line of UVM source code under Apache-2.0.
