# Glossary

[日本語](GLOSSARY.ja.md) · [README](../README.md) · [User manual](USER_MANUAL.md) · [Format](spec/FORMAT.md) · [Samples](../samples/README.md) · [FAQ](FAQ.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

The words of kirima-db, in short. The exact rules are in the [format](spec/FORMAT.md); where an entry here differs from it, the format holds. The examples come from the [samples](../samples/README.md).

[The database](#the-database) · [Times and values](#times-and-values) · [Logs and records](#logs-and-records) · [Events](#events) · [Links](#links) · [Reading](#reading) · [Triage](#triage) · [Tools and formats around it](#tools-and-formats-around-it) · [Words of the project](#words-of-the-project)

## The database

| Term | Meaning |
| --- | --- |
| Run | One execution of a simulator or of a verification tool, from its start to its end |
| Run database | A folder whose name ends in `.ksdb`, with what one run gave: the files of the tools, logs of events, and links |
| Manifest | The file `manifest.json`. It lists what the database holds, and is written last. Its digest identifies a closed database |
| Schema | The name of the format and its number, `kirima-db.run/1`. Another number is another format |
| Part | One file of the database, as the manifest lists it, with an id, a role, a path, a size and a digest |
| Role | What a part is for: `stream`, `waveform`, `design`, `result`, `coverage`, `formal`, `log` or `attachment` |
| External part | A part without a path. The file lies in a store that several databases share, and is found by its digest |
| Digest | The SHA-256 of the bytes of a file, as 64 hexadecimal digits. It shows that a file is the one that is meant, and not who made it |
| `open`, `closed` | The two states of a database. It is `open` while its writer works, and `closed` after the last step. A closed one does not change |
| `keep` | What the writer was asked to keep of the run: `summary`, `failure` or `all` |
| Recorded span | An entry of `recorded`: from when to when, both ends included, and for which scopes, a waveform was recorded |
| One-file form | The folder packed as one ZIP file with the same name ending, for handing it over |
| Index | `index.sqlite`, made from the rest for fast search. It can be deleted and made again |
| Extension | What is worked out later, beside a closed database, in the folder `extensions`. Only `extensions/triage/` is defined yet |
| `sources` | The digests of the source files that ran, and optionally the name of their state in version control, the revision. `kirima-db sources` takes them before the run |
| `kirima-db make` | The command that makes a database from the files that one run of kirimasim left |
| `kirima-db regress` | The command that does this for each attempt of a regression |
| Feature | A name in the manifest for a change that old readers have to know of. There is none yet |

## Times and values

| Term | Meaning |
| --- | --- |
| Axis | A line of time, or of another quantity, on which records and waveforms lie. A database may have several |
| Tick | One step of the precision of a simulation. A time in ticks is a string of digits, as `"285"` |
| Precision | The length of a tick: 1, 10 or 100 of `s`, `ms`, `us`, `ns`, `ps` or `fs` |
| Sample | On an axis of formal verification, the number of a clock event, from 0 |
| Superdense time | The time of FMI 3: a pair of seconds and the number of an event at that instant |
| binary64 | The floating-point number with 64 bits of IEEE 754, `double` in C and `real` in SystemVerilog. It holds whole numbers exactly up to 2^53 |
| Map | A rule that places the times of one axis on another: `scale × t + offset` |
| Point | Which of the two values at one time is meant, `sampled` or `end` |
| `sampled` | The value before anything changes at that time. A concurrent assertion reads this one |
| `end` | The value when all changes at that time are over. A waveform of kirimasim holds this one by default |
| Time slot | All that a simulation does at one time, before the time goes on (IEEE 1800-2023, clause 4) |
| Region | A part of a time slot with its own place in the order, such as Preponed, Active, NBA, Observed and Re-NBA |

## Logs and records

| Term | Meaning |
| --- | --- |
| Log, stream | A file with events of one kind, one line for each. The manifest calls its entry a stream |
| JSON Lines | A text in which each line is one JSON value, and ends in LF |
| Kind | What the records of a log are, such as `assert.attempt` or `force` |
| Header | The first line of a log. It names the stream and declares the fields of the data |
| Field | A named value in the data of a record, with a type such as `text`, `uint` or `bits` |
| Object | What an event belongs to: an assertion, a signal, a component. A line `def` gives it a number for this log |
| Path of names | The place of an object in the design, as a list from the top: `["tb","dut","gnt"]` |
| Record | One event: one line with `n` |
| `attempts#0` | The name of a record in its database: the id of the stream, and `n` |
| `at`, `to` | The beginning and the end of an event. `to` is `null` when it had not ended when recording ended |
| `told` | When the recorder was told, if that was later than the end |
| `order` | A number that grows as things take place in the run. It tells what came first at one time |
| `kept` | Whether a log has every event of its kind (`all`), or some may be missing (`some`) |
| Recorder | The program that listens to a run and writes the logs. A trial one made the samples; it is not in this repository |

## Events

| Term | Meaning |
| --- | --- |
| Attempt | One evaluation of an assertion. It begins at a clock event and may last over several |
| Implication | A property such as `req \|-> gnt`: when the left side matches, the right side must hold |
| Antecedent, consequent | The left and the right side of an implication |
| Vacuous | The antecedent did not match, so that nothing was checked. It counts apart from `pass` |
| `disabled` | The attempt was ended by `disable iff` |
| `killed` | The attempt was ended from outside, for example by `$assertkill` |
| `pending` | The attempt had not ended when the run ended |
| Force, release | A force puts a value on a signal and holds it against the design, until the release |
| Deposit | A value put on a signal without holding it. The design may change it at once. Its record has no `to` |
| Transaction | A piece of work that a testbench follows as one thing, such as a bus transfer, with a beginning, an end and attributes |
| Message | Something that the run reported with a severity, such as an `$error` or a report of UVM. The kind `message` |
| Severity | `info`, `warning`, `error` or `fatal` |
| `assert.count` | A record that counts how often an assertion had one result, in place of a record for each attempt |
| `message.count` | A record that counts the messages of one object with one severity and one ID |
| `printed` | Where a log prints a message: the part, the line, and how many lines stand there up to the next message |

## Links

| Term | Meaning |
| --- | --- |
| Link | A record that ties two things: records, parts, signals, places in the source, or other runs |
| Relation | What the link says: `active_during`, `reads`, `drives`, `same_as`, `made_from`, `replay_of`, `covers` or `may_explain` |
| Certainty | How sure the link is: `observed`, `derived` or `candidate` |
| `observed` | A tool reported it |
| `derived` | A program worked it out from the records by a fixed rule |
| `candidate` | It may be wrong. A reader must not show it as a cause. A link whose certainty the reader does not know counts as one |
| Pointer | A place in a JSON file, such as `/first_error` (RFC 6901) |

## Reading

| Term | Meaning |
| --- | --- |
| Reader, writer | A program that reads, or writes, run databases |
| `complete` | The answer for a closed database of which everything could be read |
| `incomplete` | The answer for one that is still open, or has a part or a log that could not be read |
| `refused` | The answer for one that cannot be opened |
| Code | The short name of what is wrong, such as `log-end`. [Section 10](spec/FORMAT.md#10-what-a-reader-says) lists them |
| Error | A code for a part or a log that could not be read. The rest is still read |
| Note | A code for something that does not stop the reading, such as `file-unlisted` |
| Cut line | A last line without LF, left by a writer that was stopped. In an open database it is left out |

## Triage

The rules are in [TRIAGE](spec/TRIAGE.md).

| Term | Meaning |
| --- | --- |
| Triage | To find out what made a run fail, and who has to act on it |
| Brief | What `kirima-db brief` prints: where to begin, and what the database does not say |
| Second run | A run in which one thing was changed, to confirm or refute a finding. `kirima-db compare` puts it beside the first |
| Report of triage | A file in `extensions/triage/`, by an AI, a program or a person, with findings or answers |
| Finding | What someone takes for the cause of a failure, with its evidence. A candidate, until an answer confirms it |
| Cause | Where the fault lies: `design`, `testbench`, `setup`, `tool` or `unknown` |
| Evidence | A place that a finding rests on, as a reference, with a quote |
| Quote | What stands in that place. A program compares it with the database |
| First wrong place | Where a run first goes wrong, often long before a check notices it: `first_wrong` in a finding |
| Answer | `confirmed` or `refuted`, to a finding of another report |
| State of a finding | What its answers make of it: `candidate`, `unverified`, `confirmed`, `refuted` or `disputed` |

## Tools and formats around it

| Term | Meaning |
| --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | The SystemVerilog simulator of the series |
| `kirimasim.result/1` | The JSON file that kirimasim writes with `--result`: how a run ended, with the first error |
| Design | The JSON file of `kirimasim inspect`, with instances, ports and parameters |
| FST, VCD | Two formats of waveform files. VCD is the text format of IEEE 1800, and FST a compressed binary one |
| `$dumpoff` | A system task that pauses a VCD. It writes x for each variable, which looks like an x of the design |
| VPI | The C interface of IEEE 1800 through which a program looks into a running simulation and is called back |
| UVM | The verification library of IEEE 1800.2. It has an interface through which transactions can be recorded |
| Formal verification | Proving a property for all inputs, or finding a trace that breaks it, in place of running one stimulus |
| InFormal | The formal tool of which kirimasim-formal is a fork |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | Looks into coverage points that were not reached, and replays traces in kirimasim |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | Runs a verification plan and judges the runs |
| Attempt of a regression | One run of a test with one seed by kirimasim-regress. A rerun to get the waveform is another one |
| SPICE, FMI | The simulation of analogue circuits, and the interface for simulating models of several tools together |
| zlib, gzip | A library, and the file format that it reads and writes here |

## Words of the project

| Term | Meaning |
| --- | --- |
| Sample | Here also a small database in `samples/`, with the lines that a reader must print for it |
| Material | `samples/material`: outputs of kirimasim from which some samples are made |
| Freeze | The point after which a change that breaks old readers needs a new number. It has not come yet |
| M0, M1 | The steps of the project. M0 is the format, and M1 makes databases from files that exist today: M1a from one run, M1b from a regression, M1c from formal verification |
| Maintainer | The person who decides on this repository |
