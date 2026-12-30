# M1c proposal, 2026-12-30

[日本語](m1c-proposal.ja.md) · The English version takes precedence.

## What the trials showed

The [M1 proposal](m1-proposal.md) leaves formal verification to M1c. I read the rules for formal checks in kirimasim-regress (`33024fa`) and the writer in kirimasim-uvm-template (`acbef59`). A trace starts at the output directory of the attempt. The manifest may be further down.

I ran the shift example of kirimasim-formal-native (`c78342e`) and replayed its five samples with kirimasim (`b6266ce0e`). The witness was at sample 4. The reg1 example of kirimasim-formal (`38d1670`) gave a VCD with the witness at sample 0. The first report holds the trace itself. The second names a file.

I ran the example of kirimasim-unr (`c74abff`) twice. Both runs reached state_10. For state_11 the search to depth 3 gave `INCONCLUSIVE`. The plan with induction and a certificate gave `UNREACHABLE` and `CERTIFICATE_CHECKED`. Both exports said `unreached`. The baseline was not rerun. The second result was withheld from review.

## Choices and proposed steps

1. Add `kirima-db formal <name>.ksdb --report <file>`. Keep the original `kirimasim-regress.formal/1` and show its checks in `brief`, including the bound. Extending `regress` alone would leave out independent runs. Accept a folder or `--one-file` as for `make`.
2. Also read `kirimasim-formal/1`. Keep named traces under the report directory or an explicit `--root`. Link them to checks. Allow `--trace CHECK FILE` for a separately exported witness and `--map CHECK SCALE OFFSET POINT` for its timing. Use the known conventions of a matching InFormal trace and UNR replay. Leave other timing unknown unless supplied. A single fixed map would read some signals on the wrong side of the edge.
3. Accept `--unr <folder>` for a complete analysis. Keep both reports, the manifest, replay and proof evidence. Check the digests of the files taken. Copying the whole directory would include source files and scripts. Show the original verdict and reason. Never run a replay or decide an exclusion.

## Format and checks still to make

No change to [FORMAT](../spec/FORMAT.md) or [TRIAGE](../spec/TRIAGE.md). Use the existing parts, links, axes and maps. No new dependency.

Import is not confirmed. Compare the original bytes with the parts, open the folders with both readers, and check the value at a witness. Test broken paths, changed evidence and a missing depth. A violated assertion is not confirmed by these trials. Run a design that fails one.
