"""Receipt, history and cost checks for the original Node experiment."""
import copy
import json
import unittest
from reproduce import HERE, FILES, inputs
from verify import account, calculate, diagnostic, match


class Cohorts(unittest.TestCase):
    def setUp(self):
        self.obj = json.loads(FILES[0].read_bytes())

    def test_inputs(self):
        inputs()
        self.assertEqual(match(self.obj), 64)

    def test_projected_headers(self):
        for _, _, q, sample in self.obj["trials"]:
            seen = account(sample["rows"], q)
            self.assertEqual(seen["link_queries"], 46 + 10*q)
            self.assertEqual(seen["projected_bytes"], 350*(240+136+115*q))
            self.assertEqual(seen["query_ancestry"], 115*q)
            self.assertEqual(seen["query_bodies"], 10*q)
            self.assertGreater(seen["with_oracle_cpu"], seen["path_cpu"])

    def test_original_reference(self):
        self.obj["ids"][0] = self.obj["ids"][1]
        with self.assertRaises(ValueError):
            match(self.obj)

    def test_unchanged_queries(self):
        for col in range(12, 20):
            rows = copy.deepcopy(self.obj["trials"][0][-1]["rows"])
            rows[-1][col] -= 1
            with self.assertRaises(ValueError):
                account(rows, 1)

    def test_fixed_evidence(self):
        data = calculate()
        for result in data["matched"].values():
            for workers in (1, 2):
                ratios = result["matched_ratios"][f"w{workers}q8_to_w{workers}q1"]
                for k in ("query_wall", "query_cpu", "path_cpu"):
                    self.assertEqual(ratios[k]["faster"], 8)


class Nested(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in (HERE/"diagnostics.jsonl").read_bytes().splitlines()]

    def test_commit_observation_scope(self):
        for obj in self.rows:
            result = diagnostic(obj["samples"][0], obj["auth"], obj["batch"])
            if obj["auth"]:
                self.assertEqual(result["commit_calls"], 32)
                self.assertLess(result["commit_ns"],result["path_ns"])
            else:
                self.assertIsNone(result["commit_fraction"])

    def test_unmatched_site(self):
        sample = self.rows[2]["samples"][0]
        sample[1]["commit"]["admission_persistence"][0] -= 1
        with self.assertRaises(ValueError):
            diagnostic(sample, True, 64)

    def test_unphysical_duration(self):
        sample = self.rows[2]["samples"][0]
        sample[1]["commit"]["atomic"][1] = sample[2][4]+1
        with self.assertRaises(ValueError):
            diagnostic(sample, True, 64)


if __name__ == "__main__":
    unittest.main()
