# Approved open-source tools and uses for kirima-db

[日本語](OPEN_SOURCE_TOOLS.ja.md) · [README](../README.md) · [AI policy](../AI_POLICY.md)

A database stores evidence for a particular run. Trace a claim to the original attempt and its artifacts. Leave an unsupported diagnosis unconfirmed.

The table distinguishes minimum requirements (≥), pinned versions and examples of tested configurations. Use each tool only for the purpose shown.

| Tool | Approved use | Conditions and limits | Evidence |
| --- | --- | --- | --- |
| kirimasim | Collect files from one run with `kirima-db make`. | Preserve source locations and run identifiers. Versions 0.7.4 and 0.7.5 are examples of tested inputs. | [README](../README.md) |
| kirimasim-regress | Import each attempt with `kirima-db regress`. | Keep the original verdict and distinguish retries. Revision `33024fa` is an integration example. | [User manual](USER_MANUAL.md) · [README](../README.md) |
| kirimasim-regress, kirimasim-formal, kirimasim-unr | Import supported checks, counterexamples and reachability results. | Keep the producer and evidence with each record. Importing a result does not prove it. | [User manual](USER_MANUAL.md) · [Triage](AI_TRIAGE.md) |
| Python ≥ 3.12, unittest, Ruff, Clang | Test the readers, examples and reports and check source quality. | Check against the format specification and keep test data separate from real runs. | [Format](spec/FORMAT.md) · [local_ci.py](../tools/local_ci.py) |

## Other uses and source access

For an unlisted tool or a different use, [ask the maintainers](https://github.com/kurochan001/kirima-db/issues/new/choose) first. Include the name, version, purpose and proposed evidence. Prior use in CI does not qualify a result as an expected value.

Running a tool grants no permission to inspect or port its source. Do not read GPL, LGPL or EUPL source under any version. Follow the [commercial EDA restrictions and approval process](../AI_POLICY.md).
