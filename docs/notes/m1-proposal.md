# M1 proposal: making run databases from files that exist today

[日本語](m1-proposal.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: proposed on 2026-12-25, not approved. Nothing of it is in the repository. It asks for approval of the choices below, of two additions to [FORMAT](../spec/FORMAT.md), and of the rules for contributors.

## What M1 gives

A Python package that makes a run database from what a run has already left behind, checks it, and reads it. kirimasim and the other tools stay as they are. No event is recorded yet: logs of assertions, forces and transactions come with M2, whose recorder writes them during the run.

M1 is done when, from one regression of kirimasim-regress and one analysis of kirimasim-unr on its coverage:

- each attempt and the analysis become databases, and both readers of this repository call them `complete`;
- the library goes from a failed attempt to its first error, with the time, the scope, the line and the waveform;
- the library goes from a coverage point that was not reached to the verdict of kirimasim-unr on it, and to the files that prove it.

## Commands

| Command | What it does |
| --- | --- |
| `kirima-db create <out>.ksdb --result <file> …` | Makes one database from the files named by `--result`, `--wave`, `--coverage`, `--design`, `--formal`, `--log` and `--attach` |
| `kirima-db from-regression <folder> --out <folder>` | Makes one database for each attempt of a regression |
| `kirima-db from-unr <folder> <out>.ksdb` | Makes one database from the output folder of an analysis |
| `kirima-db check <db>…` | Says what a reader says (FORMAT, section 10) |
| `kirima-db show <db>` | Prints the result, the parts and what is not known. `--json` for programs |
| `kirima-db pack <db>`, `unpack <file>` | Between the folder and the one-file form |

The exit code is 0 when all went well, 1 when a database is not complete, and 2 for a wrong command or input.

## The library

```python
import kirima_db

run = kirima_db.open("fifo-2-1.ksdb")      # raises when the database is refused
run.state                                  # "complete" or "incomplete"
error = run.first_error()                  # message, file, line, scope, time; None without one
run.path("waves")                          # for a viewer

shelf = kirima_db.Shelf("databases/")      # the databases of a folder
for point in run.coverage(reached=False):
    for verdict in shelf.verdicts(point):  # from the analyses of this very coverage file
        verdict.verdict, verdict.evidence  # "UNREACHABLE", paths of the files
```

The library gives the rows of a coverage file or of an analysis as their tools wrote them. It adds which part they come from, and never a judgement of its own.

## Rules

- What a file is follows from its content, not from its name. `$dumpfile("off.fst")` of kirimasim 0.7.3 writes a VCD.
- Files are copied. The digest is taken of the bytes that are written, and compared with the one that the result gives. When the two differ, nothing is made.
- `recorded` is written only for a span that the waveform shows. For a VCD that is from the first `$dumpvars`, without what lies between `$dumpoff` and `$dumpon`. For an FST it is the span in the header, if the file is finished and has no block for a pause.
- A run that was killed leaves no result, an FST that is not finished, or a VCD whose last line is cut. The last line without LF is not read, since `#2` can be the beginning of `#20000`. An FST that is not finished goes in as an attachment, so that nobody takes it for the waveform of the whole run.
- The output must not exist. When something fails, the command removes what it made. When it is killed, the manifest still says `open`.
- `pack` names every part that holds an absolute path. The `args` of a result, the header of a VCD and the rows of kirimasim-regress do.

## Choices

| No. | Choice | Recommended | The other way |
| --- | --- | --- | --- |
| 1 | Names | The package and the command are `kirima-db`, the module is `kirima_db`, as in the sister projects | `ksdb`, which is shorter |
| 2 | What it needs | Python 3.11 or later and its standard library | A library that reads FST. M1 needs only the header of the file |
| 3 | Whether a run passed | Only from kirimasim-regress or from `--verdict`. Without either, everything given is kept | From the exit code. A run whose UVM test reports a `UVM_ERROR` ends with 0 and counts no error in its result, so its waveform would be left out |
| 4 | A waveform for which the result gives no digest | It goes in, marked as not verified (addition 1) | It is refused. kirimasim-regress does not ask for the digest today, so no regression would have a waveform |
| 5 | What `failure` keeps | All files of the attempt, with the whole waveform. A waveform is not cut | Only the part before the failure. That needs a program that writes FST |
| 6 | One database for what | One attempt. The row of kirimasim-regress goes in as an attachment, as it was written | One regression. A closed database could then not take a rerun |
| 7 | An analysis of kirimasim-unr | A database of its own, found by the digest of the coverage file that it names | In the database of the simulation, which is closed by then |
| 8 | Large files that many runs share (`external`) | Not in M1 | In M1, with a store and rules for deleting from it |
| 9 | Where CI runs | Ubuntu with the oldest and the newest Python while the repository is private, which has a limited allowance of minutes; macOS too once it is public. Before a push, `tools/local_ci.py` | macOS from the beginning |
| 10 | Rules for contributors | Those of kirimasim-regress, with the names changed: `CONTRIBUTING.md`, `AGENTS.md`, `CLAUDE.md` and `tools/local_ci.py` | Rules of its own |

## Additions to the format

The format is not frozen, so these two need no new number.

1. A part may have `named_by`, which says that another part names this file: `{"part": "result", "pointer": "/files/waveforms/0", "digest": "agrees"}`. `digest` is `agrees` when that part also gives this digest, and `absent` when it gives none. Without `named_by`, nothing says that the file belongs to the run. A design from `kirimasim inspect` is such a file: it does not say from which sources it was made.
2. Section 12 says for `failure` that the waveform may be whole, and for every value of `keep` that the row of kirimasim-regress may be there.

## What was tried

On 2026-12-25, with a throwaway script, on a virtual machine with two cores (Ubuntu 24.04, Python 3.13.18). kirimasim 0.7.3 with the branch `vpi-antecedent` (`7e4e5b97`), kirimasim-regress `33024fa`, UVM 2020.3.1, and the example files of kirimasim-vscode `a87ab79`.

| Tried | Result |
| --- | --- |
| A failed attempt of kirimasim-regress with its VCD, a VCD with a pause, and an analysis of kirimasim-unr with 58 files | Three databases, `complete` with both readers |
| 1,000 databases of a passed attempt, each with a result and a coverage file (9.7 kB together) | 0.25 s, 9.9 MB |
| Copying a file of 1 GiB with its digest | 1.0 s, and 0.4 to 0.5 s without the digest |
| The coverage points in four outputs of kirimasim-unr, looked up in the coverage file with the same digest by kind, position, name and arm | Each of the 10 points has exactly one row |
| A UVM test with one `UVM_ERROR` | Exit code 0, `reports.error` 0, no `first_error` |
| kirimasim killed after 2 s | No result. The FST has the end time 0 in its header and an unfinished block; the VCD ends within a line |

## Layout and order

`src/kirima_db/` holds the package and `tests/` its tests. The reader in `tools/read_ksdb.py` moves into the package. The reader in C++ stays apart, so that the samples still have two that do not share code.

| Part | Content | Done when |
| --- | --- | --- |
| M1a | The rules for contributors, CI, the package with the reader, `check` and `show` | The samples and the changed databases give the same answers as today |
| M1b | `create`, `from-regression`, `pack`, `unpack` | The databases of a regression are `complete` with both readers. Each rule above has a test with a file that breaks it |
| M1c | `from-unr`, `Shelf` | The three points of "What M1 gives" |

## Not in M1

Reading values out of a waveform, an index, a view in VS Code, a column in the report of kirimasim-regress, and removing names before a database is handed over. That kirimasim-regress asks for the digest of its waveforms (`--wave-digest=sha256`) would be a proposal in that repository.

## Not confirmed

- FST files of other simulators. The header and the blocks were read only in files of kirimasim and Icarus Verilog.
- The time and the size with waveforms of Ibex, CVA6 and UVM. The measurements that the [M0 proposal](m0-proposal.md) lists come before the format is frozen.
- Windows. The sister projects run on Linux and macOS.
- Until the format is frozen, a database may have to be made again. The files that it was made from should be kept.
