# kirima-db

[日本語](README.ja.md)

[User manual](docs/USER_MANUAL.md) · [Format](docs/spec/FORMAT.md) · [Samples](samples/README.md) · [Guide to the documents](docs/README.md) · [Glossary](docs/GLOSSARY.md) · [FAQ](docs/FAQ.md)

[![Format 1, approved and not frozen](https://img.shields.io/badge/format-1%2C%20not%20frozen-875400)](docs/spec/FORMAT.md)
[![M0, the format, is done](https://img.shields.io/badge/M0%20format-done-40556B)](docs/notes/m0-proposal.md)
[![Python 3.11 or later](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#try-it)
[![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)](docs/USER_MANUAL.md#read-a-database)
[![Tested on Linux](https://img.shields.io/badge/tested%20on-Linux-FCC624?logo=linux&logoColor=black)](#status)
[![Licence: Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirima-db defines a run database: a folder that holds what one run of [kirimasim](https://github.com/kurochan001/kirimasim) or of a tool around it gave. The waveform, the result and the coverage go in as the tools write them. Attempts of assertions, transactions and forces, which do not fit in those files, go in as logs, with links between them.

After a run fails, what is known about it is spread over several files. The waveform has the values, and the result file has the first error. When the failed attempt began, which force was held, and which value the assertion read are in none of them. A run database keeps all of this together, so that a person or a program can go from a failure to its cause.

![Left: what a run leaves, as files that tools write today and as events that a recorder takes. Middle: the run database, a folder with a manifest, the files, logs and links. Right: questions that it can answer, such as which force was held when an assertion failed. The programs that write a database are planned.](docs/diagrams/overview.svg)

## Status

| What | On 2026-12-25 |
| --- | --- |
| The [format](docs/spec/FORMAT.md), version 1 | Approved, not frozen. It may still change, each time with the approval of the maintainer |
| [Samples](samples/README.md) and two readers, in Python and C++ | Here. Tested on Linux; macOS is not confirmed |
| M1: a program that makes databases from files that exist today | Next ([plan](docs/notes/m0-proposal.md#what-comes-next)) |
| A recorder that writes events during a run | Later. The logs of the samples come from a trial one |
| Release | None |

The [review of 2026-12-25](docs/notes/review-2026-12-25.md) lists what was found and corrected, and six questions about the format that are still open.

## Try it

Python 3.11 or later:

```sh
python3 tools/read_ksdb.py samples/good/assert-force.ksdb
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
python3 -m unittest tests/test_samples.py
```

They read every sample with both readers, and then compare the two on 3,000 databases with small changes. `KSDB_CHANGES` sets that number.

## What goes in

| What | Written by | Role in the database |
| --- | --- | --- |
| Waveform, FST or VCD | `kirimasim --wave=<file>` | `waveform` |
| Result of the run | `kirimasim --result=<file>` | `result` |
| Coverage | `kirimasim --coverage=<file>` | `coverage` |
| Design | `kirimasim inspect --format=json` | `design` |
| Reports of formal verification and of kirimasim-unr | These tools | `formal` |
| Attempts of assertions, forces, transactions | A recorder, through VPI and UVM | `stream` |
| Links | Programs that find what belongs together | `stream` |

## Contents of the repository

| Path | Content |
| --- | --- |
| [docs/spec/FORMAT.md](docs/spec/FORMAT.md) | The format |
| [docs/USER_MANUAL.md](docs/USER_MANUAL.md) | How to read a database, write a small one, and find what is wrong |
| [docs/FAQ.md](docs/FAQ.md), [docs/GLOSSARY.md](docs/GLOSSARY.md) | Questions with answers, and the words |
| [docs/notes/m0-proposal.md](docs/notes/m0-proposal.md) | What was chosen, tried and not confirmed |
| [docs/diagrams](docs/diagrams/README.md) | The figures |
| [samples/good, samples/bad](samples/README.md) | Databases, each with the lines that a reader must say of it |
| [samples/material](samples/README.md#material) | The outputs of kirimasim that samples are made from |
| `tools/make_samples.py` | Makes the samples |
| `tools/read_ksdb.py`, `tools/reader_cpp/ksdb_dump.cpp` | Two readers, written separately from the same text |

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
