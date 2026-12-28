import copy
import json
import unittest

from readback import check, HERE, validate


class TestBranch(unittest.TestCase):
    def setUp(self):
        self.value = json.loads((HERE / "measured.json").read_bytes())

    def test_real(self):
        self.assertEqual(check(HERE / "measured.json"),
                         dict(packets=226, branch_hits=[24, 25, 24], payload_saved_bytes=6780,
                              response_saved_bytes=7169))

    def test_branch(self):
        for field in ["artifact", "predictions", "release", "version", "generation", "tip", "state_root"]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                v = copy.deepcopy(self.value)
                v["timeline"][2][field] = v["timeline"][1][field]
                validate(v)

    def test_scope(self):
        for field in ("external_settlement", "wan_custody", "independent_evaluation",
                      "production_activation", "hepta_execution"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate({**self.value, field: True})

    def test_exact_rows(self):
        self.value["timeline"][1]["predictions"][11] = 2
        with self.assertRaises(ValueError):
            validate(self.value)

    def test_transfer(self):
        for field, val in [("suppliers", 2), ("payload", 7756), ("response_bytes", 1028), ("cached", 4)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate({**self.value, "warm": {**self.value["warm"], field: val}})


if __name__ == "__main__":
    unittest.main()
