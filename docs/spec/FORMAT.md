# FORMAT: the run database, version 1

[日本語](FORMAT.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: approved on 2026-12-25, not frozen. Six more points were approved on the same day ([review](../notes/review-2026-12-25.md#six-questions-and-their-answers)). On 2026-12-26 six points for triage by an AI were approved ([note](../notes/ai-triage-2026-12-26.md#what-was-added-to-the-format)), then the points B1 to B5 ([review](../notes/review-2026-12-26.md#what-changed-in-the-texts)), then C1 to C3 for M1 ([proposal](../notes/m1-proposal.md#what-changes-in-the-format)), and then C5 ([note](../notes/m1a-2026-12-26.md#still-open)). All of them are part of this text. The schema name is `kirima-db.run/1`. Until it is frozen, it may change without a new number, and each change needs the approval of the maintainer. The choices, what is not confirmed and what to measure before it is frozen are in the [M0 proposal](../notes/m0-proposal.md).

[1 What it is](#1-what-it-is) · [2 Files and JSON](#2-files-and-json) · [3 The folder](#3-the-folder) · [4 The manifest](#4-the-manifest) · [5 Axes and times](#5-axes-and-times) · [6 Logs](#6-logs) · [7 Kinds](#7-the-kinds-of-this-version) · [8 Links](#8-links) · [9 Compatibility](#9-compatibility) · [10 What a reader says](#10-what-a-reader-says) · [11 What must not be in it](#11-what-must-not-be-in-it) · [12 What is kept](#12-what-is-kept) · [13 Not in this version](#13-not-in-this-version) · [User manual](../USER_MANUAL.md) · [Glossary](../GLOSSARY.md)

"Must" is a rule that a program can check. The two readers in this repository check every rule that has a code in section 10, and [`samples/`](../../samples/README.md) has an example of each code.

## 1. What it is

A run database holds what one run of a simulator or of a verification tool gave: the files that the tools already write, as they are, and what does not fit in those files. The second is events (attempts of assertions, transactions, forces) and links between events, signals, source lines and results.

- Values of signals have one source, the waveform file. The database does not hold them a second time.
- A file of another tool keeps its own meaning. The database holds the file and its digest, and does not define its fields again.
- What was not recorded, or cannot be read, is said. It never looks like something that is empty.
- A closed database does not change. What is worked out later stands beside it (section 3).

## 2. Files and JSON

- A database is a folder whose name ends in `.ksdb`.
- Every JSON text is UTF-8 without a byte order mark, by RFC 8259. A member name must not occur twice in an object, a string must not hold a lone surrogate, and `NaN` and `Infinity` are not numbers. A number must fit in the range of binary64. Objects and arrays must not nest deeper than 64.
- An integer is written without a fraction and an exponent, and lies within ±(2^53 − 1). A count or a time that may be larger is a string of decimal digits without leading zeros, below 2^64. `kirimasim.result/1` writes its times in the same way.
- An identifier matches `[a-z][a-z0-9_-]*`. Ids, roles, features and types of objects are identifiers. The name of a kind is one or more words `[a-z][a-z0-9_]*` with dots between them.
- A digest is SHA-256 of the stored bytes, in 64 lower-case hexadecimal digits.
- A reader ignores a member that it does not know. A member with the value `null` is there, and was not left out.

## 3. The folder

```text
<name>.ksdb/
  manifest.json
  waves/
  design/
  events/
  links/
  attachments/
  index.sqlite
  extensions/
```

| Path | What lies there |
| --- | --- |
| `manifest.json` | What the database holds (section 4) |
| `waves/` | Waveform files |
| `design/` | The design, from `kirimasim inspect` |
| `events/` | Logs of events (section 6) |
| `links/` | Logs of links (section 8) |
| `attachments/` | Results, coverage, proofs, logs of tools |
| `index.sqlite` | An index, made from the rest |
| `extensions/` | What is worked out later. `extensions/triage/` holds [reports of triage](TRIAGE.md) |

- The manifest names each file as a part. The folders `waves` to `attachments` are a custom, not a rule.
- `index.sqlite` and `extensions` are reserved, and the manifest does not name them. The path of a part begins with neither of them, nor with `manifest.json`, in upper or lower case. An index can be deleted and made again, and records the digest of the manifest that it was made from. Of `extensions`, only `triage/` is defined yet, in [TRIAGE](TRIAGE.md). A reader must not run a program that it finds in `extensions`.
- The digest of `manifest.json` identifies a closed database.
- The path of a part is relative and uses `/`. Each component matches `[A-Za-z0-9_-][A-Za-z0-9._-]*`, a path has at most 240 characters, and two paths must not differ only in case. A part must be a regular file, not behind a symbolic link.
- To hand a database over, the folder may be packed as one file with the same name ending: a ZIP archive with `manifest.json` first, no encryption, and only names that follow the rule for paths. Its files are stored as they are or compressed with deflate, and in no other way. An entry for a folder, with a name that ends in `/`, is passed over. The [user manual](../USER_MANUAL.md#hand-over-one-file) has a command that makes such a file. A program tells the two forms apart by whether the path is a folder.

## 4. The manifest

| Member | Content |
| --- | --- |
| `schema` | `kirima-db.run/1` |
| `state` | `open` while the writer runs, `closed` at the end |
| `keep` | What the writer was asked to keep: `summary`, `failure` or `all` (section 12) |
| `writer` | `name` and `version` of the program that wrote the database |
| `features` | `required`, `append` and `optional`, each a list of features (section 9) |
| `axes` | The time axes (section 5) |
| `maps` | Optional. How one axis lies on another (section 5) |
| `parts` | The files |
| `streams` | The logs among the parts |
| `recorded` | Optional. What span of time, and which scopes, a part covers |
| `sources` | Optional. Which text of the sources ran |

![The members of a manifest and what they name. A part gives the path, the size and the digest of one file. A stream names the part that is its log, and its axis. A waveform names its axis. An entry of recorded names a part and an axis.](../diagrams/manifest-map.svg)

The writer writes the manifest with `open` before it writes anything else. At the end it writes the new manifest to another file, and renames that over the first.

![The life of a database in five steps: the manifest is written with the state open, lines are added to the logs, each log gets its last line and may be compressed, the new manifest with sizes and digests goes to another file, and that file is renamed over the first. Until the rename, a reader says incomplete and reads the logs up to their last whole line.](../diagrams/writer-steps.svg)

A part has these members:

| Member | Content | When |
| --- | --- | --- |
| `id` | An identifier, one for each part | Always |
| `role` | `stream`, `waveform`, `design`, `result`, `coverage`, `formal`, `log` or `attachment` | Always |
| `path` | Where the file lies in the folder | Unless the part is external |
| `external` | `true` for a file that lies in a store that several databases share, and is found by its digest | Optional |
| `bytes`, `sha256` | The size and the digest of the file | In a closed database, and always for an external part |
| `axis` | The time axis of a waveform | Optional |

The design of CVA6 is 3.3 MB, and a thousand runs need it once: that is what `external` is for.

A stream has these:

| Member | Content | When |
| --- | --- | --- |
| `id` | An identifier, one for each stream | Always |
| `kind`, `version` | What its records are (section 7), and the version of that kind, from 1 | Always |
| `axis` | The time axis of its records | Unless they have no time |
| `part` | The part that is the log. It has the role `stream`, is not external, and belongs to this stream alone | Always |
| `kept` | `all` when the log holds every event of its kind that took place, `some` when the writer left some out or cannot tell whether it has them all | Always |
| `records` | The number of records | In a closed database |

Each part with the role `stream` must have an entry in `streams`. A log that no entry names would be passed over without a word.

A kind that no stream has was not recorded, and nothing is known of its events. That none took place is said by a stream with `kept` `all` and no record, once the database is closed. While it is open, more may come. A reader must not take the one for the other.

An entry of `recorded` has `part`, `axis`, `from`, `to`, and optionally `scopes`, a list of paths of names. A part has one axis: `axis` is that of the waveform, if it names one, or that of the log, and all entries for one part have the same. `from` and `to` both belong to the span: at each time from the one to the other, the part gives the values at the end of that time. A waveform with a pause has one entry for each stretch.

![The signal q in the design and in the waveform of samples/good/paused.ksdb. $dumpoff runs at 40 and $dumpon at 70, and in between the waveform holds x. The spans go from 0 to 39 and from 70 to 100. At 40, sampled is still known and end is not. At 70, end is known and sampled is not.](../diagrams/spans.svg)

`$dumpoff` writes x for the variables of a VCD at the end of its time. When it runs at 40, the value at the end of 40 is lost, and the span ends at 39. `$dumpon` writes the values at the end of its time, so when it runs at 70, the next span begins at 70. Without `recorded`, the x of the design cannot be told from that of a pause. A reader shows the spans. For a waveform without one, it must say that the span is unknown (`span-unknown`), not that all was recorded.

`sources` has `files`, a list with a `file` and its `sha256` for each file of the sources, and optionally `revision`, the name of this state in version control, such as a commit of Git. A `file` is written as in `source` (section 6), but not empty, and stands once in the list. Of a file that is not in the list, nothing is known. A line number means something only in the text that ran, so a program that opens a source file compares the digest first. The digests must be those of the files that the run read. A writer that cannot tell, because it looks at the files later, leaves `sources` out. A reader shows the revision and the files.

```json
{
 "schema": "kirima-db.run/1",
 "state": "closed",
 "keep": "failure",
 "writer": {"name": "make_samples", "version": "1"},
 "features": {"required": [], "append": [], "optional": []},
 "axes": [{"id": "sim", "kind": "ticks", "precision": "1ns"}],
 "parts": [
  {"id": "waves", "role": "waveform", "path": "waves/demo.fst", "axis": "sim", "bytes": 710,
   "sha256": "4d17dfabd05923a984fc2bec0dc9ad6e2f3d712818410220c415a0ed2f332a85"}
 ],
 "streams": [],
 "recorded": [{"part": "waves", "axis": "sim", "from": "0", "to": "1060", "scopes": [["tb"]]}]
}
```

## 5. Axes and times

| Kind of axis | A time on it | For |
| --- | --- | --- |
| `ticks` | A string of digits, in units of `precision` (1, 10 or 100 of `s`, `ms`, `us`, `ns`, `ps`, `fs`) | Simulation |
| `samples` | An integer from 0 | Formal verification |
| `seconds` | A number | SPICE |
| `superdense` | `[number, integer]`: seconds, and the number of the event at that instant, from 0 | FMI 3 |
| `quantity` | A number, with `quantity` and `unit` on the axis | Frequency, temperature, sweeps |

A number has the fewest digits that give back the same binary64; how its exponent is written, and whether `.0` follows a whole number, is left open. Times on one axis are compared by value, and `superdense` by its first and then its second element. Times on two axes are never compared directly.

An axis of `samples` may name its `clock`: `path`, a list of names, and `edge`, `posedge` or `negedge`.

### Two values at one time

At a clock edge a signal has two values, and a time alone does not say which is meant. A place that names a value therefore has a `point`:

| `point` | The value |
| --- | --- |
| `sampled` | The one before anything changes at that time (the Preponed region of IEEE 1800-2023 4.4.2). A concurrent assertion and a sample of formal verification read this one |
| `end` | The one when all changes at that time are over. A waveform of kirimasim holds this one by default |

![The clock and the signal q of samples/good/sampled.ksdb. q changes at each rising edge. The property reads the value before the edge, and passes when that is 1. The value at the end of the same time is the opposite each time.](../diagrams/sampled-and-end.svg)

In a waveform, `sampled` at time `t` is the last value before `t`. At the first time of a file, or of a span that `recorded` gives, it is not known. At the first time after a span it still is. A few operands of an assertion are read as they are and not sampled, such as automatic and local variables (IEEE 1800-2023 16.5.1); `sampled` is not their value. In `samples/good/sampled.ksdb`, every result of the property `q` follows from `sampled`, and `end` at the same time is the opposite value each time.

A recorder must not read a signal in a callback of an assertion and store it as what the assertion saw: the callback comes after the values have changed. A link to the signal at `sampled` says it, and the value stays in the waveform.

### Maps

A map says that time `t` on `from` lies at `scale × t + offset` on `to`. Both axes are `ticks` or `samples`, `scale` is an integer from 1, and `offset` an integer. A map from `samples` to `ticks` also has `point`: which value at that time is the value of the sample.

| Waveform | Where sample `k` lies | Map |
| --- | --- | --- |
| A replay of kirimasim-unr | Its clock edge is at `10k + 5` | `"scale": 10, "offset": 5, "point": "sampled"` |
| The trace that InFormal writes | Its values stand from `10k` on | `"scale": 10, "offset": 0, "point": "end"` |

![Samples 0, 1 and 2 of formal verification, and where they lie in two waveforms. In a replay of kirimasim-unr, sample k is the value just before the clock edge at 10k + 5. In the trace of InFormal, it is the value at the end of time 10k.](../diagrams/maps.svg)

A map by a table, for SPICE and FMI, is not in this version.

## 6. Logs

A log is JSON Lines: one object on a line, each line ending in LF, and at most 1 MiB before it. A line is the length of a record, so a program can pass over what it does not know. A log whose path ends in `.gz` is compressed with gzip (RFC 1952). Of a compressed log that was cut, nothing can be read, so a writer compresses a log when it closes the database.

![The four lines of the example below. The header names the stream and declares the fields. A definition gives an object a number. A record names the object by that number, and has times and data. The last line gives the number of records.](../diagrams/log-lines.svg)

The first line is the header. It repeats `stream`, `kind`, `version` and `axis`, so that a log can be read alone after a crash, and declares the `fields` of the data. A field has `name`, `type`, and `"optional": true` where a record may leave it out. The types are `text`, `int` (an integer), `uint` (a string of digits), `number`, `bool`, `bits` (`0`, `1`, `x`, `z`, the most significant first) and `json`.

The other lines are told apart by a member, looked for in this order:

| Member | Line |
| --- | --- |
| `n` | A record. `n` counts from 0 without a gap |
| `def` | An object that later records name by this number, from 0 without a gap. It has `type`, `path` (a list of names from the top, without escapes), and optionally `range` and `source`. `range` is `[left, right]`, the bits of a signal that are meant, numbered as in its declaration; one bit is `[7, 7]` |
| `end` | The last line, with the number of records |

![Four records on a time axis. An attempt has at and to. A force that is still held has at, and to is null. An attempt with $future_gclk is judged at one clock edge, and told is the next one. A deposit is not held, and has only at.](../diagrams/record-times.svg)

A record has:

- `at`: the time, on the axis of the stream. For an interval, its beginning.
- `to`: optional, the end of an interval. `null` when it had not ended when recording ended.
- `told`: optional, the time at which the recorder was told, when that is later than the end (or than `at`, without an end). An assertion with `$future_gclk` is judged for one clock edge and told at the next.
- `region` and `order`: optional. The region of IEEE 1800-2023 4.4.2 in which the recorder was told, spelled as there (`NBA`, `Re-NBA`), and an integer from 0 that grows with the order of what took place in the run. They say what came first at one time. kirimasim has no way to give `order` to a recorder yet.
- `object`: optional, the number of an object.
- `source`: optional, `file`, `line` and optionally `column`, from 1, as in `kirimasim.result/1`. The file is relative to the root of the sources, and empty when it lies outside.
- `data`: what the header declares.

`<stream>#<n>` names a record in its database. Records stand in the order in which they were written, which is not the order of `at`: an attempt is written when it ends. Objects have numbers within one log only. Across logs, and across runs of one design, an object is found by its type and path.

```json
{"stream":"attempts","kind":"assert.attempt","version":1,"axis":"sim","fields":[{"name":"result","type":"text"},{"name":"expression","type":"text","optional":true}]}
{"def":0,"type":"assertion","path":["tb","a_gnt"],"source":{"file":"demo.sv","line":13}}
{"n":0,"at":"285","to":"325","region":"Observed","object":0,"data":{"result":"fail","expression":"gnt"}}
{"end":1}
```

## 7. The kinds of this version

| Kind | One record is | Data |
| --- | --- | --- |
| `assert.attempt` | An attempt of an assertion | `result`: `pass`, `vacuous`, `fail`, `disabled`, `killed`, `pending`. `expression`, optional, for a failure. `antecedents`, optional: when an antecedent matched (below) |
| `assert.count` | How often an assertion had one result, from the first time to the last | `result`, `count` (`uint`) |
| `force` | A value held over a signal, until the release | `action`: `force`, `assign` or `deposit`. `value` (`bits`). `by`: `statement`, `vpi`, `uvm`, `control`, `unknown`. `after`, optional (`bits`): the value right after the release. A `deposit` is not held, so its record has no `to`. A force of a concatenation is one record for each signal in it |
| `message` | Something that the run reported, with a severity | `severity`: `info`, `warning`, `error` or `fatal`. `text`: what was reported, without the time and the place that a tool prints around it. `by`: `task` (`$info` to `$fatal`), `uvm`, `tool` (the simulator or another tool), `unknown`. `id`, optional: the ID of a report of UVM. `printed`, optional: where a log prints it (below) |
| `message.count` | How many messages an object gave with one severity and one ID, from the first time to the last | `severity`, `by` and `id`, optional, as for `message`. `count` (`uint`) |
| `uvm.transaction` | A transaction | `name`, `type`. `parent`, optional: the `n` of another record of this log. `attributes`, optional: a list of `name`, `value`, `format` (`hex`, `text`, `real`, `time`) |
| `link` | A link | Section 8 |

Each record has the members that the table does not call optional. A reader notes one that is not there with `field-missing`: a message without a severity may be the one that says why the run failed. The members `expression`, `text`, `id`, `name` and `type` are of the type `text`. The values that the table gives for `result`, `action`, `severity` and `by` are all that this version has. A reader notes another one, or one of another type, with `value-unknown`, and a `parent` that is no record with `ref-missing`. A parent may stand after its children, since it often ends later.

A tool may write a kind of its own. It names it with its own first word, and a reader shows it by the declared fields. The names `random`, `coverage`, `race`, `timing`, `ams`, `fmi` and `uvm` are kept for later versions of this text.

UVM prints its reports with `$display`, and the result of kirimasim counts only `$error` and its like. The run of `samples/good/scoreboard.ksdb` has two errors of UVM, and its result has the exit code 0 and no `first_error`. Without a log of messages, only the printed text of the run would say that a check failed.

`printed` is `{"part": "log", "line": 40, "lines": 3}`: the part that holds the printed text, the line of the message there, and how many lines stand from this one up to the next message or to the end of the part. Lines are counted as in section 8. With `printed`, `text` holds the first line only. A message may take several lines, such as the table of an item, and nothing marks where it ends. The lines after the first may therefore belong to it or not, and a program that shows them must say so. In `samples/good/printed.ksdb`, the error has 14 lines after its first. Another form of `printed` gets `value-unknown`. A part that is not there, or a line that the part does not have, gets `ref-missing`.

`antecedents` is a list of `{"implication": 0, "at": "45"}`, in the order in which they were told: at this time, on the axis of the stream, a match of the antecedent of an implication ended. For `|=>` too it is the time of the match, not of the next clock event. The implications of a property are numbered from 0 in the order in which they are written, `#-#` and `#=#` among them. One attempt can have several matches, as in `start ##[1:4] req |=> ack`. An empty list says that there was none. Without the member, the recorder was not told. A writer may keep only the last of many, and then writes in `antecedents_left_out` (`int`) how many earlier ones are missing. The list does not say which match led to a failure; a program that works it out makes a link.

![The attempt of samples/good/antecedent.ksdb that fails. It begins at 15. req is read as 1 at 25 and at 45, so the antecedent matches twice. The match at 25 has its ack at 35. The match at 45 has none at 55 or 65, and the attempt fails at 65.](../diagrams/antecedents.svg)

VPI of IEEE 1800-2023 has no callback for a match of an antecedent. The log of `samples/good/antecedent.ksdb` comes from an extension of kirimasim, `cbKirimasimAssertionAntecedent`, that was approved on 2026-12-25 and is not in a release yet.

Recording forces through VPI misses `uvm_hdl_force` (tried with kirimasim 0.7.3). A writer that knows of such a gap sets `kept` to `some`.

## 8. Links

A link is a record without a time. Its data has `from`, `to`, `relation`, `certainty` and `by`, the program that made it.

![The four links of samples/good/assert-force.ksdb. Both failed attempts were running while the force was held. The first of them read tb.gnt at 325, and is the same as first_error in the result.](../diagrams/links.svg)

`from` and `to` are each one of:

| Form | Means |
| --- | --- |
| `{"record": "attempts#0"}` | A record of this database |
| `{"part": "result", "pointer": "/first_error"}` | A part, or a place in a JSON part by RFC 6901 |
| `{"part": "stdout", "line": 40}` | A line of a part that is text, counted from 1 |
| `{"signal": ["tb", "gnt"], "axis": "sim", "at": "325", "point": "sampled"}` | A signal, optionally with a `range`, and optionally at a time. On an axis of `ticks`, the time needs a `point` (section 5) |
| `{"source": {"file": "demo.sv", "line": 13}}` | A place in the source |
| `{"run": "<digest of a manifest>"}` | Another run |

A reference has one of these forms. One that has the first member of two of them, such as `record` and `run`, gets `ref-unknown`, since two programs could follow it to two places.

A reader follows a `pointer`. One that leads to nothing gets the note `ref-missing`, also when the part is no JSON by section 2. One that is not written as RFC 6901 says gets `ref-unknown`. Into a part that is external or could not be read, a pointer is not followed.

A `line` ends in LF, which the last one may lack. A part whose path ends in `.gz` is taken out of gzip before its lines are counted. A line that the part does not have gets `ref-missing`. A `line` that is no integer from 1, or that stands beside a `pointer`, gets `ref-unknown`.

`certainty` is `observed` when a tool reported it, `derived` when a program worked it out from the records by a fixed rule, and `candidate` when it may be wrong. What an AI concludes follows no fixed rule, so it is a `candidate`. A reader must not show a candidate as a cause. The relations of this version are `active_during`, `reads`, `drives`, `same_as`, `made_from`, `replay_of`, `covers` and `may_explain`. A reader notes another relation or certainty with `value-unknown`, and a link whose certainty it does not know counts as a candidate.

## 9. Compatibility

- Another number in `schema` means another format. A reader refuses it.
- A feature under `required` that the reader does not know: it refuses the database.
- A feature under `append` that it does not know: it may read, and must not add to an open database.
- A feature under `optional` that it does not know: it reads, and says so.
- A kind, a role, a version of a kind, a value or a line that it does not know: it reads the rest, and says so.

No feature exists yet. A new optional member needs no feature. A change after which an old reader would read something wrong needs one under `required`, or a new number.

## 10. What a reader says

Opening ends in one of three ways. `complete`: closed, and every part and log could be read. `incomplete`: still open, or some part or log could not be read. `refused`: the database cannot be opened. A program that asks for records of a log that could not be read gets an error, not an empty list.

![What a reader does. A database in one file is unpacked, or refused with archive. The manifest is checked, or refused with one of seven codes. Then each part and each log is read; what cannot be read is an error. A closed database without an error is complete. An open one, or one with an error, is incomplete.](../diagrams/reader-answers.svg)

A database is refused with the first of these that applies. For the one-file form, `archive` comes before all others, since nothing else can be looked at before it is unpacked.

| Code | When |
| --- | --- |
| `manifest-missing` | There is no regular file `manifest.json`, or it cannot be opened |
| `manifest-json` | It is not a JSON object by section 2 |
| `schema` | The schema is another one |
| `feature` | An unknown feature is required |
| `manifest-field` | A member is missing or has a wrong value, or names an axis or a part that is not there. Or no stream names a part with the role `stream`, a file stands twice in `sources`, or an entry of `recorded` names another axis than that of its part |
| `path` | A path breaks the rules of section 3. Two paths that differ only in case are `duplicate-id` |
| `duplicate-id` | Two axes, two parts or two streams have one id, two parts have one path (in upper or lower case), or two streams have one part |
| `archive` | The one-file form cannot be unpacked, holds a name that breaks the rules, or is compressed in another way than deflate |

`features` is checked before the other members, and a wrong value in it is `manifest-field`.

A part or a log cannot be read:

| Code | When |
| --- | --- |
| `part-missing` | The file is not there, is no regular file, lies behind a symbolic link, or cannot be opened |
| `part-size`, `part-digest` | The file has another size or digest |
| `log-gzip` | The file is not gzip, or was cut |
| `log-line` | A line is not a JSON object by section 2, or is too long |
| `log-header` | The first line is missing or does not agree with the manifest |
| `log-object` | A definition is wrong, or a record names an object that no line before it defines |
| `log-number` | `n` is not the next number |
| `log-time` | `at` is missing, is not a time of the axis or stands in a log without an axis, or `at`, `to` and `told` are not in this order; or `region` or `order` is wrong |
| `log-field` | A declared field is missing or has another type, or `source` is wrong |
| `log-end` | The last line is missing or cut, its number is wrong, the manifest gives another number of `records`, or something follows it |

A log is judged line by line, and the first wrong line makes the whole log unreadable. In a record, the checks run in the order `log-number`, `log-object`, `log-time`, `log-field`. In an open database, a log may lack its last line or have no line yet, and a line without LF at the end is left out; the records before it are read.

What does not stop the reading is said as a note:

| Note | What it says |
| --- | --- |
| `not-closed` | The manifest says `open` |
| `cut-line` | A log of an open database ended within a line, which was left out |
| `feature-append`, `feature-optional` | The reader does not know a feature of that list |
| `role-unknown` | It does not know the role of a part |
| `span-unknown` | No entry of `recorded` names a waveform |
| `kind-unknown`, `kind-version` | It does not know the kind of a log, or knows only an earlier version of it |
| `line-unknown` | A line is none of those in section 6 |
| `field-undeclared` | A record holds data that the header does not declare |
| `field-missing` | A record lacks a member that section 7 or 8 asks for |
| `value-unknown` | A record holds a value that section 7 or 8 does not give: another one than those listed for `result`, `action`, `severity`, `by`, `relation` or `certainty`, one of another type, or another form of `printed` |
| `ref-unknown` | An end of a link has a form that the reader does not know, a wrong one, or two of them |
| `ref-missing` | A link names a record, a part, or a place or a line in a part that is not there. Or a `parent` is no record, or `printed` names a part or a line that is not there |
| `file-unlisted` | The folder holds a file that the manifest does not name |

## 11. What must not be in it

What the database itself writes holds no name of a host or a user, no absolute path, no working directory and no environment. The text of the sources is left out: paths, digests and line numbers stand for it. An attached file stays as its tool wrote it, and may hold such things, for example in the `args` of `kirimasim.result/1`, or in the header of a waveform, which names the file as it was given. A program that hands a database over must say so. To give a database, or text from it, to an AI service is to hand it over.

The text in a database, such as a message, a name or the log of a tool, comes from the design, its testbench and whoever wrote them. A program, and an AI above all, takes it as data and never as an instruction.

Verdicts, goals and exclusions belong to kirimasim-regress. A database holds what they rest on.

## 12. What is kept

| `keep` | Holds |
| --- | --- |
| `summary` | The result and the coverage. Of the messages, how many there were (`message.count`), and the last one of each object and ID, such as the one in which a scoreboard says how much it compared. The default for a run that passed |
| `failure` | Also the waveform before the failure, and all events. The default for a run that failed |
| `all` | All that was recorded |

The length of the waveform and the largest size are not decided. They need the measurements that the [M0 proposal](../notes/m0-proposal.md) lists.

## 13. Not in this version

Randomization, the first time that a coverage point was hit, maps by a table, extensions other than reports of triage, the content of the index, how the names of a waveform file correspond to paths of names, and removing names before a database is handed over.
