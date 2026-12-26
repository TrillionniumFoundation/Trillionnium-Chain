import csv
from pathlib import Path
import unittest
import importlib.util


ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("pipeline_runner", ROOT / "run.py")
run = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run)


class PipelineRecords(unittest.TestCase):
    def setUp(self):
        with (ROOT / "observations/run-1.csv").open() as f:
            self.rows = list(csv.DictReader(f))
        self.ref = run.reference()

    def test_original(self):
        self.assertEqual(len(run.verify(self.rows, 0, self.ref)), 4)

    def test_order(self):
        with self.assertRaisesRegex(ValueError, "order"):
            run.verify(self.rows, 1, self.ref)

    def test_reference(self):
        self.rows[-1]["tip"] = self.rows[0]["tip"]
        with self.assertRaisesRegex(ValueError, "reference"):
            run.verify(self.rows, 0, self.ref)

    def test_missing_confirmation(self):
        self.rows[6]["confirmed"] = "0"
        with self.assertRaisesRegex(ValueError, "depth"):
            run.verify(self.rows, 0, self.ref)

    def test_excess_credit(self):
        self.rows[1]["posted_ns"] = self.rows[0]["observed_ns"]
        with self.assertRaisesRegex(ValueError, "credit exceeded"):
            run.verify(self.rows, 0, self.ref)

    def test_missing_row(self):
        with self.assertRaisesRegex(ValueError, "need 64"):
            run.verify(self.rows[1:], 0, self.ref)

    def test_balanced(self):
        groups = [run.schedule(i) for i in range(4)]
        self.assertTrue(all(set(x) == set(groups[0]) for x in groups))
        self.assertTrue(all(len(set(column)) == 4 for column in zip(*groups)))


if __name__ == "__main__":
    unittest.main()
