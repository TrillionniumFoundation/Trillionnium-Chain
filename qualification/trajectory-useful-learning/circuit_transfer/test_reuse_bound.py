import json
import os
from pathlib import Path
from fractions import Fraction as Q
import unittest

import reuse_bound as b
import reuse_verify as v


def receipt():
    return json.loads(Path(__file__).with_name("reuse_bound.json").read_bytes())


class Certificates(unittest.TestCase):
    def test_cover(self):
        self.assertEqual(b.cover([(Q(0),None,"all")]),[["0",None,"all"]])
        self.assertIsNone(b.cover([(Q(0),Q(1),"small"),(Q(2),None,"large")]))
        self.assertEqual(b.cover([(Q(0),Q(1),"a"),(Q(1),None,"b")]),
                         [["0","1","a"],["1",None,"b"]])
        self.assertIsNone(b.cover([None,(Q(1),None,"tail")]))
        self.assertIsNone(b.allowed([(Q(1),-Q(1)),(-Q(1),Q(1))]))

    def test_counts(self):
        a = receipt()["cases"]
        self.assertEqual([[a[f"{n}/{t}"]["lower"] for t in b.WORST] for n in b.SIZES],
                         [[1595,5290,12755],[1078,1790,2945],[470,822,1337]])
        self.assertEqual(a["128/1"]["upper"]["methods"],["copy"]*6)
        for c in a.values():
            self.assertEqual(c["lower"],c["upper"]["n"])
            self.assertGreater(Q(c["upper"]["fee"]),0)

    @unittest.skipUnless(os.getenv("REUSE"),"public records")
    def test_replay(self):
        folder = Path(os.environ["REUSE"])
        got = b.run(folder)
        self.assertEqual(got,receipt())
        inputs = b.load(folder)
        self.assertEqual(v.verify(inputs,got),[21168,110])

    @unittest.skipUnless(os.getenv("REUSE"),"public records")
    def test_bad_evidence(self):
        inputs = b.load(Path(os.environ["REUSE"]))[128]
        original = receipt()["cases"]["128/1"]
        upper = original["upper"]
        with self.assertRaises(ValueError):
            v.test_upper(inputs,1,dict(upper,n=821))
        with self.assertRaises(ValueError):
            v.test_upper(inputs,1,dict(upper,fee="1"))
        with self.assertRaises(ValueError):
            v.test_lower(inputs,1,821,original["exclusion"][1:])
        with self.assertRaises(ValueError):
            v.test_lower(inputs,1,822,original["exclusion"])
        with self.assertRaises(ValueError):
            v.test_lower(inputs,0,821,original["exclusion"])


if __name__=="__main__":
    unittest.main()
