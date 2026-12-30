# Results on formal runs and UVM, 2026-12-30

[日本語](m1-integration-2026-12-30.ja.md) · The English version takes precedence.

## Formal verification

I imported the runs in the [M1c proposal](m1c-proposal.md) and two more reports. For the latter, I wrote an assertion that contradicts a register assignment. Both checkers reported `FAILED` at sample 1. For the InFormal trace that meant the end of tick 10, where `q` changed from 0 to 1. For the native shift replay, sample 4 was at tick 45000 of a 1 ps waveform. The register held `1011` there.

For UNR, `brief` showed the same bounded search result and different final decisions in the two analyses. Both readers agreed on the databases. The two replays that included the hit were linked to the result. The shorter replays stopped before it. At tick 25 of one full replay, `hi` was 1 before the edge and 0 after it. The map says `sampled`.

## Regressions

The smoke tests came from kirimasim-uvm-template (`acbef59`), with kirimasim-regress (`33024fa`) and kirimasim 0.7.5 (`b6266ce0e`). I used Accellera UVM 2020.3.2 and the compatible mode of Kirima UVM 2020.3.2-1 (`7260efe`). I ran `scripts/dv.py regress` with the smoke tag, two jobs and `--wave-rerun`. I ran the coverage merge and summary steps separately where a tool needed the matching Git checkout. No changes to those repositories were needed.

| Design and library | First attempts | Failed | Reruns with waves | Databases |
| --- | ---: | ---: | ---: | ---: |
| Original, Accellera | 11 | 0 | 0 | 11 |
| Original, Kirima | 11 | 0 | 0 | 11 |
| One planted fault, Accellera | 11 | 9 | 9 | 20 |

Both original runs covered 411 of 721 bins and 85 of 231 covers. For the last row I applied `crc_lost_term.patch` to a separate copy and added `--wave-digest=sha256` to its wave runs. All nine reruns failed again. Their nine digests matched. With a changed copy of one waveform, `make` returned 1, kept the log and left out the waveform.

I ran `kirima-db regress` with `--log out/run.log`. Both readers opened all 42 databases completely and printed the same lines, after unpacking the single files. All 42 held the scoreboard summary. For the nine wave runs I compared each with the original test and seed. `compare` marked 12 groups of failures as gone across the nine comparisons. These were symptoms of one fault.

## Not confirmed

I did not run a nightly regression, the fix mode or a blind trial. Run the full test plan under each library to check beyond smoke. The [trial proposal](triage-trial-proposal.md) says how to measure the effect on triage. No design, waveform or private run report is in this note.
