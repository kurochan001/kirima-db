# M2a proposal for a trial recorder, 2026-12-30

[日本語](m2a-proposal.ja.md) · The English version takes precedence.

## What was tried

I compiled a small VPI library against the headers of kirimasim (`b6266ce0e`). I read its `docs/spec/VPI_SPEC.md` and used the callbacks for assertions, force and release. My example had a clock edge every ten ticks. A request at 5 needed an acknowledgement at 15. The attempt failed. VPI reported the force at 7 and the release at 17. Another attempt succeeded at 25. The last was pending when the run ended at 30. This was a run of kirimasim 0.7.5, with no change to its kernel.

## Choice and order

I recommend a small optional C++20 library compiled by its user and loaded by the simulator. A program reading a waveform alone cannot tell who forced a value or which attempts started. Changing the kernel would require another project. The database command must never load the library.

1. Record callbacks for concurrent assertions and statement forces of whole signals, including release. Use simple hierarchical names at first. Keep the output separate from the printed log. Use exclusive creation and a fresh run ID in a plusarg. Match that ID, precision and end tick to the result when `kirima-db make --events <file>` imports the events. Stop the import on a mismatch or a cut file.
2. Keep attempts and force intervals in a full or failure database, with `null` for an open end. In a summary count outcomes. Mark the streams `some`. Missing callbacks and unsupported names must never imply complete observation. Leave sampled signal values to the waveform.
3. Measure on more designs before extending this to selected bits, callbacks for antecedents, UVM transactions or scoreboard comparisons. Decide these in further proposals.

## Format and open checks

No change to [FORMAT](../spec/FORMAT.md), TRIAGE or the Python dependencies. Use `assert.attempt`, `assert.count` and `force`. The recorder file is a temporary input for this experiment.

Performance, escaped names, attempts killed by controls and forces through UVM are not confirmed. Compare callback counts and simulator results with and without the library. Check the small example first with both readers. Do not infer a cause from two intervals overlapping.
