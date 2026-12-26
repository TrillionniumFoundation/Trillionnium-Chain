"""Regression tests for the independent bookkeeping. No native code runs here."""
from copy import deepcopy
import json
import unittest

from verify import HERE, ROOT, VECTOR, verify, history, timing


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = HERE / "observations"
        cls.data = json.loads((cls.base / "history.json").read_text())
        cls.vector = json.loads((ROOT / VECTOR).read_text())

    def wrong(self, change):
        d = deepcopy(self.data)
        change(d)
        with self.assertRaises(ValueError):
            history(d, self.vector)

    def test_all_four_build_receipts(self):
        reference = json.loads((HERE / "summary.json").read_text())
        self.assertEqual(verify(self.base), reference)
        self.assertEqual(reference["per_run"]["proof_bytes"], 15641784)
        self.assertIsNone(reference["useful_updates_per_s"])

    def test_missing_height(self):
        self.wrong(lambda x: x["blocks"].pop(150))

    def test_parent(self):
        self.wrong(lambda x: x["rounds"][1].update(parent=x["rounds"][0]["parent"]))

    def test_neutral(self):
        self.wrong(lambda x: x["rounds"][2].update(current=self.vector["neutral"]["release"]))

    def test_depth(self):
        self.wrong(lambda x: x["rounds"][0]["release_observations"][1].__setitem__(6, True))

    def test_work(self):
        self.wrong(lambda x: x["rounds"][1]["release_observations"][2].__setitem__(4, 10))

    def test_empty_height_charge(self):
        self.wrong(lambda x: x["blocks"][2].__setitem__(1, 0))

    def test_late_event(self):
        self.wrong(lambda x: x["rounds"][1]["events"][2].__setitem__(0, 161))

    def test_closure_reuse(self):
        self.wrong(lambda x: x["rounds"][0]["closure"][0].__setitem__(
            3, x["rounds"][1]["closure"][0][3]))

    def test_build_and_time_correspond(self):
        row = json.loads((self.base / "receipts.json").read_text())["runs"][0]
        sample = json.loads((self.base / "run-4.json").read_text())
        with self.assertRaises(ValueError):
            timing(self.data, 1, sample, row)


if __name__ == "__main__":
    unittest.main()
