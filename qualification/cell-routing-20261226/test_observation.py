import json
import os
from pathlib import Path
import unittest

import observation as mod


class Observations(unittest.TestCase):
    def test_replay(self):
        data = mod.calculate(Path(os.environ["PUBLIC_OBSERVATION"]))
        self.assertEqual(data,json.loads(Path("observation.json").read_bytes()))
        self.assertEqual(data["budgets"]["equal_price"],"29/128")
        self.assertEqual(data["budgets"]["all_sources_price"],"12/23")
        self.assertEqual(len(data["budgets"]["forced_losses"]),8)

    def test_incompatible(self):
        inp = dict(effects=[[1,[[],[[0,1,0]],[[0,0,1]]]]])
        with self.assertRaisesRegex(ValueError, "no common witness"):
            mod.maxima(inp,[[4,0,2,1]])

    def test_per_user(self):
        inp = dict(effects=[[1,[[],[[0,2,1],[1,-1,0]]]]])
        with self.assertRaisesRegex(ValueError, "no common witness"):
            mod.maxima(inp,[[4,0,2,1],[4,0,2,1]])

    def test_row_limit(self):
        inp = dict(effects=[[3,[[],[[0,1,1]]]]])
        with self.assertRaisesRegex(ValueError, "owner scores"):
            mod.maxima(inp,[[4,0,2,1]])

    def test_ambiguous(self):
        for d in ([[[0,1,1]]], [[],[[0,1,1],[0,1,1]]], [[],[]],
                  [[],[[0,0,0]]], [[],[[True,1,0]]], [[],[[1,1,0]]]):
            with self.subTest(d=d), self.assertRaises(ValueError):
                mod.matrix(d,1)


if __name__ == "__main__":
    unittest.main()
