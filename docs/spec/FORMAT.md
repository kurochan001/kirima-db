# FORMAT: the run database, version 1

[日本語](FORMAT.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: approved on 2026-12-25, not frozen. The schema name is `kirima-db.run/1`. Until it is frozen, it may change without a new number, and each change needs the approval of the maintainer. The choices, what is not confirmed and what to measure before it is frozen are in the [M0 proposal](../notes/m0-proposal.md).

"Must" is a rule that a program can check. The two readers in `tools/` check every rule that has a code in section 10, and `samples/` has an example of each.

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
- A reader ignores a member that it does not know.

## 3. The folder

```text
<name>.ksdb/
  manifest.json      what the database holds (section 4)
  waves/             waveform files
  design/            the design, from kirimasim inspect
  events/            logs of events (section 6)
  links/             logs of links (section 8)
  attachments/       results, coverage, proofs, logs of tools
  index.sqlite       an index, made from the rest
  extensions/        what is worked out later
```

- The manifest names each file as a part. The folders `waves` to `attachments` are a custom, not a rule.
- `index.sqlite` and `extensions` are reserved, and the manifest does not name them. An index can be deleted and made again, and records the digest of the manifest that it was made from. The content of `extensions` is not defined yet. A reader must not run a program that it finds there.
- The digest of `manifest.json` identifies a closed database.
- The path of a part is relative and uses `/`. Each component matches `[A-Za-z0-9_-][A-Za-z0-9._-]*`, a path has at most 240 characters, and two paths must not differ only in case. A part must be a regular file, not behind a symbolic link.
- To hand a database over, the folder may be packed as one file with the same name ending: a ZIP archive with `manifest.json` first, no encryption, and only names that follow the rule for paths. A program tells the two forms apart by whether the path is a folder.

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

The writer writes the manifest with `open` before it writes anything else. At the end it writes the new manifest to another file, and renames that over the first.

A part has `id`, `role`, and `path`. A closed database also gives `bytes` and `sha256`. The roles are `stream`, `waveform`, `design`, `result`, `coverage`, `formal`, `log` and `attachment`. A waveform may name its `axis`. A part with `"external": true` has no path: it lies in a store that several databases share, and is found by its digest. The design of CVA6 is 3.3 MB, and a thousand runs need it once.

A stream has `id`, `kind`, `version`, `axis` (none when its records have no time), `part`, and `kept`: `all` when the log holds every event of its kind that took place, `some` when the writer left some out. A closed database also gives the number of `records`. Each stream has its own part.

An entry of `recorded` has `part`, `axis`, `from`, `to`, and optionally `scopes`, a list of paths of names. A reader that finds no entry for a part must say that the span is unknown, not that all was recorded. `$dumpoff` writes x for the variables of a VCD, so without this the x of the design cannot be told from that of a pause.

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
| `samples` | An integer | Formal verification |
| `seconds` | A number | SPICE |
| `superdense` | `[number, integer]`: seconds, and the number of the event at that instant | FMI 3 |
| `quantity` | A number, with `quantity` and `unit` on the axis | Frequency, temperature, sweeps |

A number is the shortest decimal that gives back the same binary64. Times on one axis are compared by value, and `superdense` by its first and then its second element. Times on two axes are never compared directly.

An axis of `samples` may name its `clock`: `path`, a list of names, and `edge`, `posedge` or `negedge`.

### Two values at one time

At a clock edge a signal has two values, and a time alone does not say which is meant. A place that names a value therefore has a `point`:

| `point` | The value |
| --- | --- |
| `sampled` | The one before anything changes at that time (the Preponed region of IEEE 1800-2023 4.4.2). A concurrent assertion and a sample of formal verification read this one |
| `end` | The one when all changes at that time are over. A waveform of kirimasim holds this one by default |

In a waveform, `sampled` at time `t` is the last value before `t`. At the first time of a file, it is not known. In `samples/good/sampled.ksdb`, every result of the property `q` follows from `sampled`, and `end` at the same time is the opposite value each time.

A recorder must not read a signal in a callback of an assertion and store it as what the assertion saw: the callback comes after the values have changed. A link to the signal at `sampled` says it, and the value stays in the waveform.

### Maps

A map says that time `t` on `from` lies at `scale × t + offset` on `to`. Both axes are `ticks` or `samples`. A map from `samples` to `ticks` also has `point`: which value at that time is the value of the sample. kirimasim-unr replays sample `k` with its clock edge at `10k + 5`, which is `"scale": 10, "offset": 5, "point": "sampled"`. The trace that InFormal writes holds sample `k` from `10k` on, which is `"scale": 10, "offset": 0, "point": "end"`. A map by a table, for SPICE and FMI, is not in this version.

## 6. Logs

A log is JSON Lines: one object on a line, each line ending in LF, at most 1 MiB. A line is the length of a record, so a program can pass over what it does not know. A log whose path ends in `.gz` is compressed with gzip.

The first line is the header. It repeats `stream`, `kind`, `version` and `axis`, so that a log can be read alone after a crash, and declares the `fields` of the data. A field has `name`, `type`, and `"optional": true` where a record may leave it out. The types are `text`, `int` (an integer), `uint` (a string of digits), `number`, `bool`, `bits` (`0`, `1`, `x`, `z`, the most significant first) and `json`.

The other lines are told apart by a member, looked for in this order:

| Member | Line |
| --- | --- |
| `n` | A record. `n` counts from 0 without a gap |
| `def` | An object that later records name by this number, from 0 without a gap. It has `type`, `path` (a list of names from the top, without escapes), and optionally `range` and `source`. `range` is `[left, right]`, the bits of a signal that are meant, numbered as in its declaration; one bit is `[7, 7]` |
| `end` | The last line, with the number of records |

A record has:

- `at`: the time, on the axis of the stream. For an interval, its beginning.
- `to`: optional, the end of an interval. `null` when it had not ended when recording ended.
- `told`: optional, the time at which the recorder was told, when that is later than the end (or than `at`, without an end). An assertion with `$future_gclk` is judged for one clock edge and told at the next.
- `region` and `order`: optional. The region of IEEE 1800-2023 4.4.2 in which the recorder was told, spelled as there (`NBA`, `Re-NBA`), and a number that grows with the order of what took place in the run. They say what came first at one time. kirimasim has no way to give `order` to a recorder yet.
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
| `assert.attempt` | An attempt of an assertion | `result`: `pass`, `vacuous`, `fail`, `disabled`, `killed`, `pending`. `expression`, for a failure. `antecedents`, optional: when an antecedent matched (below) |
| `assert.count` | How often an assertion had one result, from the first time to the last | `result`, `count` (`uint`) |
| `force` | A value held over a signal, until the release | `action`: `force`, `assign` or `deposit`. `value` (`bits`). `by`: `statement`, `vpi`, `uvm`, `control`, `unknown`. `after`, optional (`bits`): the value right after the release. A force of a concatenation is one record for each signal in it |
| `uvm.transaction` | A transaction | `name`, `type`, `parent` (the `n` of another record), `attributes`: a list of `name`, `value`, `format` (`hex`, `text`, `real`, `time`) |
| `link` | A link (section 8) | |

A tool may write a kind of its own. It names it with its own first word, and a reader shows it by the declared fields. The names `random`, `coverage`, `race`, `timing`, `ams`, `fmi` and `uvm` are kept for later versions of this text.

`antecedents` is a list of `{"implication": 0, "at": "45"}`, in the order in which they were told: at this time, on the axis of the stream, a match of the antecedent of an implication ended. For `|=>` too it is the time of the match, not of the next clock event. The implications of a property are numbered from 0 in the order in which they are written, `#-#` and `#=#` among them. One attempt can have several matches, as in `start ##[1:4] req |=> ack`. An empty list says that there was none. Without the member, the recorder was not told. A writer may keep only the last of many, and then writes in `antecedents_left_out` (`int`) how many earlier ones are missing. The list does not say which match led to a failure; a program that works it out makes a link.

VPI of IEEE 1800-2023 has no callback for a match of an antecedent. The log of `samples/good/antecedent.ksdb` comes from an extension of kirimasim, `cbKirimasimAssertionAntecedent`, that was approved on 2026-12-25 and is not in a release yet.

Recording forces through VPI misses `uvm_hdl_force` (tried with kirimasim 0.7.3). A writer that knows of such a gap sets `kept` to `some`.

## 8. Links

A link is a record without a time. Its data has `from`, `to`, `relation`, `certainty` and `by`, the program that made it.

`from` and `to` are each one of:

| Form | Means |
| --- | --- |
| `{"record": "attempts#0"}` | A record of this database |
| `{"part": "result", "pointer": "/first_error"}` | A part, or a place in a JSON part by RFC 6901 |
| `{"signal": ["tb", "gnt"], "axis": "sim", "at": "325", "point": "sampled"}` | A signal, optionally with a `range`, and optionally at a time. On an axis of `ticks`, the time needs a `point` (section 5) |
| `{"source": {"file": "demo.sv", "line": 13}}` | A place in the source |
| `{"run": "<digest of a manifest>"}` | Another run |

`certainty` is `observed` when a tool reported it, `derived` when a program worked it out from the records by a fixed rule, and `candidate` when it may be wrong. A reader must not show a candidate as a cause. The relations of this version are `active_during`, `reads`, `drives`, `same_as`, `made_from`, `replay_of`, `covers` and `may_explain`.

## 9. Compatibility

- Another number in `schema` means another format. A reader refuses it.
- A feature under `required` that the reader does not know: it refuses the database.
- A feature under `append` that it does not know: it may read, and must not add to an open database.
- A feature under `optional` that it does not know: it reads, and says so.
- A kind, a role, a version of a kind or a line that it does not know: it reads the rest, and says so.

No feature exists yet. A new optional member needs no feature. A change after which an old reader would read something wrong needs one under `required`, or a new number.

## 10. What a reader says

Opening ends in one of three ways. `complete`: closed, and every part and log could be read. `incomplete`: still open, or some part or log could not be read. `refused`: the database cannot be opened. A program that asks for records of a log that could not be read gets an error, not an empty list.

A database is refused with the first of these that applies:

| Code | When |
| --- | --- |
| `manifest-missing` | There is no regular file `manifest.json` |
| `manifest-json` | It is not a JSON object by section 2 |
| `schema` | The schema is another one |
| `feature` | An unknown feature is required |
| `manifest-field` | A member is missing or has a wrong value, or names an axis or a part that is not there |
| `path` | A path breaks the rules of section 3 |
| `duplicate-id` | Two axes, two parts or two streams have one id, two parts have one path, or two streams have one part |
| `archive` | The one-file form cannot be unpacked, or holds a name that breaks the rules |

`features` is checked before the other members, and a wrong value in it is `manifest-field`.

A part or a log cannot be read:

| Code | When |
| --- | --- |
| `part-missing`, `part-size`, `part-digest` | The file is not there, or has another size or digest |
| `log-gzip` | The file is not gzip |
| `log-line` | A line is not a JSON object by section 2, or is too long |
| `log-header` | The first line is missing or does not agree with the manifest |
| `log-object` | A definition is wrong, or a record names an object that no line before it defines |
| `log-number` | `n` is not the next number |
| `log-time` | `at` is missing, is not a time of the axis, or `at`, `to` and `told` are not in this order; or `region` or `order` is wrong |
| `log-field` | A declared field is missing or has another type, or `source` is wrong |
| `log-end` | The last line is missing or cut, its number is wrong, or something follows it |

A log is judged line by line, and the first wrong line makes the whole log unreadable. In a record, the checks run in the order `log-number`, `log-object`, `log-time`, `log-field`. In an open database, a log may lack its last line, and a line without LF at the end is left out; the records before it are read.

What does not stop the reading is said as a note: `not-closed`, `cut-line`, `feature-append`, `feature-optional`, `role-unknown`, `kind-unknown`, `kind-version`, `line-unknown`, `field-undeclared`, `ref-unknown` (an end of a link has a form that the reader does not know, or a wrong one), `ref-missing` (a link names a record or a part that is not there), and `file-unlisted` (a file that the manifest does not name).

## 11. What must not be in it

What the database itself writes holds no name of a host or a user, no absolute path, no working directory and no environment. The text of the sources is left out: paths, digests and line numbers stand for it. An attached file stays as its tool wrote it, and may hold such things, for example in the `args` of `kirimasim.result/1`, or in the header of a waveform, which names the file as it was given. A program that hands a database over must say so.

Verdicts, goals and exclusions belong to kirimasim-regress. A database holds what they rest on.

## 12. What is kept

| `keep` | Holds |
| --- | --- |
| `summary` | The result and the coverage. The default for a run that passed |
| `failure` | Also the waveform before the failure, and all events. The default for a run that failed |
| `all` | All that was recorded |

The length of the waveform and the largest size are not decided. They need the measurements that the [M0 proposal](../notes/m0-proposal.md) lists.

## 13. Not in this version

Randomization, the first time that a coverage point was hit, maps by a table, extensions with programs, the content of the index, how the names of a waveform file correspond to paths of names, and removing names before a database is handed over.
