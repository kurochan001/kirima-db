# M1 proposal: make run databases from files that exist today

[日本語](m1-proposal.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: proposed on 2026-12-26, and approved on the same day by the maintainer, with the recommended answer to each of the eight choices and with the points C1 to C4. The implementation follows in later commits.

No program writes a database of a real run yet. M1 adds one. It takes the files that kirimasim and kirimasim-regress write today, needs Python only, and changes neither of them. A failed test of UVM can then go to an AI as the [guide](../AI_TRIAGE.md) describes, without a recorder in the simulator.

[What was tried](#what-was-tried) · [Eight choices](#eight-choices) · [The format](#what-changes-in-the-format) · [M1a](#m1a-one-run-of-kirimasim) · [M1b](#m1b-a-regression-of-kirimasim-regress) · [M1c](#m1c-formal-verification-and-kirimasim-unr) · [Rules and CI](#rules-for-contributors-and-ci) · [Steps](#steps) · [Not confirmed](#not-confirmed)

## What was tried

On 2026-12-26, on a virtual machine with two cores (Ubuntu 24.04, Python 3.13.18), with kirimasim 0.7.4 (`73b756fc`) and UVM 2020.3.1. A trial program made the databases. It is not in this repository.

### The messages in a printed log

UVM prints its messages, and the result of kirimasim does not count them. Without a recorder, only the printed log tells why a test of UVM failed. To see what such a log is worth, a small test also wrote its messages to a file from within UVM. It ran 21 times, with three precisions and seven formats of time.

| Question | Answer |
| --- | --- |
| Does the log hold what UVM reported? | Yes. All 210 messages agreed in severity, ID, object, file, line and the first line of the text |
| Are the times right? | Not by themselves. UVM may print a bare number, and `$timeformat` sets its unit. Taken as ticks, the times were wrong in 4 of the 21 runs. The last message stands at the end of the run, and the result gives that time. With the unit that fits it, all were right |
| Does it show when a message is missing or false? | Yes. UVM prints how many messages there were of each severity and each ID. A line of the design that only looked like a message, and a message that UVM counted but did not print, both showed |

### Tests with planted bugs

Six tests of [kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) (`30ee8b0`) ran on its design, and on 40 copies of it with one planted bug each. That makes 246 runs.

| What | Value |
| --- | --- |
| The messages found agree with the counts of UVM and of the simulator, and the last one stands at the end of the run | 246 of 246 runs |
| Both readers call the database `complete`, and print the same lines | 246 of 246 |
| Runs that failed | 43, by 17 of the 40 bugs |
| Failed runs whose result shows no error, so that only the log tells of it | 10 of 43 |
| The brief begins with the first failure of the log | 43 of 43 |
| Size of the logs of the failed runs | 50 MB, with 426,840 messages |
| Size of their briefs | 175 kB, 2.4 to 6.5 kB each |

A seventh test needs the constraint solver, which the kirimasim that was built here does not have. It ended at 35 ns with an error of the simulator. Its briefs begin with this error.

### Sizes and times

| What | Value |
| --- | --- |
| A passed run with its coverage | 2.65 MB, nearly all of it coverage. 114 kB as one file |
| The largest failed run, with a log of 9.4 MB and 60,021 messages | Made in 1.3 s with 184 MiB of memory. Its brief took 2.6 s |
| A log of 94 MB with 878,500 messages, made by repeating a smaller one | Read in 7 s, with 1.1 GiB |
| The last time in an FST file of kirimasim | The last change, and not the end of the run, which the result gives. A pause has a block of its own in the file. Python's standard library is enough to read both |

## Eight choices

| No. | Choice | Recommended | The other way |
| --- | --- | --- | --- |
| 1 | The order | M1a, one run of kirimasim. Then M1b, a regression of kirimasim-regress. Then M1c, formal verification and kirimasim-unr, with a proposal of its own | All at once. The files of M1c come from several tools, and the triage of a simulation does not need them |
| 2 | The program | A Python package with one command, `kirima-db`. The Python programs for users in `tools/` move into it | One more script in `tools/`. Less to do now, but each call needs the path of a clone, and a later move changes all documents once more |
| 3 | When it works | After the run, on its files | It starts the run itself, and does once more what kirimasim-regress does |
| 4 | Which waveform and coverage go in | Those that the result names, if they have the digests that it gives. Where it gives none, a file must not be newer than the result, and the program says that it could not compare | Whatever the caller names. With the waveform of another run, an AI would reason from wrong values, and nobody would notice |
| 5 | The messages in the log | A record for each, with its place in the log. `kept` is `all` only when the counts agree | The log goes in as a file only. An AI would have to read 50 MB instead of 175 kB |
| 6 | What a passed run leaves | Also the number of messages, and the last one of each object and ID, such as `SCOREBOARD: expected 4 completed 4 extra 0 missing 0 duplicate 0` | The result and the coverage only, as the format says now. Nothing would show that the checks did anything |
| 7 | The waveform of a failed run | The whole file, up to 1 GiB. A larger one stays out, and the program says so | Only a stretch before the failure. Python has no writer for FST files, so kirimasim would have to cut it |
| 8 | CI | Linux at each push. macOS once a week and by hand: while the repository is private, a minute there [costs about ten times as much](https://docs.github.com/en/billing/reference/actions-minute-multipliers) | Both at each push |

## What changes in the format

M1 writes databases of real runs for the first time, and that needs four points. The format is not frozen, so no number changes.

| ID | Point | Where | For |
| --- | --- | --- | --- |
| C1 | A kind `message.count`: how many messages an object gave with one severity and one ID. Its data are `severity`, `by`, `count` (`uint`), and optionally `id` | [FORMAT](../spec/FORMAT.md), 7 | Choice 6, and Q3 of the [note on triage](ai-triage-2026-12-26.md#questions-for-the-maintainer) |
| C2 | `summary` also holds `message.count`, and the last message of each object and ID | FORMAT, 12 | Choice 6 |
| C3 | `message` gets an optional member `printed`, with `part`, `line` and `lines`: where the log prints it, and how many lines stand there up to the next message. With it, `text` is the first line only | FORMAT, 7 and 10 | Choice 5 |
| C4 | A log of counts with `kept` `all` is enough to show that a failure is gone | [TRIAGE](../spec/TRIAGE.md), 5 | A second run that passed, and kept only a summary, can then confirm a finding |

A message of UVM can take several lines, for example with the table of an item, and nothing marks its end. Lines that follow the first may belong to the message or not. So `text` leaves them out, and `lines` says that they are there. The brief shows up to 20 of them for the first failure.

Links to the lines of the log could stand in for `printed`. For the largest log above they took 517 kB compressed, beside 344 kB for the messages. With `printed`, both together take 551 kB.

## M1a: one run of kirimasim

![Five rows, from a file of a run by a check to a part of the database. The result: its schema. The waveforms and the coverage: the digest in the result. The printed log: the counts of UVM and of the simulator, and the time of the end. The sources: the same digests before and after the run. What could not be compared, or was left out, is said.](../diagrams/from-files.svg)

```text
kirima-db sources rtl tb > sources.json
kirimasim <options and files> --result=result.json --wave=run.fst --wave-digest=sha256 > run.log 2>&1
kirima-db make run.ksdb --result result.json --log run.log --sources sources.json
kirima-db brief run.ksdb
```

| Option of `make` | Meaning |
| --- | --- |
| `--result <file>` | The result of kirimasim. It names the waveforms and the coverage |
| `--log <file>` | What the run printed, standard output and standard error together |
| `--sources <file>` | The digests that `kirima-db sources` took before the run. They go in if the files still have them |
| `--design <file>` | The output of `kirimasim inspect --format=json` |
| `--root <folder>` | Where the names of source files begin. The working directory, if left out |
| `--keep auto\|summary\|failure\|all` | What to keep. `auto` takes `failure` for a run that failed, and else `summary` |
| `--failed` | The caller knows that the run failed |
| `--one-file` | Writes the one-file form |

- `sources` takes files and folders. In a work tree of git it also names the commit, if none of these files differs from it.
- For `auto`, a run failed when its exit code is not 0, its result has a `first_error`, or a message is an error or a fatal. This decides only what is kept. The verdict stays with kirimasim-regress.
- A message of UVM names its component. One of a sequence has the type `sequence`, and names the sequencer and the sequence. A line of `$error` and its like names its scope. An error of the simulator itself has `tool` in `by`.
- When no unit fits the time of the last message, the messages have no time, and the program says so.
- A run that was killed leaves no result. The log alone then makes a database, and its messages have no time.
- `make` starts nothing, changes none of the files that it reads, and never writes over a database.
- It ends with 0. It ends with 1 when something was left out or could not be compared, with 2 when no database was written, and with 3 when it was called in a wrong way.

## M1b: a regression of kirimasim-regress

```text
kirima-db regress out/nightly --out databases --log out/run.log
kirimasim-regress triage out/nightly
kirima-db brief databases/t_smoke/1/attempt-2.ksdb
```

- Each attempt gets a database, named by its test, seed and attempt, as the folders of kirimasim-regress are. A rerun with waveforms is an attempt too.
- `--log` names the log of the simulator in an attempt of a runner script. Without a runner script it is `output.log`.
- kirimasim-regress makes a new folder for each attempt. So a waveform in it belongs to the attempt, also when the result has no digest.
- From `results.jsonl` comes only whether the attempt failed. The class, the reason and the plan stay in kirimasim-regress.
- An attempt that passed is written as one file, and one that failed as a folder.
- `kirimasim-regress triage` puts the failures into groups and names an attempt for each. The database of that attempt is the one to begin with.

Tried with a smoke regression of the template on a design with a planted bug, with an argument for waveforms added to its runner: 20 attempts gave 20 databases. `triage` put the failures into two groups, one for the bug and one for the missing solver.

## M1c: formal verification and kirimasim-unr

`kirimasim-regress.formal/1` holds the checks of any formal tool with their traces, and kirimasim-unr writes a report and replays. Their times are samples, so each trace needs a map to the axis of its waveform. M1c gets its proposal after M1b.

## Rules for contributors, and CI

M1a adds `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md`, in both languages. They follow [those of kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/blob/main/CONTRIBUTING.md), and differ in this:

- The programs need Python's standard library only. pywellen stays optional.
- The two readers are written separately from the text of the format, and neither is a translation of the other. A rule that changes needs both of them, and a sample.
- A change of FORMAT or TRIAGE gets an ID and waits for the maintainer.

One script runs every check before a push, and CI runs the same one: the tests with g++ and clang++, and the checks of the documents.

## Steps

| Step | Content | Accepted when |
| --- | --- | --- |
| 1 | The package, the rules and CI | The commands of today work as `kirima-db <command>`, and the tests pass on Linux and macOS |
| 2 | C1 to C4 | Both readers and a sample follow each of them |
| 3 | `make` and `sources` | The runs above give the values above again. The waveform of another run stays out. The summary of a second run that passed confirms a finding |
| 4 | `regress` | A smoke regression of the template gives a database for each attempt |

## Requests to other repositories

None of these is filed yet.

- kirimasim-regress: give `--wave-digest=sha256` with `--wave`. Save the digest of each file of `design_inputs`, and not only one over all of them.
- kirimasim-uvm-template: the same option, and an argument of its runner that turns waveforms on, for `--wave-rerun`. Without it, a regression of the template has no waveforms.

## Not confirmed

- macOS.
- UVM 2020.3.2, kirima-uvm, and a testbench with a report server of its own. It may print messages in another form. The counts then differ, and `kept` is `some`.
- Messages of several lines in a real testbench. The template prints none; the small test had one.
- 1 GiB as the largest waveform. The [M0 proposal](m0-proposal.md#what-to-measure-before-the-format-is-frozen) lists what to measure for it.
- Whether an AI finds more causes in this way. The databases of M1b make the [comparison](review-2026-12-26.md#how-to-measure-the-triage) possible.

## Not in M1

- Attempts of assertions, forces and transactions. They need a recorder in the simulator, which comes after M1.
- Each comparison of a scoreboard as a record, and the index.
- Files of other simulators.
