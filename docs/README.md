# Guide to the documents

[README of the project](../README.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds. · [日本語](README.ja.md)

[Open-source tools and approved uses](OPEN_SOURCE_TOOLS.md)

Choose by what you want to know. Where a document and the [format](spec/FORMAT.md) differ, the format holds.

| You want to know | Read first | Then |
| --- | --- | --- |
| What a run database is, and what it is good for | [README](../README.md) | [FAQ: what it adds to a waveform](FAQ.md#what-does-a-run-database-add-to-a-waveform) |
| How to make one from a run | [User manual: make a database of a run](USER_MANUAL.md#make-a-database-of-a-run) | [FAQ: the messages that make finds](FAQ.md#can-i-trust-the-messages-that-make-finds-in-the-printed-text) |
| How to make those of a regression | [User manual: make the databases of a regression](USER_MANUAL.md#make-the-databases-of-a-regression) | [FAQ: which one to begin with](FAQ.md#which-database-of-a-regression-do-i-begin-with) |
| How to read one | [User manual: read a database](USER_MANUAL.md#read-a-database) | [Follow a failure](USER_MANUAL.md#follow-a-failure) |
| How an AI finds the cause of a failure | [Triage with an AI](AI_TRIAGE.md) | [TRIAGE: the report](spec/TRIAGE.md) |
| How to read one from a program | [User manual: read it from your own program](USER_MANUAL.md#read-it-from-your-own-program) | [Format](spec/FORMAT.md) |
| How to write one | [User manual: write a small database](USER_MANUAL.md#write-a-small-database) | [Format, sections 4 and 6](spec/FORMAT.md#4-the-manifest) |
| What a code of the reader means | [Format, section 10](spec/FORMAT.md#10-what-a-reader-says) | [User manual: when something is wrong](USER_MANUAL.md#when-something-is-wrong), and the [sample](../samples/README.md#bad) with that code |
| Why one time has two values | [Format, section 5](spec/FORMAT.md#two-values-at-one-time) | [FAQ: times and values](FAQ.md#times-and-values) |
| What a word means | [Glossary](GLOSSARY.md) | |
| Why the format is as it is | [M0 proposal: the seven choices](notes/m0-proposal.md#the-seven-choices) | [Review: six questions](notes/review-2026-12-25.md#six-questions-and-their-answers), and [FAQ: the format](FAQ.md#the-format) |
| What comes next | [M1 proposal: formal verification](notes/m1-proposal.md#m1c-formal-verification-and-kirimasim-unr) | [M0 proposal: what to measure](notes/m0-proposal.md#what-to-measure-before-the-format-is-frozen) before the format is frozen |

## The documents

- [Format](spec/FORMAT.md): the rules. It is approved and not frozen.
- [User manual](USER_MANUAL.md): how to make, read, write, pack and check a database.
- [Triage with an AI](AI_TRIAGE.md): the steps from a failed run to a confirmed cause, and the rules for the AI.
- [Report of triage](spec/TRIAGE.md): what a report holds, and what the check says of it. It is approved and not frozen.
- [FAQ](FAQ.md) and [glossary](GLOSSARY.md): questions with answers, and the words.
- [Samples](../samples/README.md): what each of the small databases shows.
- [Figures](diagrams/README.md): the SVG files and where they are used.
- [Contributing](../CONTRIBUTING.md) and [AGENTS](../AGENTS.md): the rules for who changes this repository.

## Notes

The files in `notes/` are proposals and records with a date. They are not changed to follow later work.

- [M0 proposal](notes/m0-proposal.md): the seven choices of the format, what was tried, and what to measure before the freeze.
- [Review of 2026-12-25](notes/review-2026-12-25.md): what was found and corrected, and six questions about the format with their answers.
- [Triage by an AI, 2026-12-26](notes/ai-triage-2026-12-26.md): what was missing, what was added, what was left out, and four questions.
- [Review of 2026-12-26](notes/review-2026-12-26.md): twelve faults that another AI found, ten points that changed for them, and what was taken in of its proposals.
- [M1 proposal](notes/m1-proposal.md): how databases come from files that exist today, what was tried, eight choices, and four points of the format.
- [M1a, 2026-12-26](notes/m1a-2026-12-26.md): `kirima-db make`, what it was tried with, and what was decided on the way.
- [M1b, 2026-12-26](notes/m1b-2026-12-26.md): the same for `kirima-db regress`.
