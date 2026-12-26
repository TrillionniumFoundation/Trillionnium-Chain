import copy
import json
import unittest

from analyze import HERE, review, validate


class Live(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads((HERE / "measured.json").read_bytes())

    def test_full(self):
        self.assertEqual(review(HERE / "measured.json"), {
            "surviving_sets": [1, 4], "first_min_payload": 15616,
            "two_version_min_payload": 17672, "transfers": 9, "restored_receivers": 3})

    def test_exact_rows(self):
        for index in range(3):
            for field in ("first", "second", "surviving"):
                with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                    x = copy.deepcopy(self.raw)
                    x["reports"][index][field]["generation"] = 1
                    validate(x)

    def test_scenarios(self):
        for key in ("warm_supplier", "absent"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                x = copy.deepcopy(self.raw)
                x["reports"][1][key] = 1 if key == "warm_supplier" else 0
                validate(x)

    def test_missing(self):
        for k in ("single_missing", "double_missing"):
            with self.subTest(key=k), self.assertRaises(ValueError):
                x = copy.deepcopy(self.raw)
                x[k][1] = 0
                validate(x)

    def test_scope(self):
        for k in ("provider_discovery", "wan", "current_hepta_use", "production_activation"):
            with self.subTest(k=k), self.assertRaises(ValueError):
                validate({**self.raw, k: True})


if __name__ == "__main__":
    unittest.main()
