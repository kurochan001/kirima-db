# Samples

[日本語](README.ja.md) · [README](../README.md) · [User manual](../docs/USER_MANUAL.md) · [Format](../docs/spec/FORMAT.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Small run databases, each made to show one thing. Beside `<name>.ksdb` lies `<name>.expected`: for a good sample all lines that a reader must print, and for a bad one the lines that begin with `open`, `error` and `note`. `tools/make_samples.py` makes them all and writes the expected lines from its own values, not from a reader. The tests make them again and compare.

[Good](#good) · [Bad](#bad) · [Triage](#triage) · [Material](#material)

## Good

A reader opens all of these. Read one with `kirima-db read samples/good/<name>.ksdb`.

| Sample | Shows | Answer |
| --- | --- | --- |
| `assert-force` | A run of kirimasim 0.7.3 in which a force makes an assertion fail twice: a waveform, the result, the design, the coverage, three logs of events and four links | `complete` |
| `sampled` | A signal that changes at each clock edge. The value before the edge explains every result, and the one after it never does. Some attempts are told one clock late | `complete` |
| `antecedent` | An attempt in which the antecedent of an implication matched twice | `complete` |
| `force-bits` | Forces of some bits of a signal, and of a concatenation | `complete` |
| `deposit` | A `deposit`, which gives a signal a value and does not hold it: its record has no `to`. The values are made up | `complete` |
| `paused` | A waveform with `$dumpoff` at 40 and `$dumpon` at 70, and the two spans that `recorded` gives for it. The values are made up | `complete` |
| `uvm` | Six transactions that UVM 2020.3.1 recorded, with a parent, in a log with gzip | `complete` |
| `scoreboard` | A run of kirimasim 0.7.3 in which a scoreboard of UVM finds two wrong sums. The result has no error, and the log of messages has both. Digests of the sources, a printed log with links to its lines, and two reports of triage beside it | `complete` |
| `scoreboard-fixed` | The same test with the design corrected. No message is an error, and the scoreboard says that it compared as many sums as before. The second report on `scoreboard` names this run | `complete` |
| `printed` | A run of kirimasim 0.7.4 whose messages were found in the printed log, each with its place there. The error of the scoreboard has the table of the item after its first line | `complete` |
| `printed-fixed` | The same test with the design corrected, kept as a `summary`: how many messages there were, and the last one of each object and ID. The printed log lies elsewhere | `complete` |
| `summary` | `keep` is `summary`: the result, and a design that lies in a shared store | `complete` |
| `one-file` | `assert-force` as one ZIP file | `complete` |
| `one-file-folders` | `summary` as one ZIP file that also has an entry for a folder, as `zip -r` makes them | `complete` |
| `axes` | Every kind of axis, a map between two of them, and names that need care. The values are made up | `complete` |
| `newer` | What a later program may write: features, a role, kinds, a line, a field and links that a reader of today does not know. Eleven notes | `complete` |
| `slips` | What a writer can get wrong and a reader still reads: a result, a severity and a certainty that the format does not list, a message without a severity, a parent, two pointers, a line and a printed line that lead to nothing, a reference of two forms, and a waveform without a span. Nine notes | `complete` |
| `opened` | The writer has just begun. One log has only its header, and the other nothing yet | `incomplete` |
| `interrupted` | The writer was stopped within a line | `incomplete` |

## Bad

All but the two with the code `archive` are one small database with one fault in it: a result, and a log `attempts` with two records in lines 3 and 4. The number after the colon is the line of the log.

| Sample | Fault | Answer | Code |
| --- | --- | --- | --- |
| `archive-outside` | A ZIP file with an entry `../outside.txt` | `refused` | `archive` |
| `archive-bzip2` | A ZIP file whose entries are compressed with bzip2 | `refused` | `archive` |
| `manifest-missing` | No `manifest.json` | `refused` | `manifest-missing` |
| `manifest-cut` | The last bracket of the manifest is gone | `refused` | `manifest-json` |
| `manifest-twice` | `state` stands twice, with two values | `refused` | `manifest-json` |
| `schema-newer` | The schema is `kirima-db.run/2` | `refused` | `schema` |
| `feature-required` | A feature that no reader knows is required | `refused` | `feature` |
| `field-missing` | The manifest has no `keep` | `refused` | `manifest-field` |
| `field-wrong` | `bytes` is a string | `refused` | `manifest-field` |
| `axis-unknown` | The stream names an axis that is not there | `refused` | `manifest-field` |
| `part-without-stream` | The log is in `parts`, and no stream names it | `refused` | `manifest-field` |
| `source-twice` | `sources` has one file twice, with two digests | `refused` | `manifest-field` |
| `span-on-another-axis` | `recorded` gives the log a span on another axis than its own | `refused` | `manifest-field` |
| `map-without-point` | A map from samples to ticks does not say which value it means | `refused` | `manifest-field` |
| `path-outside` | The path of a part is `../result.json` | `refused` | `path` |
| `path-absolute` | The path of a part is `/tmp/result.json` | `refused` | `path` |
| `path-case` | Two paths differ only in upper and lower case | `refused` | `duplicate-id` |
| `part-twice` | Two parts have one id | `refused` | `duplicate-id` |
| `part-missing` | The file of a part is not there | `incomplete` | `part-missing result` |
| `part-longer` | The file has one byte more | `incomplete` | `part-size result` |
| `part-changed` | The file has the same size and other bytes | `incomplete` | `part-digest result` |
| `log-not-gzip` | The name of the log ends in `.gz`, and it is plain text | `incomplete` | `log-gzip attempts` |
| `log-not-json` | A quotation mark is missing | `incomplete` | `log-line attempts:4` |
| `log-nan` | A time is `NaN` | `incomplete` | `log-line attempts:4` |
| `log-too-deep` | A line nests 65 levels deep | `incomplete` | `log-line attempts:4` |
| `log-other-stream` | The header names another stream | `incomplete` | `log-header attempts:1` |
| `log-object-unknown` | A record names an object that was not defined | `incomplete` | `log-object attempts:4` |
| `log-gap` | `n` goes from 0 to 2 | `incomplete` | `log-number attempts:4` |
| `log-time-number` | A time in ticks is a number, not a string | `incomplete` | `log-time attempts:4` |
| `log-time-65-bits` | A time is 2^64 | `incomplete` | `log-time attempts:4` |
| `log-time-backwards` | `to` lies before `at` | `incomplete` | `log-time attempts:4` |
| `log-told-early` | `told` lies before `to` | `incomplete` | `log-time attempts:4` |
| `log-order-54-bits` | `order` is 2^53 | `incomplete` | `log-time attempts:4` |
| `log-field-missing` | A record lacks a field that the header declares | `incomplete` | `log-field attempts:4` |
| `log-no-end` | The last line is missing | `incomplete` | `log-end attempts:5` |
| `log-cut` | The last line has no LF | `incomplete` | `log-end attempts:5` |
| `log-end-count` | The last line counts 3 records, and there are 2 | `incomplete` | `log-end attempts:5` |
| `log-records-differ` | The manifest counts 3 records, and there are 2 | `incomplete` | `log-end attempts:5` |
| `log-after-end` | A line stands after the last one | `incomplete` | `log-end attempts:6` |

## Triage

`triage/` holds [reports](../docs/spec/TRIAGE.md) on the sample `scoreboard`. All but the first have one fault. Beside `<name>.json` lies `<name>.expected`: the lines that this command prints without pywellen.

```sh
kirima-db check samples/good/scoreboard.ksdb samples/triage/<name>.json --sources samples/material
```

| Report | Fault | Answer | Code |
| --- | --- | --- | --- |
| `holds` | None. It is the first report of the sample | `ok` | |
| `Capital` | Its name begins with a capital letter | `wrong` | `report-name` |
| `not-json` | A bracket is missing | `wrong` | `report-json` |
| `schema-other` | The schema is `kirima-db.triage/2` | `wrong` | `report-schema /schema` |
| `database-other` | It is about another database | `wrong` | `report-other /of` |
| `person-with-name` | A person wrote it, and is named | `wrong` | `report-field /by/name` |
| `cause-other` | The cause is `rtl`, which is none of the five | `wrong` | `report-field /findings/0/cause` |
| `evidence-empty` | The finding rests on nothing | `wrong` | `report-field /findings/0/evidence` |
| `against-left-out` | It does not say whether anything speaks against it | `wrong` | `report-field /findings/0/against` |
| `first-wrong-too-late` | The place where the run first goes wrong lies after the failure | `wrong` | `report-field /findings/0/first_wrong` |
| `unknown-without-open` | The cause is unknown, and nothing says what is missing | `wrong` | `report-field /findings/0/open` |
| `ref-in-words` | A record is named without the form of a reference | `wrong` | `ref-unknown /findings/0/evidence/0` |
| `record-made-up` | It names a record that is not there | `wrong` | `ref-missing /findings/0/evidence/0` |
| `quote-left-out` | A piece of evidence has no quote | `wrong` | `quote-missing /findings/0/evidence/0` |
| `quote-made-up` | The quote is not what the record holds | `wrong` | `quote-wrong /findings/0/evidence/0` |
| `line-next` | The line of the source is the one above | `wrong` | `quote-wrong /findings/0/evidence/3` |
| `confirmed-by-word` | An AI confirms a finding without a run that shows it | `wrong` | `answer-unproven /answers/0` |
| `confirmed-by-itself` | The run that it names is the one that failed | `wrong` | `answer-unproven /answers/0` |
| `confirmed-in-name` | It names a record, and beside it a run that is `null` | `wrong` | `answer-unproven /answers/0` |
| `finding-made-up` | It answers a finding that is not there | `wrong` | `ref-missing /answers/0/finding` |

## Material

`material/` holds what kirimasim 0.7.3 wrote, from sources that were written for this repository. The `.jsonl` files there are in the form of a trial recorder, and not in that of the format. The files that begin with `adder` come from commit `da17b645`, with UVM 2020.3.1. Those that begin with `printed` come from kirimasim 0.7.4 (`73b756fc`), with the same UVM. From these, [`kirima-db make`](../docs/USER_MANUAL.md#make-a-database-of-a-run) makes databases of which a reader says the same as of the two samples.

| Files | From | Used by |
| --- | --- | --- |
| `demo.sv`, `demo.fst`, `demo.jsonl`, `demo.coverage.json`, `result.json`, `design.json` | An arbiter with an assertion, and a force on its output | `assert-force`, `one-file`, `summary`, `one-file-folders`, `slips` |
| `sampled.sv`, `sampled.vcd`, `sampled.jsonl` | A signal that toggles, one assertion on its present and one on its future value | `sampled` |
| `antecedent.sv`, `antecedent.vcd`, `antecedent.jsonl` | A request that is made twice and answered once | `antecedent` |
| `force_bits.sv`, `force_bits.vcd`, `force_bits.jsonl` | Forces of parts of a counter | `force-bits`, `slips` |
| `uvm.jsonl` | A sequence with five items, recorded through UVM 2020.3.1 | `uvm` |
| `adder.sv`, `adder_fixed.sv`, `adder_tb.sv` | An adder that loses the carry, the same corrected, and a UVM test that writes its messages and items to a file | `scoreboard`, `scoreboard-fixed` |
| `adder.jsonl`, `adder.result.json`, `adder.stdout.txt`, `adder.vcd` | The run of the test with the first adder | `scoreboard` |
| `adder_fixed.jsonl`, `adder_fixed.result.json` | The run with the second one | `scoreboard-fixed` |
| `printed_tb.sv` | Another test of these two adders, whose error takes several lines in the printed log. It writes its messages to a file too | `printed`, `printed-fixed` |
| `printed.jsonl`, `printed.result.json`, `printed.stdout.txt`, `printed.fst` | Its run with the first adder | `printed` |
| `printed_fixed.jsonl`, `printed_fixed.result.json`, `printed_fixed.stdout.txt` | Its run with the second one | `printed-fixed` |
| `random_tb.sv`, `random_plan.toml` | Random sums for the first adder, without UVM, and a plan of kirimasim-regress that runs them with three seeds | None. They are for [`kirima-db regress`](../docs/USER_MANUAL.md#make-the-databases-of-a-regression) |
| `regression/` | That regression, by kirimasim-regress at `33024fa` with kirimasim 0.7.4, in the folder `/tmp/adder`. Its `summary.md` and `junit.xml` are left out | None, as above |

### UVM in the sample logs

A compiler warning quotes [line 375 of `uvm_config_db_implementation.svh`](https://github.com/accellera-official/uvm-core/blob/2020.3.1/src/base/uvm_config_db_implementation.svh#L375) from Accellera UVM 2020.3.1. It appears on line 5 of [the failing run](material/printed.stdout.txt#L5), [the corrected run](material/printed_fixed.stdout.txt#L5) and [the log in the database](good/printed.ksdb/attachments/log.txt#L5).

The quoted line is covered by the [Apache License 2.0](https://github.com/accellera-official/uvm-core/blob/2020.3.1/LICENSE.txt). The [source file](https://github.com/accellera-official/uvm-core/blob/2020.3.1/src/base/uvm_config_db_implementation.svh#L2-L4) carries these notices.

> Copyright 2021-2022 Marvell International Ltd.\
> Copyright 2022-2024 NVIDIA Corporation\
> All Rights Reserved Worldwide

The [UVM NOTICE](https://github.com/accellera-official/uvm-core/blob/2020.3.1/NOTICE.txt) credits both companies for portions of the UVM Reference Library.

- Copyright 2019-2024 Marvell International Ltd. All rights reserved.
- Copyright 2012-2024 NVIDIA Corporation. All rights reserved.
