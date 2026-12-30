# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Score a reviewed CSV from the blind trial in docs/notes/triage-trial-proposal.md.

One row per answer, after independent review. Columns in order:
case,repeat,condition,expected,cause,found,confirmed,seconds,tokens

case is an opaque ID. repeat starts at 1. condition is A, B, C or D. expected
and cause are the reference and reported categories of TRIAGE section 3.
Use unknown as the reference for an insufficient-evidence control. found is 1
only if the first finding identified the actual fault, 0 for a miss or control.
confirmed is 1 only if a separate check confirmed that finding, otherwise 0.
Use elapsed seconds and total tokens for the whole session. Use a separate
sheet per model and budget. Never supply the sheet to a participant.
"""
import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass

HEADER = "case,repeat,condition,expected,cause,found,confirmed,seconds,tokens".split(",")
CONDITIONS = "ABCD"
CAUSES = ("design", "testbench", "setup", "tool", "unknown")


@dataclass(frozen=True)
class Review:
    expected: str
    cause: str
    found: bool
    confirmed: bool
    seconds: float
    tokens: int


def trials(file):
    rows = csv.reader(file, strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("expected " + ",".join(HEADER))
    pairs, answers = defaultdict(dict), {}
    for row in rows:
        try:
            case, repeat, condition, expected, cause, found, confirmed, seconds, tokens = row
            repeat, seconds, tokens = int(repeat), float(seconds), int(tokens)
            if not case.strip() or repeat < 1 or len(condition) != 1 or condition not in CONDITIONS:
                raise ValueError("expected a case, a positive repeat and condition A, B, C or D")
            if expected not in CAUSES or cause not in CAUSES or expected != answers.setdefault(case, expected):
                raise ValueError("invalid category or conflicting reference")
            if found not in ("0", "1") or confirmed not in ("0", "1"):
                raise ValueError("found and confirmed must be 0 or 1")
            if found == "1" and (cause != expected or expected == "unknown"):
                raise ValueError("a hit must name the right known cause")
            if not math.isfinite(seconds) or seconds < 0 or tokens < 0:
                raise ValueError("invalid time or token count")
            group = pairs[case, repeat]
            if condition in group:
                raise ValueError("duplicate condition")
            group[condition] = Review(expected, cause, found == "1", confirmed == "1", seconds, tokens)
        except ValueError as why:
            raise ValueError(f"row {rows.line_num}: {why}") from None
    if not pairs or any(len(group) != len(CONDITIONS) for group in pairs.values()):
        raise ValueError("each case and repeat needs all four conditions")
    if len(pairs) != len(answers) * max(repeat for case, repeat in pairs):
        raise ValueError("each case needs the same repeats starting at 1")
    return pairs


def rate(count, total):
    return {"count": count, "total": total, "rate": count / total if total else None}


def scores(rows):
    faults = [r for r in rows if r.expected != "unknown"]
    controls = [r for r in rows if r.expected == "unknown"]
    return {"identified": rate(sum(r.found for r in faults), len(faults)),
            "category": rate(sum(r.cause == r.expected for r in faults), len(faults)),
            "wrong_confirmations": rate(sum(r.confirmed and not r.found for r in rows), sum(r.confirmed for r in rows)),
            "correct_unknown": rate(sum(r.cause == "unknown" for r in controls), len(controls)),
            "median_seconds": statistics.median(r.seconds for r in rows),
            "median_tokens": statistics.median(r.tokens for r in rows)}


def score(file):
    pairs = trials(file)
    return {"cases": len({case for case, repeat in pairs}), "trials_per_condition": len(pairs),
            "conditions": {letter: scores([pair[letter] for pair in pairs.values()]) for letter in CONDITIONS}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv")
    try:
        with open(parser.parse_args().csv, encoding="utf-8-sig", newline="") as file:
            print(json.dumps(score(file), indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error, OverflowError) as why:
        print(f"cannot score the trial: {why}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
