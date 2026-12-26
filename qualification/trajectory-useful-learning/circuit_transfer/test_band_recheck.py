from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import band_recheck as b


class Band(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(b.__file__).with_name("band_recheck.json").read_bytes())

    def test_totals(self):
        rows = self.data["rows"]
        self.assertEqual(sum(y[k]["stress"] for y in rows for k in ("band","narrow")),5040)
        self.assertEqual(sum(y[k]["observations"] for y in rows for k in ("band","narrow")),328000)
        self.assertEqual([v["fewer"] for v in rows],[19,19,18])
        for row in rows:
            a,c = row["band"],row["narrow"]
            self.assertEqual(1-F(a["arrivals"],c["arrivals"]),F(row["savings"]))
            self.assertLess(F(a["net"]),F(c["net"]))
            self.assertEqual(a["selection"],c["selection"])
            self.assertEqual(a["gain"]>c["gain"],a["selection"]!=0)

    def test_risk(self):
        self.assertLess(F(self.data["bands_upper"]),F(1,20))
        self.assertGreater(F(self.data["fixed_lower"]),F(1,20))

    @unittest.skipUnless(os.getenv("BAND64"),"requires twenty-producer band results")
    def test_originals(self):
        self.assertEqual(self.data,b.run(Path(os.environ["BAND64"])))


if __name__=="__main__":
    unittest.main()
