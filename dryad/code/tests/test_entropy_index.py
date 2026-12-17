"""Checks that compute_entropy_index.py implements formula.md.

Run from the bundle root:
    python -m unittest discover -s code/tests -v
"""
import csv
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import compute_entropy_index as cei  # noqa: E402
from grading_prompt import extract_grade  # noqa: E402


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Formula(unittest.TestCase):
    def test_unanimous_is_zero(self):
        self.assertEqual(cei.entropy_index(50, 0), 0.0)
        self.assertEqual(cei.entropy_index(0, 7), 0.0)

    def test_even_split_is_one(self):
        self.assertAlmostEqual(cei.entropy_index(5, 5), 1.0, places=12)
        self.assertAlmostEqual(cei.entropy_index(21, 21), 1.0, places=12)

    def test_worked_values(self):
        # 1 of 4:  -(0.25*log2(0.25) + 0.75*log2(0.75)) = 0.811278...
        self.assertAlmostEqual(cei.entropy_index(1, 3), 0.8112781244591328, places=12)
        # 27 C against 23 I, the value the paper prints as 0.995
        p = 27 / 50
        by_hand = -(p * math.log2(p) + (1 - p) * math.log2(1 - p))
        self.assertAlmostEqual(cei.entropy_index(27, 23), by_hand, places=12)
        self.assertEqual(round(cei.entropy_index(27, 23), 3), 0.995)

    def test_symmetric(self):
        self.assertAlmostEqual(cei.entropy_index(3, 47), cei.entropy_index(47, 3), places=12)

    def test_undefined_on_no_verdicts(self):
        self.assertIsNone(cei.entropy_index(0, 0))
        self.assertIsNone(cei.split_share(0, 0))

    def test_split_share(self):
        self.assertEqual(cei.split_share(1, 3), 0.25)
        self.assertEqual(cei.split_share(4, 0), 0.0)


class Fixture(unittest.TestCase):
    def test_cells_match_expected(self):
        cells = cei.cells_from_rows(read("fixture_raw_verdicts.csv"))
        expected = read("expected_cells.csv")
        self.assertEqual(len(cells), len(expected))
        for got, want in zip(cells, expected):
            for key, value in want.items():
                self.assertEqual(str(got[key]), value, "%s %s %s" % (want["run_id"], want["item_id"], key))

    def test_excluded_calls_stay_in_the_denominator(self):
        cells = {(c["run_id"], c["item_id"]): c
                 for c in cei.cells_from_rows(read("fixture_raw_verdicts.csv"))}
        c = cells[("runA", "item-4")]
        self.assertEqual((c["n_calls"], c["n_counted"], c["n_model_refusal"]), (4, 2, 1))
        c = cells[("runB", "item-1")]
        self.assertEqual((c["n_calls"], c["n_counted"], c["n_param_rejected"]), (2, 0, 2))

    def test_condition_mean_skips_undefined_cells(self):
        conds = {c["run_id"]: c for c in
                 cei.conditions_from_cells(cei.cells_from_rows(read("fixture_raw_verdicts.csv")))}
        self.assertEqual(conds["runA"]["mean_entropy_index"], "%.6f" % ((0 + 1 + 0.8112781244591328 + 0) / 4))
        self.assertEqual(conds["runA"]["flipping_items"], 2)
        self.assertEqual(conds["runB"]["mean_entropy_index"], "")


class Extraction(unittest.TestCase):
    def test_last_grade_wins(self):
        self.assertEqual(extract_grade("GRADE: I ... on reflection GRADE: C"), "C")
        self.assertEqual(extract_grade("grade : i"), "I")
        self.assertEqual(extract_grade("no verdict here"), "?")


if __name__ == "__main__":
    unittest.main()
