# TRIAGE: a report of what made a run fail, version 1

[日本語](TRIAGE.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: approved on 2026-12-26, not frozen. The points B6 to B10, from a [review on the same day](../notes/review-2026-12-26.md#what-changed-in-the-texts), were approved later on that day, and so was C4, from the [M1 proposal](../notes/m1-proposal.md#what-changes-in-the-format). They are part of this text. The schema name is `kirima-db.triage/1`. Until it is frozen, it may change without a new number, and each change needs the approval of the maintainer. The reasons for the choices are in the [note of that day](../notes/ai-triage-2026-12-26.md).

[1 What it is](#1-what-it-is) · [2 The file](#2-the-file) · [3 Findings](#3-findings) · [4 Evidence](#4-evidence) · [5 Answers](#5-answers) · [6 What a checker says](#6-what-a-checker-says) · [7 Not in this version](#7-not-in-this-version) · [Guide to triage with an AI](../AI_TRIAGE.md) · [Format of the database](FORMAT.md)

"Must" is a rule that a program can check. `kirima-db check` checks every rule that has a code in section 6, and [`samples/triage/`](../../samples/README.md#triage) has an example of each code.

## 1. What it is

A run database holds what took place in a run. A report of triage holds what someone takes for the cause of a failure, and the places in the database that this rests on. An AI, a program or a person writes it after the run.

- A finding is a candidate, however sure it sounds, until an answer confirms it.
- A finding names its evidence and quotes what stands there. A program can then see whether it stands there, without understanding the claim.
- What speaks against a finding, and what is not known, has a member of its own. A finding cannot leave it out without a word.
- A report changes nothing in the database, and does not say whether the run passed. Verdicts belong to kirimasim-regress.

## 2. The file

A report is one JSON object by [section 2](FORMAT.md#2-files-and-json) of the format, in the file `extensions/triage/<name>.json` of the database. The name is an identifier. A report is written to another file first, which is renamed at the end, and it does not change after that. A second thought is another report. The manifest does not name reports, and the readers of the format pass over them, so the digest and the answer of a database stay as they were.

| Member | Content | When |
| --- | --- | --- |
| `schema` | `kirima-db.triage/1` | Always |
| `of` | The digest of the `manifest.json` of the database | Always |
| `by` | Who wrote it (below) | Always |
| `findings` | A list of findings (section 3) | Optional |
| `answers` | A list of answers to findings of other reports (section 5) | Optional |

A report has at least one finding or one answer.

| `kind` in `by` | Members beside it |
| --- | --- |
| `ai` | `model`, the name of the model with its version. Optionally `name` and `version` of the program that ran it |
| `program` | `name` and `version` |
| `person` | None. The database holds no name of a person ([section 11](FORMAT.md#11-what-must-not-be-in-it)) |

An AI writes its reports as `ai`, also when a person asked for them. Nothing in a file proves who wrote it.

## 3. Findings

A finding has all of these members. Only `first_wrong` is optional:

| Member | Content |
| --- | --- |
| `about` | What it explains: a list of references ([section 8](FORMAT.md#8-links) of the format), such as a failed attempt or a message. An empty list means the run as a whole |
| `cause` | Where the fault lies: `design`, `testbench`, `setup`, `tool` or `unknown` |
| `claim` | What went wrong, in a sentence or two |
| `evidence` | What the claim rests on (section 4). It must not be empty, unless `cause` is `unknown` |
| `first_wrong` | Where the run first goes wrong, as far as the author saw (below) |
| `against` | What speaks against the claim, in the same form. An empty list says that nothing was found |
| `open` | What is not known, as a list of texts. It must not be empty when `cause` is `unknown` |
| `next` | One step that would confirm or refute the claim, and what to expect of it |

| `cause` | The fault lies in |
| --- | --- |
| `design` | The design. It does not do what its specification says |
| `testbench` | The stimulus, a model, a check or a force. The design does what its specification says |
| `setup` | The options, the files, the versions or the limits of the run |
| `tool` | The simulator or another tool |
| `unknown` | What is at hand does not tell |

A check that fails shows that two descriptions disagree, and not which of them is wrong. To say `design` or `testbench`, the evidence needs more than the failure itself, such as a line of the specification, or the same check passing where nothing interferes. Without that, the cause is `unknown`, and `open` says what is missing. No program can check this rule.

A check notices a fault later than it begins. In `samples/good/scoreboard.ksdb`, the scoreboard reports the wrong sum at 60, and the sum is wrong from 55 on. `first_wrong` names that place. It is a piece of evidence with a quote, and has optionally `expected`: what should stand there, as a number or a text that is not the quote. The place must not lie after a failure that `about` names, where both are on one axis. An author who did not find it leaves the member out and says so in `open`.

`first#0` names the first finding of the report `first.json`.

```json
{
 "schema": "kirima-db.triage/1",
 "of": "bcf729a51394ab328c062f63589da680fe105c580edb0dcbd2419bf3483570f9",
 "by": {"kind": "ai", "model": "example-model-1"},
 "findings": [
  {
   "about": [{"record": "attempts#0"}, {"record": "attempts#1"}],
   "cause": "testbench",
   "claim": "A force of the testbench held gnt at 0 while both attempts waited for it.",
   "evidence": [
    {"ref": {"record": "forces#0"}, "quote": {"at": "300", "to": "380", "value": "0", "by": "statement"}},
    {"ref": {"record": "counts#0"}, "quote": {"result": "pass", "count": "18"}}
   ],
   "first_wrong": {"ref": {"signal": ["tb", "gnt"], "axis": "sim", "at": "300", "point": "end"}, "quote": "0", "expected": "1"},
   "against": [],
   "open": ["Whether the force is meant. The database does not hold the text of demo.sv."],
   "next": "Run again without the force of line 26 of demo.sv. Both attempts should pass."
  }
 ]
}
```

## 4. Evidence

A piece of evidence has `ref`, a reference in one of the forms of [section 8](FORMAT.md#8-links) of the format, and `quote`, what stands there.

| `ref` names | `quote` is |
| --- | --- |
| A record | An object with one or more of `at`, `to`, `told`, `region`, `order`, `object` (the path of names), `source` (that of the record, or else of its object), and the members of its `data` |
| A place in a JSON part | The value that stands there |
| A line of a part | A piece of that line |
| A place in the source | A piece of that line, in the text that ran |
| A signal at a time | Its value there, as `bits` with all bits of the signal, or as a number |
| A part, a signal without a time, or another run | Nothing: there is no `quote` |

Where the table gives a quote, it must be there and must agree with what stands in that place. Of an object, some of its members are enough. Everything else is compared whole, and a number only with a number.

A value is compared with the waveform when the checker can read it. It is known only within the spans of `recorded`, and `sampled` also at the first time after one. Without an entry in `recorded`, an x in all bits may stand for a pause, so it is not known either. Neither is the value of a `range`, since a waveform does not always say how a signal was declared.

That something did not take place is shown by a log that keeps all events of its kind, in a closed database. The evidence is then the part of this log, and the claim says what is missing in it.

## 5. Answers

An answer has all of these members:

| Member | Content |
| --- | --- |
| `finding` | A finding of another report beside the same database, such as `first#0` |
| `answer` | `confirmed` or `refuted` |
| `why` | The reason, in a sentence or two |
| `evidence` | As in section 4. It must not be empty, unless `by` is a person |

Only a person can confirm a finding by saying so. An AI or a program that confirms one must name, in its evidence, a run that shows it: `{"run": "<digest of a manifest>"}`. That is the run in which the step of `next` was taken, so it is another run than the one that failed. To refute a finding, any evidence will do.

A checker that has the database of this run looks whether it is `complete`, and whether a failure like those in `about` is still in it. That is a message with the same object and ID or a count of such messages, a failure of the same assertion, or, in the result, the same first error or an exit code other than 0. The error of the result, and a message with neither object nor ID, are known again by their text without its numbers. When `about` names no failure, any failure counts. A run that did not record all events of that kind does not tell, so the failure is then not known to be gone. For messages, a log of `message.count` that keeps `all` is enough. It has no texts, though, so it does not tell of a message with neither object nor ID.

That a failure is gone does not prove more than that. A run in which the check did not run has no failure either. Before you confirm, see that the second run did as much as the first, with the same stimulus. The [guide](../AI_TRIAGE.md#confirm-or-refute) has a command for it.

Answers stand side by side, and none takes back another. An answer to a finding of a report that is wrong counts for nothing. The rest give the finding its state:

| State | When |
| --- | --- |
| `candidate` | There is no answer |
| `unverified` | The answers agree, none of them comes from a person, and the checker has a note on the evidence of each (section 6), such as for a run that is not at hand |
| `confirmed`, `refuted` | The answers agree, and one of them comes from a person, or has evidence without a note |
| `disputed` | One answer confirms the finding, and another refutes it |

A program must not show a finding as the cause unless its state is `confirmed`.

## 6. What a checker says

For each report, the first line is `report <name> ok` or `report <name> wrong`. The errors and the notes follow, each with the place in the report, as a pointer of RFC 6901. With one of the first four codes, the checker looks no further.

| Code | When |
| --- | --- |
| `report-name` | The name of the file is not an identifier with `.json` after it. Or a new report has the name of an earlier one |
| `report-json` | The file cannot be opened, is no regular file, or is not a JSON object by section 2 of the format |
| `report-schema` | The schema is another one |
| `report-other` | `of` is not the digest of this database |
| `report-field` | A member is missing or has a wrong value. Or `first_wrong` lies after a failure in `about` |
| `ref-unknown` | A reference has none of the forms of the format, or more than one |
| `ref-missing` | A reference leads to nothing. Or an answer names a finding that is not there, one of its own report, or one of a report that is wrong |
| `quote-missing` | A piece of evidence has no quote, and the table of section 4 asks for one |
| `quote-wrong` | The quote is not what stands there |
| `answer-unproven` | An AI or a program confirms a finding, and names no other run that shows it, or one that is not `complete` |

| Note | What it says |
| --- | --- |
| `not-checked` | The checker could not look there: a waveform that it cannot read, a value that is not known, a run that is not at hand or did not record all events of a kind, a part that is external or could not be read, or a source file that is not at hand or has no digest in the manifest |
| `source-differs` | The source file at hand is not the one that ran, so the quote was not compared |
| `failure-remains` | An AI or a program confirms a finding with a run that has a failure like those in `about`. A person has to look |

A report without an error may still be wrong. The checker sees that the quotes stand in the database, and not that the claim follows from them.

## 7. Not in this version

- How sure the author is, as a number. It would look like a measurement and would not be one.
- The value of some bits of a signal.
- Reports about several runs. Groups of failures, and the history of a test, belong to kirimasim-regress.
- What an AI was given and what it did on the way.
