# kirima-db

[日本語](README.ja.md)

kirima-db defines a run database: a folder that holds what one run of [kirimasim](https://github.com/kurochan001/kirimasim) or of a tool around it gave. The waveform, the result and the coverage go in as the tools write them. Attempts of assertions, transactions and forces, which do not fit in those files, go in as logs, with links between them.

Status on 2026-12-25: the format is approved but not frozen, so it may still change. Samples and two readers check it. There is no release, and no tool writes a run database yet.

| Path | Content |
| --- | --- |
| [docs/spec/FORMAT.md](docs/spec/FORMAT.md) | The format |
| [docs/notes/m0-proposal.md](docs/notes/m0-proposal.md) | What was chosen, tried and not confirmed |
| [docs/notes/m1-proposal.md](docs/notes/m1-proposal.md) | Proposal for the program that makes a database from files that exist today. Not approved |
| `samples/good`, `samples/bad` | Databases, each with the lines that a reader must say of it |
| `samples/material` | The outputs of kirimasim that five of the samples are made from |
| `tools/make_samples.py` | Makes the samples |
| `tools/read_ksdb.py`, `tools/reader_cpp/ksdb_dump.cpp` | Two readers, written separately from the same text |

## Try it

Python 3.11 or later:

```sh
python3 tools/read_ksdb.py samples/good/assert-force.ksdb
```

It lists the parts and records of a run in which a `force` makes an assertion fail. The links at the end tie the two failures to that force.

The tests also need a C++20 compiler and zlib:

```sh
python3 -m unittest tests/test_samples.py
```

They read every sample with both readers, and then compare the two on 3,000 databases with small changes. `KSDB_CHANGES` sets that number.

## Licence

Apache-2.0 WITH LLVM-exception ([LICENSE](LICENSE)).
