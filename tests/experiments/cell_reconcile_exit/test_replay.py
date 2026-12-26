import json
import unittest

from replay import HERE, verify


class ExitObservations(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "observations.json").read_bytes())
        self.rows = self.data["cases"][1]["recoveries"]

    def test_all_checkpoints(self):
        verify(self.data)
        self.assertEqual([case["callbacks"] for case in self.data["cases"]], [36, 36])
        self.assertEqual(sum(row["verified_versions"] for case in self.data["cases"]
                             for row in case["recoveries"]), 108)

    def test_missing(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            verify(self.data)

    def test_last_acknowledgement_missing(self):
        self.rows[-1]["before"] = 3
        with self.assertRaises(ValueError):
            verify(self.data)

    def test_double_charge(self):
        self.rows[0]["copies"] += 128
        with self.assertRaises(ValueError):
            verify(self.data)

    def test_exit_status(self):
        self.rows[-2]["exit_code"] = 0
        with self.assertRaises(ValueError):
            verify(self.data)

    def test_iteration_order(self):
        self.rows.reverse()
        with self.assertRaises(ValueError):
            verify(self.data)


if __name__ == "__main__":
    unittest.main()
