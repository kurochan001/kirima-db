# Proposal for handling one-file databases, 2026-12-30

[日本語](archive-proposal.ja.md) · The English version takes precedence.

## What was tried

I counted the files and their sizes in the [42 databases of UVM and one of UNR](m1-integration-2026-12-30.md). The largest count was 33. The largest sum of sizes was 3,301,873 bytes. The largest manifest was 13,149 bytes. The current Python reader checks names and compression methods, then unpacks without a size limit. The C++ reader opens folders only.

## Choice

I recommend limits on automatic packing and unpacking. Allow 4,096 entries, 4 GiB of uncompressed files together and 16 MiB for the manifest. This leaves room for several large parts. A waveform taken by `make` can already reach 1 GiB. A limit on the compression ratio would penalize a repetitive trace. Leaving the present behavior in place would give the sender control of the temporary space used for files.

Check the directory first and the byte counts as files are written. Bound the directory read as well. Require the manifest first among files. Keep the existing `archive` refusal. A writer must tell the caller to use a folder if its output exceeds a limit. A regression can use a folder for such an attempt.

## Format and limits of the check

These are operating limits of the Python tools. No change to [FORMAT](../spec/FORMAT.md), TRIAGE or the folder form. The limits cover the outer ZIP. They give no bound on the cost of parsing a part or reading a gzip log.

The thresholds on a large nightly regression are not confirmed. Count entries and bytes on such a run before changing them. Test the boundaries with smaller limits and check that the temporary folder goes away after a refusal.
