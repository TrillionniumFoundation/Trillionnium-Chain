from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

from sdk_value import compare, evaluate, read, region
from sdk_verify import verify


class Receipt(unittest.TestCase):
    def test_intervals(self):
        checks = [([(1, 0)], ["0", True, None]),
                  ([(0, 0)], None), ([(1, 3), (-1, -3)], None),
                  ([(0, -2)], ["0", False, None]),
                  ([(-1, -4), (1, 3)], ["1/4", False, "1/3"])]
        for lines, expected in checks:
            self.assertEqual(region(lines), expected)
            for i in range(20):
                c = F(i, 12)
                positive = all(a-c*b > 0 for a, b in lines)
                if expected:
                    lo, include, hi = expected
                    self.assertEqual(positive, (c > F(lo) or include and c == F(lo))
                                     and (hi is None or c < F(hi)))
                else:
                    self.assertFalse(positive)

    def test_rational_totals(self):
        data = json.loads(Path(__file__).with_name("sdk_value.json").read_bytes())
        self.assertFalse(data["eligible"] or data["payout"])
        for key, item in data["games"].items():
            for world in item["attribution"]:
                for r in world:
                    self.assertEqual(sum(map(F, r["average"])), F(r["total"]))
                    for i, x in enumerate(r["average"]):
                        self.assertEqual(F(x)*2, F(r["first"][i])+F(r["last"][i]))
            for envelopes in item["outside"].values():
                for envelope in envelopes:
                    self.assertEqual(compare(envelope["lines"]), envelope)
            if key.endswith("/bag"):
                self.assertIsNone(item["outside"]["table"][2]["positive"])
        pair = data["games"]["complement/bag"]["outside"]["keep_one"]
        self.assertEqual(pair[2]["positive"], ["0", True, "5/16"])

    @unittest.skipUnless(os.getenv("SDK_PANEL"), "supply pinned SDK_PANEL")
    def test_all(self):
        data = read(os.environ["SDK_PANEL"])
        result = json.loads(Path(__file__).with_name("sdk_value.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(evaluate(data))), result)
        data["states"][0]["results"]["first"]["compose"]["paths"][0].append(3)
        with self.assertRaises(ValueError):
            verify(data)
