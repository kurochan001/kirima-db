# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Scoring the same set of blind trials in each condition."""
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import score_triage  # noqa: E402

HEADER = "case,repeat,condition,expected,cause,found,confirmed,seconds,tokens\n"
FAULT = ["design,design,1,1,3,200", "design,design,0,1,1,100", "design,testbench,0,0,1,400", "design,unknown,0,0,0,300"]


def sheet(repeat=1):
    return "".join(f"x,{repeat},{letter},{row}\n" for letter, row in zip("ABCD", FAULT))


class Score(unittest.TestCase):
    def test_all_conditions(self):
        controls = "".join(f"y,1,{letter},unknown,unknown,0,0,5,300\n" for letter in "ABCD")
        result = score_triage.score(io.StringIO(HEADER + sheet() + controls))
        self.assertEqual(result["cases"], 2)
        self.assertNotIn('"x"', json.dumps(result))
        a, b, c, d = result["conditions"].values()
        self.assertEqual(a["identified"], {"count": 1, "total": 1, "rate": 1})
        self.assertEqual(a["median_tokens"], 250)
        self.assertEqual(a["median_seconds"], 4)
        self.assertEqual(b["category"]["count"], 1)
        self.assertEqual(b["identified"]["count"], 0)
        self.assertEqual(b["wrong_confirmations"]["rate"], 1)
        self.assertIsNone(c["wrong_confirmations"]["rate"])
        self.assertEqual(d["correct_unknown"]["count"], 1)

    def test_repeated(self):
        result = score_triage.score(io.StringIO(HEADER + sheet(2) + sheet()))
        self.assertEqual(result["trials_per_condition"], 2)
        self.assertIsNone(result["conditions"]["A"]["correct_unknown"]["rate"])

    def test_missing_duplicate_or_invalid(self):
        for rows in ("", sheet(2), sheet() + sheet(3), sheet() + sheet(), sheet().split("\n", 1)[1],
                     sheet().replace("design,design,1", "design,tool,1"), sheet().replace("3,200", "nan,200"),
                     sheet().replace("3,200", "3,-1"), sheet().replace("design,unknown", "setup,unknown")):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                score_triage.score(io.StringIO(HEADER + rows))


if __name__ == "__main__":
    unittest.main()
