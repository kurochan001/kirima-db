# Proposal for a blind trial of triage, 2026-12-30

[日本語](triage-trial-proposal.ja.md) · The English version takes precedence.

## Evidence so far

I ran the smoke tests of kirimasim-uvm-template (`acbef59`) with a planted fault and kirimasim (`b6266ce0e`). A run with a waveform gave a scoreboard error at tick 595000. The simulator returned zero. The database found the message. With the original design the same test and seed passed. This checks the data available for a trial. It says nothing yet about what an AI finds.

## Choice

I recommend the [four conditions of the review](review-2026-12-26.md#how-to-measure-the-triage). A single comparison of two answers could confound the effect of the waveform with that of the guide. Use the same failing attempt with waves for all four, with the same sources. Give A its log, B the log and waveform, C the database and reader, D the database, commands and guide. Hold the model, prompt, limits and tools outside the four conditions constant.

Prepare independent sessions in random order. Show only the assigned files. Hide the key, patches, file history, earlier answers and revealing names in paths and arguments. Check every input before sharing it. Do not send anything to a service as part of preparing or scoring a trial.

## Measures

Record a case, a repeat number and the condition for every answer. Have a reviewer who cannot see the condition judge whether the first finding identifies the planted fault. Record its cause and whether a separate check confirmed it. Include controls with insufficient evidence, for which `unknown` is correct. Count a wrong confirmation even when the cause category was right. Compare time and token counts on the same cases.

I recommend a local scoring script for the reviewed rows. Refuse duplicates and incomplete sets. Leave a rate undefined when its denominator is zero. Keep the private key and the judgments outside the database. No change to FORMAT, TRIAGE, the installed command or the dependencies.

## Not confirmed

The effect of each condition is not confirmed. Run each case several times in fresh sessions that have never seen the answers. Include testbench faults and controls. The person or session preparing the cases cannot take this test blind.
