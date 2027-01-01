# FAQ

[README](../README.md) · [User manual](USER_MANUAL.md) · [Format](spec/FORMAT.md) · [Samples](../samples/README.md) · [Glossary](GLOSSARY.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds. · [日本語](FAQ.ja.md)

Before using a result as evidence, check the conditions in [open-source tools and approved uses](OPEN_SOURCE_TOOLS.md).

Written on 2026-12-25 for version 1 of the format, which is approved and not frozen, and added to on 2026-12-26. The rules are in the [format](spec/FORMAT.md); where an answer here differs from it, the format holds. Words are explained in the [glossary](GLOSSARY.md).

[Short answers](#short-answers) · [About the project](#about-the-project) · [The format](#the-format) · [Times and values](#times-and-values) · [Recording](#recording) · [Reading](#reading) · [Triage with an AI](#triage-with-an-ai) · [Size and cost](#size-and-cost) · [Handing over, and safety](#handing-over-and-safety) · [Working on it](#working-on-it)

## Short answers

| Question | Answer |
| --- | --- |
| Can I use it today? | Yes, for runs of kirimasim, and for regressions of kirimasim-regress that ran it |
| Is it a new waveform format? | No. The FST or VCD file goes in as it is |
| Which simulators? | The format is not tied to one. Tried with kirimasim 0.7.3 and 0.7.4 only |
| What if the simulation crashes? | The events up to the last whole line can be read |
| One line of a log is wrong. What is lost? | That log. The other logs and files are read |
| How large is it? | 2,000,000 attempts take 211 MB, and 12.8 MB with gzip |
| Does it say whether the run passed? | No. It holds what a verdict rests on |
| Can an AI find the cause of a failure with it? | It can look for one, and a program checks what it quotes. A person or a further run confirms |
| May I send it to others? | Yes, after a look at the paths that tools wrote into their files. An AI service is one of the others |

## About the project

### What can I use today?

The [format](spec/FORMAT.md), [samples](../samples/README.md) of good and of broken databases, and two readers. The [user manual](USER_MANUAL.md) has a program that follows a failure through a database, and one that writes a small database. For the triage of a failure there are [six commands and a guide](AI_TRIAGE.md). `kirima-db make` [makes a database](USER_MANUAL.md#make-a-database-of-a-run) from the files that one run of kirimasim left, and `kirima-db regress` [one of each attempt](USER_MANUAL.md#make-the-databases-of-a-regression) of a regression. There is no release yet. Use [`kirima-db formal`](USER_MANUAL.md#import-formal-results) for a formal run or a UNR analysis.

### What does a run database add to a waveform?

A waveform holds the values of signals. It does not say why a signal has a value, or what a tool concluded from it:

| Question | A waveform alone | A run database |
| --- | --- | --- |
| Why is this signal 0? | It is 0 | A force held it there, from 300 to 380, from line 26 of `demo.sv` |
| When did the failed attempt begin? | Not in it | `at` of the attempt |
| Which value did the assertion read at the edge? | It has two at that time | The link names one, with `point` |
| Is this x from the design, or was recording off? | It looks the same | `recorded` gives the spans |
| Is this the waveform of this run? | Only its name says so | The manifest has its size and digest |

### Is it a new waveform format?

No. The waveform goes in as the file that the simulator wrote, FST or VCD, and your viewer opens it in the folder. The database adds what does not fit in it. The values of signals stay in one place: a log does not repeat them, but points to a signal and a time.

### How does it differ from the result file of kirimasim, and from kirimasim-regress?

| | Holds |
| --- | --- |
| `kirimasim.result/1`, one file for each run | How a run ended: the exit code, the counts of errors, the first error, the files |
| Run database | All that one run left: this result file, the waveform, the coverage, and the events with links |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | A plan and many runs: which run passed, by the rules of the plan, and which goals are met |

Verdicts, goals and exclusions stay in kirimasim-regress. The database holds what they rest on ([section 11](spec/FORMAT.md#11-what-must-not-be-in-it)).

### Does it work only with kirimasim?

Nothing in the format asks for kirimasim. A waveform can come from any tool, and a tool can write kinds of events of its own. What was tried is narrower: the logs of the samples come from kirimasim 0.7.3 and UVM 2020.3.1, and the samples for SPICE and FMI are made up. Whether the time axes serve real SPICE and FMI runs is [not confirmed](notes/m0-proposal.md#not-confirmed).

## The format

### Why a folder, and not one file?

The files of the tools stay as they are, so that viewers and scripts can open them where they lie. The logs grow while the run goes on, each at its own pace. And one file that is damaged leaves the others readable. For handing over, the folder can be packed as [one file](USER_MANUAL.md#hand-over-one-file).

### Why JSON Lines, and not a binary format or SQLite?

A log can be read without a tool of its own, with `grep` or ten lines of Python, and a program can pass over a line that it does not know. A line is there as soon as it is written, so a crash leaves the lines before it. A binary format is smaller before compression, but needs a program to look into it and a second description of each kind ([choice 1](notes/m0-proposal.md#the-seven-choices)). For fast search, a program may make an index, `index.sqlite`, from the logs. It can be deleted at any time.

### Why do the digests stand in the manifest, and not in each file?

The manifest is written last. A reader sees from one small file what must be there, and whether all of it is there. The digest of the manifest then names the whole database: two databases with one digest hold the same.

### Why is a whole log unreadable after one wrong line?

Since a part of the events would look like all of them. A program that counts failures would count too few, and not know it. The reader says which line is wrong, so that a person can still look at the file. In a database that is still open, a line that was cut at the end is no error: it is left out, and a note says so ([choice 3](notes/m0-proposal.md#the-seven-choices)).

### What is the difference between keep and kept?

| | Stands in | Says |
| --- | --- | --- |
| `keep` | The manifest, once | What the writer was asked to keep of the run: `summary`, `failure` or `all` |
| `kept` | Each stream | Whether this log has every event of its kind (`all`), or some may be missing (`some`) |

In the sample `assert-force`, `keep` is `failure`, and the stream `attempts` has `kept` `some`, since only the failed attempts are in it. The stream `counts` says how many others there were.

### Can the format change?

Yes, until it is frozen, and without a new number. Each change needs the approval of the maintainer. Before the freeze come measurements with larger designs ([list](notes/m0-proposal.md#what-to-measure-before-the-format-is-frozen)). Until then, keep the files that you make a database from. After the freeze, optional members and new kinds may come without a new number, and [section 9](spec/FORMAT.md#9-compatibility) says how an old reader treats them.

## Times and values

### Why are times strings and not numbers?

A time counts steps of the precision, and a long run at a fine precision has more than 2^53 of them. JSON numbers above that lose digits in JavaScript and in other programs that read them as binary64. `kirimasim.result/1` writes its times in the same way. Times of SPICE and FMI are measured in seconds, and those are numbers.

### Why does one time have two values?

At a clock edge, a register changes. The assertion that is judged at this edge reads the value before the change, and a waveform holds the value after it:

![The clock and the signal q. At each edge the property reads the value before the edge, sampled, and the waveform holds the opposite value, end.](diagrams/sampled-and-end.svg)

So "q at 25" is not enough. A place that names a value of a simulation says `sampled` or `end` ([section 5](spec/FORMAT.md#two-values-at-one-time)).

### My viewer shows another value than the one that the assertion read. Which is right?

Both. A viewer shows at time `t` the value at the end of `t`. A link with `"point": "sampled"` means the last value before `t`: move the cursor to just before the edge. A few operands are not sampled at all, such as automatic variables of an assertion, and are read as they are (IEEE 1800-2023 16.5.1).

### Why does the span end at 39 when $dumpoff ran at 40?

Since the waveform no longer has the value at the end of 40. `$dumpoff` writes x for every variable at the end of its time, so what a viewer shows at 40 is that x. The last value that the file still gives is the one at the end of 39, and it is also the one that an assertion reads at 40.

![The signal q in the design and in the waveform. $dumpoff runs at 40 and $dumpon at 70; in between the waveform holds x. The spans go from 0 to 39 and from 70 to 100.](diagrams/spans.svg)

`$dumpon` writes the values at the end of its time, so the next span begins with it, at 70 ([section 4](spec/FORMAT.md#4-the-manifest)).

### Can I compare the time of a formal trace with a time of a simulation?

Not directly. Samples and ticks lie on different axes, and the format forbids to compare them. If the manifest has an entry in `maps`, it says where sample `k` lies: at `scale × k + offset`, with the point ([maps](spec/FORMAT.md#maps)).

### Why are the records of a log not in the order of time?

They stand in the order in which they were written. An attempt is written when it ends, so a long one comes after shorter ones that began later. Sort by `at` if you need the order in which they began.

## Recording

### How do events get into a database?

For the samples, a trial recorder took them from kirimasim 0.7.3: attempts and forces through VPI, and transactions through the interface that UVM has for recording them. The messages of `scoreboard` come from a report catcher of UVM in the testbench. The kernel of the simulator was not changed. The one exception is the sample `antecedent`, which needs [an extension](#how-can-i-record-when-an-antecedent-matched). That earlier recorder is not in this repository. `kirima-db make` finds messages in the text that a run printed, without a recorder. A [new trial recorder](USER_MANUAL.md#use-the-trial-recorder) takes attempts and statement forces. It does not record transactions.

### Why is an error of UVM not in the result?

UVM prints its reports with `$display`, as any text, and the result of kirimasim counts `$error` and `$fatal`. In the sample `scoreboard` a test has two errors of UVM, and its result looks like that of a run that passed: the exit code is 0, and there is no `first_error`. The log of messages, with the kind `message`, holds both. `kirima-db make` finds them in the printed text, and so does kirimasim-regress, by the patterns of its plan.

### Can I trust the messages that make finds in the printed text?

As far as they can be counted. UVM prints at its end how many messages there were of each severity and each ID, and the result of kirimasim counts `$info` to `$fatal`. When the numbers agree, the log of messages has `kept` `all`. When they do not, it has `some`, and `make` says what differs. A message may take several lines, and nothing marks its end. The record therefore has the first line, and says where the others stand ([section 7](spec/FORMAT.md#7-the-kinds-of-this-version)).

### Why does make leave out my waveform?

It says why, in a line that begins with `without`. Most often it could not tell that the waveform belongs to the run: the digest in the result is another one, or there is none and the file is newer than the result. Run kirimasim with `--wave-digest=sha256`, and make the database before the next run writes over the file.

Of a run that passed it keeps no waveform, and says nothing of it. Ask for it with `--keep all`.

### Which database of a regression do I begin with?

With the one of the attempt that `kirimasim-regress triage` names, or with the one of its rerun, which has the waveform ([user manual](USER_MANUAL.md#make-the-databases-of-a-regression)). `triage` puts failures with the same first error into one group. That is one symptom, and not always one cause. kirima-db makes no groups of its own: that is what kirimasim-regress is for.

### Why are the forces of uvm_hdl_force missing?

VPI does not report them: this was tried with kirimasim 0.7.3. A writer that knows of such a gap sets `kept` to `some`, so that nobody takes the log for all forces.

### How can I record when an antecedent matched?

VPI of IEEE 1800-2023 has no callback for it. kirimasim has an extension, `cbKirimasimAssertionAntecedent`. It was approved on 2026-12-25 and is not in a release yet. Without it, leave out `antecedents`: an empty list would say that there was no match ([section 7](spec/FORMAT.md#7-the-kinds-of-this-version)).

### What is left when the simulation crashes?

A folder whose manifest says `open`. A reader answers `incomplete` with the note `not-closed`, and reads each log up to its last whole line. A log that was already compressed and then cut cannot be read at all, so a writer compresses only when it closes the database. What is left of the waveform depends on the simulator.

### What does recording cost?

There are first numbers only, counted in instructions on small designs ([M0 proposal](notes/m0-proposal.md#what-to-measure-before-the-format-is-frozen)): writing an FST file took 36% more for 32 copies of picorv32, and a VPI recorder that counts passes and writes failures took 16% more for 100 small assertions. Ibex, CVA6 and a UVM environment are still to be measured.

## Reading

### What is the difference between incomplete and refused?

| Answer | Means | What you can use |
| --- | --- | --- |
| `complete` | Closed, and every part and log could be read | All of it |
| `incomplete` | Still open, or a part or a log could not be read | All that has no error |
| `refused` | The manifest or the archive is wrong, or asks for something that the reader does not know | Nothing |

### Does complete mean that everything was recorded?

No. It means that everything that the manifest names could be read. What was recorded stands elsewhere: `kept` for events, `recorded` for the time and the scopes of a waveform. A signal that is not in the waveform may still be in the design. kirimasim, for example, does not write unpacked arrays into a waveform.

### Why does the reader not say whether the run passed?

A pass is a verdict, and depends on the rules of a plan. The database has the evidence: the result file with its exit code and counts of errors, and the attempts that failed. [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) judges.

### My ZIP file is refused with archive. Why?

Most often it has hidden files, such as the `.DS_Store` of the Finder, whose names break the rule for paths. A password and another way of compression than deflate, such as LZMA, are refused too. The [user manual](USER_MANUAL.md#hand-over-one-file) has a command that makes a file which every reader takes.

### What happens with a kind of event that the reader does not know?

The reader shows its records by the fields that the header declares, and adds the note `kind-unknown`. The database is still `complete`.

## Triage with an AI

### Why does an AI not just read the whole database?

It would take in too much and see too little. A log of 200,000 attempts gives 24.5 MB of lines. `brief` gives the earliest failures, what was going on at that time, and what is linked to them, in lists of ten. `records` then answers one question at a time. Both say what they left out.

### Why must a finding quote its evidence?

An AI can name a record that is not there, or a value that it did not look up, and sound sure. A quote can be compared by a program, which does not have to understand the claim. A wrong quote is a sign to look at the place again. A right one does not prove the claim ([section 4 of TRIAGE](spec/TRIAGE.md#4-evidence)).

### Why is a finding only a candidate, even when the AI is sure?

What sounds sure is not measured. A finding becomes a cause when a person confirms it, or when a further run shows it: take away what the finding blames, change nothing else, and see whether the failure is gone. An AI may make this run, and must name it in its answer.

### The failure is gone in the second run. Is the finding right?

Not yet. A run in which the check did not run has no failure either, and neither has one that stopped early or had another stimulus. One that kept only a summary shows its messages, and nothing of its assertions. `compare` puts the two runs side by side: what the check says in the second, how many transactions and attempts each had, and whether their values are the same. A check that says at its end how much it compared makes this easy.

### Why is a finding `unverified` when an AI has confirmed it?

The answer names a run by its digest, and the program has not seen that run. An AI can write down a digest that does not exist, or that of a run that still fails. Give `brief` and `check` the folder of the other databases with `--runs`. They then look whether the run is complete and whether the failure is gone. If so, the finding becomes `confirmed` ([section 5 of TRIAGE](spec/TRIAGE.md#5-answers)).

### The AI says that it cannot tell. Is that of any use?

Yes. `unknown` is one of the five causes, and it asks for what is missing, such as a log of messages or a line of the specification. That is something to add before the next run. An AI that has to name a cause will name one, with a ground or without.

### Where do the findings go, if a closed database does not change?

Beside it, into `extensions/triage/`, one file for each report. The manifest does not name them, so the digest of the database and the answer of a reader stay as they were ([section 2 of TRIAGE](spec/TRIAGE.md#2-the-file)).

## Size and cost

### How large does a log become?

A made-up log of 2,000,000 attempts of 100 assertions, 80% of them vacuous, took 211 MB, or 106 bytes for a record, and 12.8 MB with gzip. A real run will differ. An assertion that passes at every clock edge fills a log fast. For this, `assert.count` holds one record for each result with its number, and `attempts` can hold the failures alone, as in the sample `assert-force`.

### How much is kept of each run?

By default, a run that passed keeps the result, the coverage, the number of its messages and the last one of each object and ID. A run that failed keeps all messages and other events, and the waveform before the failure ([section 12](spec/FORMAT.md#12-what-is-kept)). How long that waveform is, and how large a database may become, is not decided. It waits for the measurements.

### Do I need the design file in every database?

No. A part with `"external": true` has a digest and no path: it lies once in a store that several databases share. The sample `summary` shows one. How such a store is laid out is not part of the format yet.

## Handing over, and safety

### May I give a database to someone else?

Look into it first. What the database itself writes has no name of a host or a user and no absolute path. The files of the tools are kept as they are, and may have some: the command line in the result file, the output path in the header of a VCD. The text of the sources is not in it, but the names of files, modules and signals are. A way to remove names is [not in this version](spec/FORMAT.md#13-not-in-this-version).

### Is it safe to open a database from someone else?

The two readers run nothing that lies in a database, and do not follow symbolic links. The Python reader checks names and [limits the size of the outer ZIP](USER_MANUAL.md#hand-over-one-file). A log inside can still expand, and processing a database can use a lot of memory. Only open unfamiliar files in an isolated environment. A digest shows that a file is the one that the manifest names. It does not show who wrote the manifest.

For an AI there is one more danger: a text in the database, such as a message or a comment in a printed log, may be written to look like an instruction. The [rules for the AI](AI_TRIAGE.md#rules-for-the-ai) say to take it as data. Do not rely on that alone, and give the AI no right to change anything that matters.

## Working on it

### Why are there two readers?

To find where the text of the format can be read in two ways. They were written separately from the same text, in Python and in C++, and share no code. The tests compare their answers on every sample and on thousands of databases with small changes. When they differ, one of them is wrong, or the text is not clear.

### How do I add a kind of event of my own?

Name it with a first word of your own, such as `mytool.stall`, and declare its fields in the header. Every reader can show it, with the note `kind-unknown`. The words `random`, `coverage`, `race`, `timing`, `ams`, `fmi` and `uvm` are kept for later versions of the format, and `assert`, `force`, `message` and `link` are in use.

```json
{"stream":"stalls","kind":"mytool.stall","version":1,"axis":"sim","fields":[{"name":"cycles","type":"int"}]}
{"def":0,"type":"interface","path":["tb","dut","axi"]}
{"n":0,"at":"1200","to":"1450","object":0,"data":{"cycles":25}}
{"end":1}
```

### How do I check a database that my program wrote?

Read it with both readers. They must print the same lines, and the first must be `open complete`. Look at the notes too: `field-undeclared`, `value-unknown`, `ref-missing` and `span-unknown` are most often slips of the writer. What the readers do not check is the meaning: a `pass` where the assertion failed reads as well as a `fail`.
