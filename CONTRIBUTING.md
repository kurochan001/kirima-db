# Contributing to kirima-db

[日本語](CONTRIBUTING.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

These rules follow [those of kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/blob/main/CONTRIBUTING.md), as the [M1 proposal](docs/notes/m1-proposal.md#rules-for-contributors-and-ci) says, which was approved on 2026-12-26. AI assistants follow [AGENTS.md](AGENTS.md) as well.

## What we accept for now

If you suspect a security vulnerability, follow the [private reporting instructions](SECURITY.md). Keep the details out of public issues.

kirima-db has no release yet. For now it accepts issues: bug reports, questions about the format, and proposals to change it. Pull requests are not accepted; collaborators push to `main`.

In an issue, do not paste the text, figures or example code of IEEE 1800 or IEEE 1800.2, code written by others, the output of a commercial simulator, or confidential information of an employer. A run database holds names and messages of a design, so attach only one whose design is yours to show. Cite clause numbers, describe things in your own words, and write your own small examples.

## Who decides

The maintainer decides on the format, the report of triage, the licence, these rules, each new dependency and the names of the commands. Work on any of them starts with a proposal.

## Proposals

- Each milestone, or each part of one, starts with a note `docs/notes/<name>-proposal.md` and its Japanese version.
- A proposal gives the choices, a recommended one, what was tried, what is not confirmed, and what it changes in the format.
- The implementation follows the approval, in later commits. A change to something approved is proposed in the same way.

## The format

- [FORMAT](docs/spec/FORMAT.md) and [TRIAGE](docs/spec/TRIAGE.md) hold, and not the programs. When a program and the text differ, find out which of them is wrong before you change either.
- A change of either text gets an ID, such as C1, in a proposal or a note, and waits for the maintainer.
- The two readers, `src/kirima_db/reader.py` and `tools/reader_cpp/ksdb_dump.cpp`, are written separately from the text. Neither is a translation of the other: a place that can be read in two ways would not come to light.
- A rule that changes needs both readers and a sample. Each code of FORMAT and of TRIAGE has one.
- `tools/make_samples.py` writes the lines that are expected from its own values, never from what a reader printed.

## Documents

- Every document is written in English, with a Japanese version beside it: `X.md` and `X.ja.md`, changed in the same commit. The English text is the main version. Each figure is `X.svg`, with `X.ja.svg`.
- Sentences are short and plain. Bold is not used.
- What was not checked is written as "not confirmed" (未確認), with a way to check it. Versions are those that were looked up. A report says what was run and what was not.
- What a document shows as the output of a command is what the command prints. The tests compare it.
- A note in `docs/notes/` has a date, and is not changed to follow later work.
- Before writing about another repository of the series, fetch it, read the file again, and name the commit.
- Public text names no private path, host or machine, no person other than by a GitHub account, and nothing about a workplace.

## Code

- Python 3.12 or later, and its standard library. pywellen is the one optional dependency, for the values of signals, and every other command works without it. The tools of development are in `requirements-dev.txt`. A new dependency waits for the maintainer.
- The second reader is C++20 and needs zlib.
- Each Python and C++ file starts with the two lines of the licence (`Copyright (c) 2026 The kirima-db Authors` and `SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception`).
- `kirima-db` runs nothing that lies in a database or that a run left. It changes none of the files that it reads, and writes over nothing.
- Tests use `unittest`. The checks before a push accept no skipped test.

## Clean room

- Do not read source code under the GPL, the LGPL or the EUPL, in any version: Icarus Verilog, Verilator and Surfer among others. Run those tools and read their documentation.
- Ideas may come from papers, official documentation, the discussion in issues, and notes written by people that contain no code. The note that uses an idea names where it came from.
- Do not copy the text, figures or example code of IEEE 1800 or IEEE 1800.2. Give clause numbers and your own words.
- Commercial simulators: never run one for this project, and never commit or post its output.

## Commits

- One purpose in a commit. Messages are in English, with a first line of at most 72 characters.
- A commit made with an AI tool carries the trailer `Assisted-by: <tool>:<model>`. It carries no `Co-Authored-By` for the tool, and no `Signed-off-by`: the project does not use the DCO.
- A commit whose content a person explicitly approved may carry `Approved-by: <name> <noreply address>`, and one that a person read before the push `Reviewed-by:` in the same way. Neither is ever inferred.

## Before a push

- `main` takes direct pushes. CI checks each of them on Linux, and `main` on macOS once a week and by hand.
- Set up once: `python3 -m venv .venv`, then `.venv/bin/python -m pip install -e . -r requirements-dev.txt`. The tests also need g++, clang++ and zlib. On Ubuntu they come with `sudo apt install g++ clang zlib1g-dev`.
- Before each push, fetch, and look whether `main` has new commits.
- Then run `.venv/bin/python tools/local_ci.py`. It runs the checks of CI and prints a summary. Push only when it passes. Run it as an ordinary user: one test is skipped for root, who may open every file.

## AI assistance and verification evidence

Follow the [AI policy](AI_POLICY.md). Record AI assistance with `Assisted-by: <tool>:<model and version>`. Do not credit AI as a co-author. Separate changes to existing test expectations from implementation.

### Use of commercial simulators and other commercial EDA tools

Commercial software licenses may restrict reverse engineering, use of a product to develop competing products, and publication of comparisons and evaluation results.

To avoid license violations, keep development independent and make verification reproducible, this project prohibits the following activities regardless of the license terms of any individual product.

- Running commercial simulators or other commercial electronic design automation (EDA) tools for the purpose of development, investigation, comparison, or verification within this project
- Comparing behavior, performance or results with those of these products
- Reverse engineering these products or investigating how they work internally
- Asking a third party to perform any of the above activities
- Using or posting output or diagnostics from these products

This prohibition also covers third-party results, anonymized excerpts and summaries. Sharing this material through file attachments or external links is also prohibited.

Base implementation and verification on published standards and specifications, minimal examples you create to reproduce the behavior, analytical solutions, independent reference models and [open-source tools approved by the project](docs/OPEN_SOURCE_TOOLS.md).

When reporting a problem, cite the relevant clause or specification section and provide your own minimal example.
