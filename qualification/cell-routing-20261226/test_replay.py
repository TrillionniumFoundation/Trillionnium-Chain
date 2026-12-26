from copy import deepcopy
from fractions import Fraction as F
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from replay import evaluate, load, replay, table


class TestReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_PANEL"])
        cls.rows = load(cls.root, "airline")
        cls.reference = load(cls.root, "results")

    def test_equal_groups(self):
        scores, values = table([[2,1,1,1,0],[1,6,1,2,3]], [(2,1),(1,6)])
        self.assertEqual(values, [F(2,3), F(3,7)])
        self.assertEqual(scores, (F(23,42), F(2,3), F(3,4)))

    def test_count_domain(self):
        for row in ([1,1,0,1,1], [1,1,1,True,0], [1,1,2,0,1], [1,1,0,-1,1], [1,1,1,0]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                table([row], [(1,1)])

    def test_unbound_input(self):
        with TemporaryDirectory() as d:
            for raw in (b"{}", b"0"*32769, (self.root/"airline.json").read_bytes()+b"\n"):
                (Path(d)/"airline.json").write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "unbound bytes"):
                    load(Path(d), "airline")

    def test_structural_errors(self):
        for field in ("edge", "old", "uniform", "total", "teacher", "model"):
            data = deepcopy(self.rows)
            f = data["folds"]["gpt"]
            if field == "edge":
                f["edge_ids"] = [3,3]
            if field == "old":
                f["old"][1][0][0] += 1
            if field == "uniform":
                f["uniform_size"] -= 1
            if field == "total":
                f["held"]["chosen"][0][0] += 1
            if field == "teacher":
                del data["folds"]["mini"]
            if field == "model":
                data["model_lock"] = "0"*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluate(data, "airline", self.reference)

    def test_incorrect_interpretation(self):
        for k in ("pass", "old", "new", "false_calls"):
            expected = deepcopy(self.reference)
            f = expected["airline_gpt"]
            if k == "pass":
                f[k] = not f[k]
            if k == "old":
                f[k].reverse()
            if k == "new":
                f[k]["all"][0] = "1"
            if k == "false_calls":
                f[k][1] += 1
            with self.subTest(field=k), self.assertRaises(ValueError):
                evaluate(self.rows, "airline", expected)

    def test_fold_and_domain(self):
        r = replay(self.root)
        self.assertEqual((r["positions"],r["groups"],r["joint_passes"]), (6299,33,1))
        for arm, diff in r["equal_domain_delta"].items():
            exact = sum(F(f["new"]["chosen"][0]) - F(f["new"][arm][0])
                        for f in self.reference.values())/8
            self.assertEqual(F(diff), exact)
        self.assertLess(F(r["domains"]["retail"]["versus"]["all"]["macro_delta"]),0)


if __name__ == "__main__":
    unittest.main()
