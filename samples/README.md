# Samples

[日本語](README.ja.md) · [README](../README.md) · [User manual](../docs/USER_MANUAL.md) · [Format](../docs/spec/FORMAT.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Small run databases, each made to show one thing. Beside `<name>.ksdb` lies `<name>.expected`: for a good sample all lines that a reader must print, and for a bad one the lines that begin with `open`, `error` and `note`. `tools/make_samples.py` makes them all and writes the expected lines from its own values, not from a reader. The tests make them again and compare.

[Good](#good) · [Bad](#bad) · [Material](#material)

## Good

A reader opens all of these. Read one with `python3 tools/read_ksdb.py samples/good/<name>.ksdb`.

| Sample | Shows | Answer |
| --- | --- | --- |
| `assert-force` | A run of kirimasim 0.7.3 in which a force makes an assertion fail twice: a waveform, the result, the design, the coverage, three logs of events and four links | `complete` |
| `sampled` | A signal that changes at each clock edge. The value before the edge explains every result, and the one after it never does. Some attempts are told one clock late | `complete` |
| `antecedent` | An attempt in which the antecedent of an implication matched twice | `complete` |
| `force-bits` | Forces of some bits of a signal, and of a concatenation | `complete` |
| `deposit` | A `deposit`, which gives a signal a value and does not hold it: its record has no `to`. The values are made up | `complete` |
| `paused` | A waveform with `$dumpoff` at 40 and `$dumpon` at 70, and the two spans that `recorded` gives for it. The values are made up | `complete` |
| `uvm` | Six transactions that UVM 2020.3.1 recorded, with a parent, in a log with gzip | `complete` |
| `summary` | `keep` is `summary`: the result, and a design that lies in a shared store | `complete` |
| `one-file` | `assert-force` as one ZIP file | `complete` |
| `one-file-folders` | `summary` as one ZIP file that also has an entry for a folder, as `zip -r` makes them | `complete` |
| `axes` | Every kind of axis, a map between two of them, and names that need care. The values are made up | `complete` |
| `newer` | What a later program may write: features, a role, kinds, a line, a field and links that a reader of today does not know. Eleven notes | `complete` |
| `slips` | What a writer can get wrong and a reader still reads: a result and a certainty that the format does not list, a parent and two pointers that lead to nothing, and a waveform without a span. Six notes | `complete` |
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

## Material

`material/` holds what kirimasim 0.7.3 wrote, from sources that were written for this repository. The `.jsonl` files there are in the form of a trial recorder, and not in that of the format.

| Files | From | Used by |
| --- | --- | --- |
| `demo.sv`, `demo.fst`, `demo.jsonl`, `demo.coverage.json`, `result.json`, `design.json` | An arbiter with an assertion, and a force on its output | `assert-force`, `one-file`, `summary`, `one-file-folders`, `slips` |
| `sampled.sv`, `sampled.vcd`, `sampled.jsonl` | A signal that toggles, one assertion on its present and one on its future value | `sampled` |
| `antecedent.sv`, `antecedent.vcd`, `antecedent.jsonl` | A request that is made twice and answered once | `antecedent` |
| `force_bits.sv`, `force_bits.vcd`, `force_bits.jsonl` | Forces of parts of a counter | `force-bits`, `slips` |
| `uvm.jsonl` | A sequence with five items, recorded through UVM 2020.3.1 | `uvm` |
