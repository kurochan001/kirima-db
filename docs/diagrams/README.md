# Figures

[日本語](README.ja.md) · [Guide to the documents](../README.md)

The SVG files are the sources: edit them directly. Each has its own styles and a white background, and needs no font or script from outside. Keep `X.svg` and `X.ja.svg` in step, with the same boxes, arrows and numbers, and correct the `desc` and the alternative text in the documents along with the figure.

| Figure | Shows | Used in |
| --- | --- | --- |
| [overview](overview.svg) | What goes into a run database, and what it can answer | [README](../../README.md) |
| [force-and-failure](force-and-failure.svg) | Two failed attempts and the force that was held, from the sample `assert-force` | [README](../../README.md), [user manual](../USER_MANUAL.md#follow-a-failure) |
| [ai-triage](ai-triage.svg) | The five steps from a failed run to a confirmed cause | [README](../../README.md), [triage with an AI](../AI_TRIAGE.md#in-five-steps) |
| [manifest-map](manifest-map.svg) | What the members of a manifest name | [Format, section 4](../spec/FORMAT.md#4-the-manifest) |
| [from-files](from-files.svg) | What `kirima-db make` takes, how it is checked, and what becomes of it | [User manual](../USER_MANUAL.md#what-goes-in), [M1 proposal](../notes/m1-proposal.md#m1a-one-run-of-kirimasim) |
| [regression](regression.svg) | The databases of a regression, and which of them to begin with | [User manual](../USER_MANUAL.md#make-the-databases-of-a-regression) |
| [writer-steps](writer-steps.svg) | The five steps from open to closed | [Format, section 4](../spec/FORMAT.md#4-the-manifest), [user manual](../USER_MANUAL.md#write-a-small-database) |
| [spans](spans.svg) | What a waveform with a pause holds, from the sample `paused` | [Format, section 4](../spec/FORMAT.md#4-the-manifest), [FAQ](../FAQ.md#why-does-the-span-end-at-39-when-dumpoff-ran-at-40) |
| [sampled-and-end](sampled-and-end.svg) | The two values of a signal at a clock edge, from the sample `sampled` | [Format, section 5](../spec/FORMAT.md#two-values-at-one-time), [FAQ](../FAQ.md#why-does-one-time-have-two-values) |
| [maps](maps.svg) | Where a sample of formal verification lies in two waveforms | [Format, section 5](../spec/FORMAT.md#maps) |
| [log-lines](log-lines.svg) | The four kinds of line in a log | [Format, section 6](../spec/FORMAT.md#6-logs) |
| [record-times](record-times.svg) | `at`, `to` and `told` of four records | [Format, section 6](../spec/FORMAT.md#6-logs) |
| [antecedents](antecedents.svg) | An attempt whose antecedent matched twice, from the sample `antecedent` | [Format, section 7](../spec/FORMAT.md#7-the-kinds-of-this-version) |
| [links](links.svg) | The four links of the sample `assert-force` | [Format, section 8](../spec/FORMAT.md#8-links) |
| [reader-answers](reader-answers.svg) | How a reader comes to `complete`, `incomplete` or `refused` | [Format, section 10](../spec/FORMAT.md#10-what-a-reader-says) |

The timing diagrams are drawn from the waveforms and logs of the samples. When a sample changes, draw them again.
