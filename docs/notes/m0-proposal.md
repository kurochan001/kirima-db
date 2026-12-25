# M0 proposal: the format of the run database

[日本語](m0-proposal.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Status: approved on 2026-12-25 by the maintainer, with the recommended answer to each of the seven choices. [FORMAT](../spec/FORMAT.md) holds the rules. The format is not frozen: this text lists what to measure before that.

## What is decided

The maintainer decided on 2026-12-25:

- kirima-db is a new repository, private for now. It holds the format, its samples, and later the programs that write and read it.
- A run database holds the waveform as the FST file that kirimasim writes, and adds events and links. It is not another waveform format.
- Its name ends in `.ksdb`.
- By default, a run that passed keeps a summary, and a run that failed keeps the waveform before the failure and all events.

## The seven choices

| No. | Choice | Chosen | The other way |
| --- | --- | --- | --- |
| 1 | How events are stored | JSON Lines, compressed when closed | A binary format. Smaller before compression, but needs a tool to look into, and a second description of each kind |
| 2 | Where the digests stand | In the manifest, which is written last | In each file. A reader would have to open every file to see whether the set is whole |
| 3 | What an error in a log does | The whole log is unreadable | The records before the error are given. A caller could miss that some are gone |
| 4 | Times of simulation | Strings of digits, as in `kirimasim.result/1` | JSON integers. JavaScript loses digits above 2^53 |
| 5 | The one-file form | ZIP, which Python reads with its standard library | tar with gzip. Reading one part means unpacking those before it |
| 6 | Which value a time means | A time of simulation that names a value says `sampled` or `end` | The value at the end, always. A reader would then show the wrong value next to the results of clocked assertions |
| 7 | The licence | Apache-2.0 WITH LLVM-exception, as in the sister projects | |

## What was tried

On 2026-12-25, on a virtual machine with two cores (Ubuntu 24.04.5, GCC 13.3):

- Two readers, one in Python and one in C++, give the same answers on all samples, and on 30,000 databases with small changes to their text or values.
- `samples/good/assert-force.ksdb` and `uvm.ksdb` hold what kirimasim 0.7.3 (`98338a64`) and UVM 2020.3.1 gave, recorded through VPI and through the interface of UVM, without a change to the kernel.
- In a run of kirimasim 0.7.3, all 18 passes of an assertion were at times where the FST file shows another value of the signal than the one that the property read. `sampled.ksdb` holds a smaller run of this, and an assertion that is told one clock late.
- A force of some bits has no full name in VPI. A recorder has to take the name of the signal and the range (`force-bits.ksdb`).
- A log of 2,000,000 attempts of assertions took 150 MB, and 6.5 MB with gzip. It was in the form of the trial recorder, whose lines are close to those of the format but not the same.

## What to measure before the format is frozen

- The size of an FST file and the time to write it, for Ibex, CVA6 and a UVM environment. In a trial with 32 copies of picorv32, writing FST took 36% more instructions.
- The time to write and to index the logs of these runs.
- What a run costs with a recorder and without one. For 100 small assertions, a VPI recorder that counts passes and writes failures took 16% more instructions.

From these come the length of the waveform and the largest size that `failure` keeps.

## Not confirmed

- That one description of time serves SPICE and FMI. The samples of these axes are made up.
- That the names in an FST file always lead to one path of names. kirimasim's P13 is to write that rule.
- That the name kirima-db and the ending `.ksdb` are free everywhere. For the ending, a few searches and two lists of file name endings showed no other use.

## What comes next

M1 writes a run database from files that exist today: the result, the waveform, the coverage, the design, and the results of formal verification and of kirimasim-unr. It needs Python only, and no change to kirimasim. It gets a proposal of its own, with the rules for contributors.
